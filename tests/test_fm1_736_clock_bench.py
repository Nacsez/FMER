"""Offline fixture/scheduler coverage; never opens a MIDI device."""
import base64
from pathlib import Path
import sys,unittest
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import fm1_736_clock_bench as bench
from tests.test_companion import fixture


class ClockBenchTests(unittest.TestCase):
    def test_trace_accepts_internal_startup_checkpoint_without_write_admission(self):
        runner=object.__new__(bench.Bench);runner.s=Mock();runner.j=Mock();runner.cursor=1
        def wire(action):
            fields=[1,100,2,1,1,2,99,11,0,0,action]
            return bench.telemetry.PREFIX+bytes([5])+" ".join(map(str,fields)).encode()+bytes([247])
        with patch.object(bench.telemetry,'request',return_value=wire(13)):
            rows=runner.trace()
        self.assertEqual(rows[0]['action'],'startup_checkpoint');self.assertEqual(runner.cursor,2)
        with patch.object(bench.telemetry,'request',return_value=wire(14)),self.assertRaises(ValueError):runner.trace()
        with self.assertRaises(ValueError):bench.bridge.store_action_request(13,0,0,0)

    def test_ram_fixtures_are_valid_and_keep_seed_unchanged(self):
        original=base64.b64decode(fixture()['native'])
        seed=bench.bridge.native.encode(bench.bridge.native.decode_compatible(original))
        before=bench.bridge.native.decode(seed)
        for mode in (1,4,6):
            state=bench.bridge.native.decode(bench.probe(seed,mode,mode!=4))
            self.assertEqual(state['controls'][191],mode)
            self.assertEqual(state['controls'][153],int(mode==4))
            self.assertEqual(state['controls'][159],1)
            self.assertEqual(state['controls'][193],0 if mode==4 else 16)
            self.assertEqual([s[0] for s in state['patterns'][0]['steps'][:8]],list(bench.PITCHES))
            self.assertTrue(all(not t['mute'] and not t['solo'] for t in state['tracks']))
        self.assertEqual(bench.bridge.native.decode(seed),before)

    def test_clock_scheduler_bounds_and_no_catch_up_burst_after_host_delay(self):
        runner=object.__new__(bench.Bench);runner.nb=Mock();runner.j=Mock();runner.timing=[]
        now=[0.0];sent=[];guards=[0]
        def guard():
            guards[0]+=1
            if guards[0]==2:now[0]+=.08  # delayed telemetry/Windows scheduling
        runner.guard=guard;runner.short=lambda status:sent.append((status,now[0]))
        runner.nb.midi_status.side_effect=lambda:{'received_clock':len(sent),'clock_period_frames':919}
        with patch.object(bench.time,'perf_counter',side_effect=lambda:now[0]),patch.object(bench.time,'sleep',side_effect=lambda n:now.__setitem__(0,now[0]+max(n,.000001))):
            result=runner.pulses(120,24)
        self.assertEqual(len(sent),24);self.assertTrue(all(status==0xf8 for status,_ in sent))
        self.assertGreater(result['rescheduled'],0)
        self.assertTrue(all(b[1]-a[1]>.015 for a,b in zip(sent,sent[1:])))
        with self.assertRaises(RuntimeError):runner.pulses(120,97)

    def test_hardware_run_requires_explicit_flag_and_exact_malachite_path(self):
        with patch.object(bench.hw,'WinMM') as winmm:
            with self.assertRaises(SystemExit):bench.main(['--location',bench.LOCATION])
            with self.assertRaisesRegex(RuntimeError,'Malachite port'):bench.main(['--run','--location','different-unit'])
            winmm.assert_not_called()


if __name__=='__main__':unittest.main()
