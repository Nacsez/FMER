# SPDX-License-Identifier: GPL-3.0-only
"""Bounded Windows V16 recovery job worker; no arbitrary firmware/device CLI."""
from __future__ import annotations
import argparse
from contextlib import contextmanager
import ctypes
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import re
import time
import traceback
import uuid
import fm1_rom_backup as backup
import fm1_rom_source as source
import fm1_rom_source_backup as source_backup
import fm1_rom_source_write as writer
import fm1_v16_rom_entry as entry

ROOT=Path(__file__).resolve().parents[1]
HELPER=ROOT/'recovery/rom-source-loader.bin'
TOKEN=re.compile(r'[0-9a-f]{32}')
HASH=re.compile(r'[0-9a-f]{64}')
CONFIRMATION='Replace V16 with FMER and initialize FMER storage'
# Composed physical migration, exact final writer simulation and cold-start qualification:
# docs/release/V16_736_ADMISSION.json
# SHA256 f3d3cd386c7b942388c9574264fd4b94a2c33bd19dc1921a965b856f69fbd95d
INSTALL_QUALIFIED=True

def sha(raw):return hashlib.sha256(raw).hexdigest()
def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf8')

def atomic_json(path,value):
    temporary=path.with_name('.'+path.name+'.'+uuid.uuid4().hex+'.tmp')
    created=False
    try:
        with temporary.open('xb') as stream:
            created=True;stream.write(canonical(value));stream.flush();os.fsync(stream.fileno())
        os.replace(temporary,path)
    finally:
        if created and temporary.exists():temporary.unlink()

def reject_reparse(path):
    info=path.lstat()
    if path.is_symlink() or getattr(info,'st_file_attributes',0)&0x400:
        raise ValueError('Recovery paths cannot use symbolic links or Windows reparse points')

def load_json(path,max_bytes=16384):
    import library
    reject_reparse(path)
    if path.stat().st_size>max_bytes:raise ValueError('Recovery metadata exceeds its size limit')
    raw=path.read_bytes()
    if len(raw)>max_bytes:raise ValueError('Recovery metadata exceeds its size limit')
    return library.strict_loads(raw)

def windows_profile_roots(registry=None):
    """Read registered profile roots so alternate-account UAC stays bounded."""
    if registry is None:
        if os.name!='nt':return []
        import winreg as registry
    result=[]
    try:
        with registry.OpenKey(registry.HKEY_LOCAL_MACHINE,r'SOFTWARE\Microsoft\Windows NT\CurrentVersion\ProfileList') as profiles:
            for index in range(1024):
                try:name=registry.EnumKey(profiles,index)
                except OSError as exc:
                    if getattr(exc,'winerror',None)==259:break
                    raise
                if not re.fullmatch(r'S-1-\d+(?:-\d+)+',name):continue
                with registry.OpenKey(profiles,name) as profile:
                    value,kind=registry.QueryValueEx(profile,'ProfileImagePath')
                if kind not in (registry.REG_SZ,registry.REG_EXPAND_SZ) or not isinstance(value,str):continue
                value=registry.ExpandEnvironmentStrings(value)
                path=Path(value)
                if path.is_absolute():result.append(path/'AppData/Local/FMER/Companion')
    except OSError:
        # The same-account roots still work. Fail closed for inaccessible or
        # redirected profiles rather than accepting arbitrary elevated paths.
        return []
    return result

def validate_request(path,*,allowed_data_roots=None):
    path=Path(path).absolute()
    for current in (path,path.parent,path.parent.parent,path.parent.parent.parent):reject_reparse(current)
    path=path.resolve(strict=True)
    if path.name!='recovery-request.json' or not TOKEN.fullmatch(path.parent.name) or path.parent.parent.name!='operations':
        raise ValueError('Recovery request must belong to one Companion operation')
    if allowed_data_roots is None:
        allowed_data_roots=[ROOT/'local/companion709']
        if os.environ.get('LOCALAPPDATA'):allowed_data_roots.append(Path(os.environ['LOCALAPPDATA'])/'FMER/Companion')
        if os.environ.get('FMER_DATA_DIR'):allowed_data_roots.append(Path(os.environ['FMER_DATA_DIR']))
        allowed_data_roots.extend(windows_profile_roots())
    if path.parent.parent.parent not in [Path(p).resolve() for p in allowed_data_roots]:
        raise ValueError('Recovery request is outside the known Companion data roots. Use the same Windows account for administrator approval, or a registered Windows user profile.')
    request=load_json(path)
    fields={'schema','operation','target','prior_job','prior_report_sha256','confirmation'}
    if type(request) is not dict or set(request)-fields or type(request.get('schema')) is not int or request.get('schema')!=1:
        raise ValueError('Unrecognized recovery request schema')
    if request.get('operation') not in ('backup','recheck','review','install','diagnose'):
        raise ValueError('Unsupported recovery operation')
    target=request.get('target')
    if type(target) is not dict or set(target)!={'location','interface_sha256'} or not isinstance(target['location'],str) or not target['location'].startswith('PCIROOT(') or len(target['location'])>512 or not isinstance(target['interface_sha256'],str) or not HASH.fullmatch(target['interface_sha256']):
        raise ValueError('Exact identified physical target required')
    if request['operation']!='backup':
        if not isinstance(request.get('prior_job'),str) or not TOKEN.fullmatch(request['prior_job']) or not isinstance(request.get('prior_report_sha256'),str) or not HASH.fullmatch(request['prior_report_sha256']):
            raise ValueError('Prior recovery operation and exact result checksum required')
        if request['prior_job']==path.parent.name:raise ValueError('Recovery lineage cannot point to itself')
    elif any(k in request for k in ('prior_job','prior_report_sha256','confirmation')):
        raise ValueError('Backup must begin a fresh recovery lineage')
    if request['operation']=='install' and request.get('confirmation')!=CONFIRMATION:
        raise ValueError('Explicit storage initialization confirmation required')
    if request['operation']!='install' and 'confirmation' in request:
        raise ValueError('Confirmation belongs only to an explicit installation')
    return path,request

def operation_folder(job,token):
    if not isinstance(token,str) or not TOKEN.fullmatch(token):raise ValueError('Invalid recovery operation token')
    reject_reparse(job.parent/token)
    folder=(job.parent/token).resolve(strict=True)
    if folder.parent!=job.parent.resolve() or folder.name!=token:
        raise ValueError('Recovery lineage left the operation directory')
    return folder

def previous(job,request):
    prior=operation_folder(job,request['prior_job'])
    raw=(prior/'recovery-result.json').read_bytes()
    if len(raw)>1024*1024 or sha(raw)!=request['prior_report_sha256']:
        raise ValueError('Prior recovery result changed; review it again')
    result=load_json(prior/'recovery-result.json',1024*1024)
    if result.get('target')!=request['target']:
        raise ValueError('Recovery operation belongs to a different physical unit')
    return prior,result

def source_evidence(job,request):
    prior,result=previous(job,request)
    source_job=result.get('source_job')
    if not isinstance(source_job,str) or not TOKEN.fullmatch(source_job):
        raise ValueError('No verified source backup in this operation')
    source_folder=operation_folder(job,source_job)
    source_result=load_json(source_folder/'recovery-result.json',1024*1024)
    if source_result.get('target')!=request['target'] or source_result.get('source_report_sha256')!=result.get('source_report_sha256'):
        raise ValueError('Original source operation belongs to a different unit or receipt')
    folder=source_folder/'recovery-events'
    reject_reparse(folder)
    raw=(folder/'report.json').read_bytes()
    if sha(raw)!=result.get('source_report_sha256'):
        raise ValueError('Source backup receipt changed')
    report=load_json(folder/'report.json',1024*1024)
    events=(folder/'events.jsonl').read_bytes()
    if sha(events)!=report.get('events_sha256'):
        raise ValueError('Source backup journal changed')
    if report.get('status')!='verified_source_double_dump' or report.get('helper',{}).get('raw_sha256')!=source.RAW_SHA256:
        raise ValueError('Complete matching source-helper backup required')
    if request['target']['location'] not in report.get('candidate',{}).get('location_paths',[]):
        raise ValueError('Source backup belongs to a different USB location')
    for name in ('flash-pass-1.bin','flash-pass-2.bin'):reject_reparse(folder/name)
    if any((folder/name).stat().st_size!=source.FLASH_BYTES for name in ('flash-pass-1.bin','flash-pass-2.bin')):
        raise ValueError('Complete source backup files required')
    first=(folder/'flash-pass-1.bin').read_bytes();second=(folder/'flash-pass-2.bin').read_bytes()
    if sha(first)!=report.get('rom_sha256') or first!=second:
        raise ValueError('Original backup files changed or differ')
    return prior,result,report,first,second

def _known_running_helper(prior,result,target):
    folder=prior/'recovery-events'
    report=load_json(folder/'report.json',1024*1024)
    if sha((folder/'report.json').read_bytes())!=result.get('raw_report_sha256') or sha((folder/'events.jsonl').read_bytes())!=report.get('events_sha256'):
        raise ValueError('Failed-reader report/journal changed')
    rows=[json.loads(row) for row in (folder/'events.jsonl').read_text(encoding='utf8').splitlines()]
    admitted=[r for r in rows if r.get('event')=='source_helper_admitted']
    intent=[r for r in rows if r.get('event')=='source_backup_intent']
    if len(admitted)!=1 or admitted[0].get('raw_sha256')!=source.RAW_SHA256 or len(intent)!=1:
        raise ValueError('No admitted source helper to recheck; restart the unit first')
    candidate=intent[0]['candidate']
    if target['location'] not in candidate['location_paths']:
        raise ValueError('Prior helper was at a different physical USB port')
    return candidate

class ProgressJournal(backup.Journal):
    def __init__(self,directory,job):
        super().__init__(directory);self.job=job;self.source_lineage=None;self.migration_admitted=False
    def progress(self,stage,message,done=None,total=None):
        value=dict(stage=stage,message=message,done=done,total=total)
        atomic_json(self.job/'recovery-progress.json',value)
    def record(self,event,**values):
        super().record(event,**values)
        if event=='migration_plan_reviewed':self.migration_admitted=True
        if event=='source_backup_progress':
            self.progress('backup','Reading instrument backup',
                          (values['pass_number']-1)*source.FLASH_BYTES+values['completed'],2*source.FLASH_BYTES)
        elif event=='source_helper_admitted':self.progress('backup','Recovery reader verified; reading the complete instrument')
        elif event=='migration_preimage_progress':self.progress('preflight','Checking the instrument against its backup',values['completed'],values['total'])
        elif event=='migration_sector_verified':self.progress('install','Installing and verifying FMER',values['step'],values['total'])
        elif event=='migration_final_progress':self.progress('verify','Checking the complete installed image',values['completed'],values['total'])

def enter_rom(target,journal):
    import hardware_bridge as hw
    import unit_endpoints as endpoints
    import fm1_flash_transport as transport
    api=backup.WindowsDiskAPI()
    if api.enumerate():raise ValueError('A recovery-mode unit is already present. Use the saved recheck operation or restart it first.')
    midi=hw.WinMM();rows=endpoints.filter_location(endpoints.annotate(midi,midi.enumerate()),target['location'])
    if any(len(rows[k])!=1 for k in ('inputs','outputs')):raise ValueError('The identified USB MIDI pair is no longer available')
    pair=(rows['inputs'][0],rows['outputs'][0])
    if any(row.get('interface_sha256')!=target['interface_sha256'] for row in pair):raise ValueError('USB identity changed; identify the unit again')
    midi_journal=transport.Journal(journal.directory/'midi')
    session=transport.MidiSession(midi,pair,midi_journal)
    try:
        session.__enter__();journal.progress('enter','Entering recovery. Keep the unit powered and connected.')
        entry.enter_reviewed(session,midi_journal)
        end=time.monotonic()+15;candidate=None;stable=None
        while time.monotonic()<end:
            found=api.enumerate()
            if found:
                current=backup.select_candidate(found)
                if target['location'] not in current.location_paths:raise ValueError('Recovery interface appeared at a different USB port')
                if candidate is None:candidate=current;stable=time.monotonic()
                elif candidate!=current:raise ValueError('Recovery identity changed while opening')
                if time.monotonic()-stable>=2:return api,current
            elif candidate is not None:raise ValueError('Recovery interface disappeared; no automatic retry')
            time.sleep(.025)
        raise ValueError('Recovery interface did not appear. Connect directly to a computer USB port, restart the unit, then identify it again.')
    finally:
        journal.record('entry_midi_cleanup',errors=session.close());midi_journal.close()

def process(job,request,journal):
    import fm1_v16_source_profile as profile
    operation=request['operation'];target=request['target']
    if operation in ('backup','recheck'):
        raw=HELPER.read_bytes();source.wire_image(raw)
        if operation=='backup':api,candidate=enter_rom(target,journal)
        else:
            prior,result=previous(job,request)
            expected=_known_running_helper(prior,result,target)
            api=backup.WindowsDiskAPI();candidate=backup.select_candidate(api.enumerate())
            if candidate.public()!=expected:raise ValueError('The prior recovery interface changed; no reattachment attempted')
        result=source_backup.perform(api,raw,journal,expected_location_sha256=candidate.public()['location_sha256'],attach_only=operation=='recheck')
        try:qualification=profile.attest((journal.directory/'flash-pass-1.bin').read_bytes(),(journal.directory/'flash-pass-2.bin').read_bytes())
        except profile.shape.MigrationPlanError as exc:
            return dict(result,status='source_backup_layout_unsupported',error=str(exc),
                        source_job=job.name,allowed_actions=[],backup_complete=True,
                        flash_write_commands_sent=False)
        return dict(result,source_attestation=qualification,source_job=job.name,allowed_actions=['review'])
    prior,prior_result,report,first,second=source_evidence(job,request)
    journal.source_lineage=dict(source_job=prior_result['source_job'],source_report_sha256=prior_result['source_report_sha256'])
    journal.record('companion_source_lineage_verified',**journal.source_lineage)
    package=(job/'package.fwsc').read_bytes()
    plan=profile.plan_migration(first,second,package,initialize_fmer_journal=True)
    manifest=profile.verify_plan(plan);plan_hash=sha(canonical(manifest))
    atomic_json(job/'recovery-plan.json',manifest)
    if operation=='diagnose':
        import fm1_rom_migration_recovery as recovery
        if prior_result.get('operation')!='install' or prior_result.get('status')!='recovery_transfer_failed':
            raise ValueError('An interrupted installation receipt is required for recovery diagnosis')
        failure=prior/'recovery-events'
        failure_report=load_json(failure/'report.json',1024*1024)
        events_raw=(failure/'events.jsonl').read_bytes()
        if sha((failure/'report.json').read_bytes())!=prior_result.get('raw_report_sha256') or sha(events_raw)!=failure_report.get('events_sha256'):
            raise ValueError('Interrupted installation journal or receipt changed')
        rows=[json.loads(row) for row in events_raw.splitlines()]
        reviews=[row for row in rows if row.get('event')=='migration_plan_reviewed']
        if len(reviews)!=1 or reviews[0].get('manifest')!=manifest:
            raise ValueError('Interrupted operation did not admit this exact migration plan')
        api=backup.WindowsDiskAPI();candidate=backup.select_candidate(api.enumerate())
        if candidate.public()!=report['candidate']:raise ValueError('Recovery diagnosis target changed')
        current=source_backup.perform(api,HELPER.read_bytes(),journal,expected_location_sha256=candidate.public()['location_sha256'],attach_only=True)
        assessment=recovery.assess(plan,(journal.directory/'flash-pass-1.bin').read_bytes(),rows)
        return dict(status='migration_diagnosis_complete',**journal.source_lineage,diagnosis=assessment,
                    current_backup=current,plan_sha256=plan_hash,package_sha256=sha(package),
                    allowed_actions=['verify'] if assessment['status']=='already_written_verify_startup' else [],
                    automatic_resume=False,flash_write_commands_sent=False,
                    diagnosis_scope='Read-only reattachment while the verified RAM helper remains running. Power-loss recovery and automatic resume are not qualified.')
    if operation=='review':
        return dict(status='migration_review_required',source_job=prior_result['source_job'],
                    source_report_sha256=prior_result['source_report_sha256'],plan_sha256=plan_hash,
                    plan=manifest,package_sha256=sha(package),required_confirmation=CONFIRMATION,allowed_actions=['install'] if INSTALL_QUALIFIED else [],
                    install_qualified=INSTALL_QUALIFIED)
    if not INSTALL_QUALIFIED:raise ValueError('V16 migration has not yet passed the release qualification gate')
    if prior_result.get('status')!='migration_review_required' or prior_result.get('plan_sha256')!=plan_hash or request.get('confirmation')!=CONFIRMATION:
        raise ValueError('Installation must match the exact reviewed migration and initialization choice')
    result=writer.perform(backup.WindowsDiskAPI(),HELPER.read_bytes(),journal,plan,expected_candidate=report['candidate'])
    return dict(result,source_job=prior_result['source_job'],source_report_sha256=prior_result['source_report_sha256'],allowed_actions=['verify'])

def process_creation_filetime():
    if os.name!='nt':return None
    from ctypes import wintypes
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.GetCurrentProcess.restype=wintypes.HANDLE
    kernel.GetProcessTimes.argtypes=[wintypes.HANDLE,*([ctypes.POINTER(wintypes.FILETIME)]*4)]
    kernel.GetProcessTimes.restype=wintypes.BOOL
    times=[wintypes.FILETIME() for _ in range(4)]
    if not kernel.GetProcessTimes(kernel.GetCurrentProcess(),*(ctypes.byref(t) for t in times)):
        raise OSError(ctypes.get_last_error(),'Cannot identify recovery worker process lifetime')
    return times[0].dwLowDateTime|(times[0].dwHighDateTime<<32)

@contextmanager
def worker_lease(job):
    """Independent of the parent's normal device lock; never waits or retries."""
    path=job.parent.parent/'recovery-access.lock'
    if path.exists():reject_reparse(path)
    with path.open('a+b') as stream:
        if os.fstat(stream.fileno()).st_size==0:stream.write(b'\0');stream.flush()
        stream.seek(0)
        if os.name=='nt':
            import msvcrt
            try:msvcrt.locking(stream.fileno(),msvcrt.LK_NBLCK,1)
            except OSError as exc:raise ValueError('Another recovery worker is still running') from exc
        else:
            import fcntl
            try:fcntl.flock(stream.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
            except OSError as exc:raise ValueError('Another recovery worker is still running') from exc
        try:yield
        finally:
            stream.seek(0)
            if os.name=='nt':msvcrt.locking(stream.fileno(),msvcrt.LK_UNLCK,1)
            else:fcntl.flock(stream.fileno(),fcntl.LOCK_UN)

def check_launch(job):
    path=job/'recovery-launch.json'
    if path.exists():
        reject_reparse(path)
        state=load_json(path).get('state')
        if state not in ('awaiting_approval','started'):
            raise ValueError('Recovery launch was cancelled or is no longer pending; no hardware action started')

def run_request(path):
    path,request=validate_request(path);job=path.parent
    if (job/'recovery-result.json').exists():raise ValueError('Operation already finished; create a new explicit operation')
    if request['operation']!='review' and (os.name!='nt' or not ctypes.windll.shell32.IsUserAnAdmin()):
        raise ValueError('Windows administrator approval is required for this recovery operation')
    with worker_lease(job):
        check_launch(job)
        return _run_with_lease(job,request)

def _run_with_lease(job,request):
    marker=dict(schema=1,pid=os.getpid(),process_creation_filetime=process_creation_filetime(),
                state='running',operation=request['operation'],started_utc=datetime.now(timezone.utc).isoformat(),result_written=False)
    # Exclusive per-operation admission, independent of the parent's global
    # device lock. Never reuse a crashed worker's operation or erase its marker.
    with (job/'recovery-worker.json').open('xb') as stream:
        stream.write(canonical(marker));stream.flush();os.fsync(stream.fileno())
    journal=None
    try:
        journal=ProgressJournal(job/'recovery-events',job)
        # Recheck after our exclusive worker marker exists: a late-approved
        # UAC child must honor the user's explicit cancellation before MIDI.
        check_launch(job)
        journal.progress('prepare','Preparing the reviewed recovery operation')
        return _run_admitted(job,request,journal)
    finally:
        if journal is not None:journal.close()
        marker.update(state='finished',finished_utc=datetime.now(timezone.utc).isoformat(),
                      result_written=(job/'recovery-result.json').is_file())
        atomic_json(job/'recovery-worker.json',marker)

def _run_admitted(job,request,journal):
    try:
        journal.record('companion_recovery_intent',operation=request['operation'],target=request['target'],automatic_retry=False)
        names=('companion_recovery_worker.py','fm1_v16_source_profile.py','fm1_v16_migration_plan.py',
               'fm1_rom_source.py','fm1_rom_source_backup.py','fm1_rom_source_write.py','fm1_rom_migration_recovery.py','fm1_v16_rom_entry.py')
        journal.record('companion_recovery_source',source_sha256={name:sha((ROOT/'tools'/name).read_bytes()) for name in names},
                       helper_sha256=source.RAW_SHA256,helper_source_commit=source.COMMIT)
        result=process(job,request,journal)
    except BaseException as exc:
        result=dict(status='recovery_transfer_failed',error=f'{type(exc).__name__}: {exc}',allowed_actions=[],automatic_retry=False)
        if journal.source_lineage:result.update(journal.source_lineage)
        journal.record('companion_recovery_failure',**result,traceback=traceback.format_exc())
    report=backup.write_report(journal,result);journal.close()
    result=dict(result,**report,target=request['target'],operation=request['operation'],raw_report_sha256=sha((job/'recovery-events/report.json').read_bytes()))
    if result.get('status') in ('verified_source_double_dump','source_backup_layout_unsupported'):result['source_report_sha256']=result['raw_report_sha256']
    if result.get('status')=='recovery_transfer_failed' and request['operation'] in ('backup','recheck'):
        try:
            _known_running_helper(job,result,request['target']);result['allowed_actions']=['recheck']
        except (ValueError,KeyError,OSError):pass
    if result.get('status')=='recovery_transfer_failed' and request['operation']=='install' and journal.source_lineage and journal.migration_admitted:
        result['allowed_actions']=['diagnose']
    atomic_json(job/'recovery-result.json',result)
    atomic_json(job/'recovery-progress.json',dict(stage='complete' if result['status']!='recovery_transfer_failed' else 'stopped',message='Recovery operation complete' if result['status']!='recovery_transfer_failed' else 'Operation stopped. The diagnostic record and any backup data were saved.'))
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--request',type=Path,required=True)
    args=parser.parse_args()
    result=run_request(args.request)
    print(json.dumps(dict(status=result['status'],allowed_actions=result.get('allowed_actions',[]))),flush=True)
    return 1 if result['status']=='recovery_transfer_failed' else 0

if __name__=='__main__':raise SystemExit(main())
