#!/usr/bin/env python3
"""Explicit Malachite736 USB clock bench; no hardware access on import.

Root operator only: --run --location '<verified Malachite USB path>'. Back up
and restore RAM/MIDI settings, never save slots/projects or persistent settings.
90-second musical-workload limit excludes initial backup and best-effort cleanup.
Windows send timing is logged, not certified as a precision MIDI clock. Real TRS
electrical ingress and audible synced-delay time require separate qualification.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib,json,time,traceback
from pathlib import Path
import fm1_native_bridge_v29 as bridge
import fm1_704_bench as feature
import fm1_bench as metrics
import fm1_session as telemetry
import hardware_bridge as hw

LOCATION='PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(4)#USB(4)#USB(4)'
STORE_KEYS=('generation','job','finished_job','valid_slots','project_mask','fx_default',
            'blank_cells','foreign_cells','incomplete_cells')
FAULTS=('overruns','midi_overflows','rejected_messages','retained_crash_count','load_sheds','lcd_timeouts')
PITCHES=(36,38,40,41,43,45,47,48)


def require(value,message):
    if not value:raise RuntimeError(message)


def probe(raw,mode=6,arp=False):
    """Canonical RAM-only fixture; all persisted banks/projects remain untouched."""
    state=bridge.native.decode(raw);c=state['controls']
    state['preset_id']=bridge.native.CUSTOM_PRESET;state['vced'][145:]=list(b'CLOCK736  ')
    for p,pattern in enumerate(state['patterns']):
        pattern['length']=8
        pattern['steps']=[[PITCHES[i]+p*2,48,75] for i in range(8)]+[[128,48,75] for _ in range(56)]
    for key,value in {145:0,146:0,147:0,148:0,149:0,150:0,151:150,152:0,
        153:int(mode==4),154:0,155:64,156:100,157:0,158:0,159:1,
        160:1,161:0,162:20000,163:0,164:5,165:80,166:75,167:50,
        168:0,169:0,170:15,171:400,172:20,173:0,174:0,175:200,176:0,177:18000,
        178:120,179:int(arp),180:0,181:16,182:1,183:75,184:0,185:50,
        186:8,187:0,191:mode,192:0,193:0 if mode==4 else 16,194:30,195:0,196:0,197:1}.items():c[key]=value
    c[188:191]=state['patterns'][0]['steps'][0][:]
    state['tracks']=[dict(pattern=i,chain_mask=0,sound_ref=64,level=70,mute=0,solo=0,fx_bypass=0) for i in range(4)]
    c[156]=70
    state['song']=bridge.native.empty_song()
    return bridge.native.encode(state)


def note_attacks(events,source):
    return [e for e in events if e['kind']==10 and e['source']==source and e['value']]


class Bench:
    def __init__(self,session,journal,out):
        self.s,self.j,self.out=session,journal,out
        self.nb=bridge.NativeBridge(session,journal)
        self.b=feature.Bench(session,journal,identity=bridge.IDENTITY)
        self.cursor=None;self.started=None;self.sent_notes=set();self.timing=[]

    def trace(self):
        rows=[]
        for _ in range(64):
            batch=telemetry.parse_trace(telemetry.request(self.s,telemetry.trace_request(self.cursor or 0),'736_clock_trace'),maximum_storage_action=13,allow_native_timing=True)
            if self.cursor is None:
                self.cursor=batch['newest_seq'];return []
            require(batch['newest_seq']>=self.cursor,'Device restarted during clock test')
            require(batch['oldest_seq']<=self.cursor+1,'Clock test lost target trace events')
            self.j.record('clock_target_trace',**batch)
            for e in batch['events']:
                require(not(e['kind'] in (1,2) and not e.get('virtual_panel')),'Physical control moved; workload aborted')
                require(not(e['kind']==4 and e.get('source')==2),'Unexpected electrical TRS notes; isolate the clock bench')
                rows.append(e);self.cursor=e['seq']
            if self.cursor>=batch['newest_seq']:return rows
        raise RuntimeError('Trace drain exceeded bounded capacity')

    def guard(self):
        require(self.s.verified_identity==bridge.IDENTITY,'Exact736 identity lost')
        if self.started is not None:require(time.perf_counter()-self.started<90,'Clock workload exceeded90seconds')
        led=telemetry.led_state(self.s,self.j,identity=bridge.IDENTITY)
        require(not led['physical_keys'] and not led['held_buttons'],'Physical keys/buttons active')
        require(not led['flags']&(64|128),'Device audio stopped or DSP failed')

    def short(self,status,a=0,b=0):
        require(self.s.verified_identity==bridge.IDENTITY,'Exact736 identity lost')
        require(status in (0x80,0x90,0x8f,0x9f,0xb0,0xbf,0xf8,0xfa,0xfb,0xfc) and 0<=a<128 and 0<=b<128,'Outside clock bench MIDI allowlist')
        self.j.record('clock_short_intent',status=status,data1=a,data2=b)
        if status&0xf0==0x90 and b:self.sent_notes.add((status&15,a))
        fn=self.s.api.dll.midiOutShortMsg;fn.argtypes,fn.restype=[hw.HANDLE,hw.DWORD],hw.UINT
        self.s.api.checked('midiOutShortMsg',self.s.output,status|(a<<8)|(b<<16))
        if status&0xf0==0x80:self.sent_notes.discard((status&15,a))

    def settings(self,clock):
        self.guard();return self.nb.midi_configure([2,0,1,clock,0,1,0,0],persist=False)

    def drain(self,label):
        rows=[]
        while self.s.short_received:
            packed,stamp,bad=self.s.short_received.popleft();require(not bad,'Bad incoming short packet')
            rows.append(dict(status=packed&255,data1=(packed>>8)&127,data2=(packed>>16)&127,driver_ms=stamp))
        require(not self.s.short_overflow,'Host MIDI capture overflow')
        self.j.record('clock_output',label=label,packets=rows)
        require(not any(x['status'] in (0xf8,0xfa,0xfb,0xfc) for x in rows),'Slave echoed realtime transport/clock')
        return rows

    def wait(self,seconds):
        until=time.perf_counter()+seconds
        while time.perf_counter()<until:
            self.guard();time.sleep(min(.05,max(0,until-time.perf_counter())))

    def pulses(self,bpm,count):
        require(40<=bpm<=240 and 1<=count<=96,'Outside bounded clock workload')
        before=self.nb.midi_status();interval=60/(24*bpm);target=time.perf_counter()+interval
        stamps=[];lateness=[];rescheduled=0;guard_at=time.perf_counter()
        for _ in range(count):
            if time.perf_counter()>=guard_at:self.guard();guard_at=time.perf_counter()+.25
            while True:
                delay=target-time.perf_counter()
                if delay<=0:break
                time.sleep(min(delay,.002))
            now=time.perf_counter();lateness.append(max(0,now-target));self.short(0xf8);stamps.append(now)
            target+=interval
            # Never emit a catch-up burst after host scheduling/telemetry lag.
            if target<=time.perf_counter():target=time.perf_counter()+interval;rescheduled+=1
        time.sleep(.015);after=self.nb.midi_status()
        record=dict(bpm=bpm,count=count,before=before,after=after,sent_perf_counter=stamps,
                    max_send_lateness_ms=max(lateness)*1000,rescheduled=rescheduled,
                    intervals_ms=[(b-a)*1000 for a,b in zip(stamps,stamps[1:])],
                    scope='Windows best-effort send timing; not wire jitter qualification')
        self.timing.append(record);self.j.record('clock_pulse_train',**record)
        return record


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',action='store_true');parser.add_argument('--location',required=True)
    parser.add_argument('--output',type=Path)
    args=parser.parse_args(argv)
    if not args.run:parser.error('Explicit --run required; import and --help never open hardware')
    require(args.location==LOCATION,'This bench is scoped to the previously verified Malachite port')
    out=args.output or bridge.transport.ROOT/'artifacts/development-736'/('clock-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ'))
    out.mkdir(parents=True,exist_ok=False);journal=bridge.transport.Journal(out/'journal')
    report=dict(success=False,identity=bridge.IDENTITY,unit='Malachite',location=args.location,
                script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                saved_data_writes_requested=False,firmware_writes_requested=False,cases=[],
                limitations=['USB ingress only; no electrical TRS/BLE qualification',
                             'Synced delay effective milliseconds not exposed by current USB telemetry; core regression covers the derivation',
                             'No new audio recording or precision Windows MIDI timing claim'])
    session=runner=None;original=midi=store=None;before=None
    def save():
        if runner:report['clock_trains']=runner.timing
        (out/'report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    def passed(name,**evidence):
        report['cases'].append(dict(name=name,**evidence));journal.record('clock_case_passed',name=name,**evidence);save();print(name,flush=True)
    try:
        api=hw.WinMM();api.target_location=args.location
        session=bridge.transport.find_session(api,bridge.IDENTITY,journal,wait=5)
        session.capture_short=True;runner=Bench(session,journal,out);runner.guard();runner.trace()
        original,_=runner.nb.snapshot();midi=runner.nb.midi_status();store=runner.nb.store_status()
        report['backup']=bridge.native.save_backup(original,out/'backups',device_identity=bridge.IDENTITY,source='before736 USB clock bench')
        report['midi_before']=midi;report['store_before']=store;save()
        before=metrics.query(session,journal,2);runner.started=time.perf_counter()
        runner.nb.restore(probe(original),out/'backups');runner.settings(2);runner.trace()
        runner.short(0x90,60,48);runner.wait(.04)
        require(not metrics.query(session,journal,2)['active_voices'],'Receive channel16 accepted channel1')
        runner.short(0x9f,60,48);runner.wait(.04)
        require(metrics.query(session,journal,2)['active_voices']>0,'USB notes should work while TRS clock selected')
        runner.short(0x8f,60);runner.b.transport(5);runner.trace();runner.drain('receive channel independent of clock')
        initial=runner.nb.midi_status();runner.short(0xfa);wrong=runner.pulses(120,12);runner.short(0xfb);runner.short(0xfc)
        after=runner.nb.midi_status()
        require(all(after[k]==initial[k] for k in ('received_clock','received_start','received_stop')),'USB realtime was admitted while TRS selected')
        passed('Receive channel filtering and USB notes independent of clock; wrong USB clock ignored in TRS mode',before=initial,after=after)

        for mode in (6,1,4):
            # 1V has no spare local voice for a coincident arp onset. Test its
            # pattern transport alone; concurrent local playback belongs to6V.
            concurrent=mode==6
            runner.guard();runner.b.transport(5);runner.nb.restore(probe(original,mode,concurrent),out/'backups')
            runner.settings(1);runner.trace();runner.drain('fixture setup')
            if concurrent:
                for pitch in (60,64,67):runner.short(0x9f,pitch,48)
                runner.b.transport(1)  # Arm the same single-track engine without starting the external clock.
            runner.wait(.03);runner.trace();runner.drain('armed before Start')
            train=runner.pulses(120,6);events=runner.trace()
            require(not note_attacks(events,4) and not note_attacks(events,5),'Clock before Start generated notes')
            require(train['after']['received_clock']-train['before']['received_clock']==6,'Selected USB clock count mismatch')
            runner.short(0xfa);train=runner.pulses(120,36);runner.short(0xfc);events=runner.trace();output=runner.drain('Start36ticks')
            seq=note_attacks(events,4);arp=note_attacks(events,5)
            require(len(seq)==(24 if mode==4 else 6),'Sequence did not advance every6 USB clocks')
            require(bool(arp)==concurrent,'Concurrent single-pattern and arp generation missing')
            require(not runner.b.performance()['seq_running'],'Stop did not stop sequence')
            runner.pulses(120,6);stopped=runner.trace()
            require(not note_attacks(stopped,4) and not note_attacks(stopped,5),'Stopped sequencer/arp emitted attacks')
            runner.short(0xfb);runner.pulses(120,12);runner.short(0xfc);continued=runner.trace();runner.drain('Continue12ticks')
            continued_seq=note_attacks(continued,4)
            require(continued_seq and continued_seq[0]['pitch']==PITCHES[6],'Continue restarted instead of resuming next step')
            runner.short(0xfa);runner.pulses(120,6);runner.short(0xfc);restarted=runner.trace();runner.drain('Restart6ticks')
            require(note_attacks(restarted,4)[0]['pitch']==PITCHES[0],'Start failed to reset sequence to its first step')
            for pitch in (60,64,67):runner.short(0x8f,pitch)
            passed(f'{mode}V' if mode!=4 else '4T',start_sequence_notes=len(seq),start_arp_notes=len(arp),continue_first=continued_seq[0]['pitch'],start_output=output)
            if mode==1:
                # Both generated streams can drive external instruments even
                # though one local voice cannot sound both simultaneous notes.
                runner.b.transport(5);runner.nb.restore(probe(original,1,True),out/'backups')
                runner.settings(1);runner.trace();runner.drain('1V MIDI fixture')
                runner.short(0x9f,60,48);runner.b.transport(1);runner.trace();runner.drain('1V MIDI armed')
                before_perf=runner.b.performance();runner.short(0xfa);runner.pulses(120,6);runner.short(0xfc)
                local=runner.trace();output=runner.drain('1V concurrent generated MIDI');after_perf=runner.b.performance()
                pitches={e['data1'] for e in output if e['status']&240==144 and e['data2']}
                require({36,60}<=pitches,'1V capacity incorrectly removed one external generated stream')
                require(len(note_attacks(local,4))+len(note_attacks(local,5))==1,'1V coincident local onset allowance changed')
                require(after_perf['generated_drops']==before_perf['generated_drops']+1,'1V skipped local onset was not reported')
                runner.short(0x8f,60)
                passed('1V external pattern+arp MIDI retained; coincident local note capped at one',output=output,local_attacks=1,advertised_local_drops=1)

        runner.b.transport(5);runner.nb.restore(probe(original),out/'backups');runner.settings(1);runner.trace();runner.short(0xfa)
        slow=runner.pulses(75,48);fast=runner.pulses(150,48);runner.short(0xfc);runner.trace();runner.drain('tempo change')
        for train in (slow,fast):
            period=train['after']['clock_period_frames'];expected=44100*60/(24*train['bpm'])
            require(abs(period-expected)<expected*.25,'External tempo estimate outside broad host-scheduling tolerance')
            train['expected_quarter_delay_ms']=min(1000,max(20,round(period*24000/44100)))
        require(fast['after']['clock_period_frames']<slow['after']['clock_period_frames']*.7,'External tempo change did not reach shared clock estimator')
        passed('External tempo estimator follows75 to150BPM with quarter-note delay sync enabled',slow_period=slow['after']['clock_period_frames'],fast_period=fast['after']['clock_period_frames'],effective_delay_verified=False)
        initial=runner.nb.midi_status();runner.short(0xfa);runner.pulses(120,6);runner.wait(.7)
        after=runner.nb.midi_status();require(after['clock_timeouts']==initial['clock_timeouts']+1 and not after['external_running'],'Missing external-clock timeout recovery')
        require(not runner.b.performance()['seq_running'],'Timeout left sequence running')
        passed('Clock loss stops playback and increments timeout counter',before=initial,after=after)
        final=metrics.query(session,journal,2);report['diagnostics_before']=before;report['diagnostics_after']=final
        require(all(final[k]==before[k] for k in FAULTS),'New fault counters during clock workload')
        require(not final['audio_paused'],'Audio unexpectedly paused');report['success']=True
    except Exception as error:
        report.update(error=repr(error),traceback=traceback.format_exc());print(report['traceback'],flush=True)
    finally:
        if runner:
            actions=[('stop',lambda:runner.short(0xfc)),('panic',lambda:runner.b.transport(5))]
            actions.extend((f'release{channel}:{pitch}',lambda c=channel,p=pitch:runner.short(0x80|c,p)) for channel,pitch in sorted(runner.sent_notes))
            for name,action in actions:
                try:action()
                except Exception as error:report.setdefault('cleanup_errors',[]).append({name:repr(error)})
            if original is not None:
                try:report['ram_restore']=runner.nb.restore(original,out/'backups')
                except Exception as error:report.setdefault('cleanup_errors',[]).append({'ram_restore':repr(error)})
            if midi is not None:
                try:report['midi_restore']=runner.nb.midi_configure(midi['settings'],persist=False)
                except Exception as error:report.setdefault('cleanup_errors',[]).append({'midi_restore':repr(error)})
            if store is not None:
                try:
                    after=runner.nb.store_status();report['storage_preserved']={k:store[k]==after[k] for k in STORE_KEYS}
                    require(all(report['storage_preserved'].values()),'Persistent storage changed during RAM bench')
                except Exception as error:report.setdefault('cleanup_errors',[]).append({'store_check':repr(error)})
        if session:
            errors=session.close()
            if errors:report.setdefault('cleanup_errors',[]).append({'session_close':errors})
        if report.get('cleanup_errors'):report['success']=False
        save();journal.close();print(out,flush=True)
    return 0 if report['success'] else 1


if __name__=='__main__':raise SystemExit(main())
