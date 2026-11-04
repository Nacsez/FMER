"""One durable, inspectable device job at a time. No device work on page load."""
from copy import deepcopy
from datetime import datetime,timezone
import base64
import hashlib
import json
import os
import re
from pathlib import Path
import threading
import traceback
import time
import companion_errors
import companion_stock
import uuid
import companion_archive as archive
import fm1_flash_transport as flash
import fm1_package
import hardware_bridge
import library
import release_firmware
import compatible_firmware
import companion_loadouts
import companion_install_loadout
import companion_recovery


class Jobs:
    def __init__(self,device,root):
        self.device=device;self.root=Path(root);self.guard=threading.RLock();self.jobs={};self.active=None;self.packages={};self.closing=False
        self.recovery=companion_recovery.Recovery(self)

    def capabilities(self):
        return dict(platform=os.name,device_transport='Windows WinMM' if os.name=='nt' else 'Not yet packaged for this platform',
                    device_available=os.name=='nt',firmware='FMER736 native 12', firmware_identity='FM-1_736', native_version=12, voice_modes={'synth': '1-6 voices, one sound', 'tracks': '4 mono tracks, one voice each'},
                    individual_device_delete=False,project_names_on_unit=False,
                    flash_scope='Install FMER or a custom application using the reviewed935 updater and protected layout. The connected unit must pass layout/calibration checks; application behavior and library commands remain separate qualifications.',
                    bundled_firmware=release_firmware.available(),
                    library_local=True,help_offline=True)

    def inspect(self,request):
        library.fields(request,{'action','raw','release'},'firmware inspection')
        if request.get('release'):
            if 'raw' in request:raise ValueError('Choose bundled firmware or a file, not both')
            raw=release_firmware.bundled(request['release'])
        else:
            if not isinstance(request.get('raw'),str) or len(request['raw'])>2*1024*1024:raise ValueError('Firmware file is too large')
            raw=base64.b64decode(request['raw'],validate=True)
        official=companion_stock.known_file_info(raw)
        if official is not None:
            # A recognized publisher asset is useful information, not permission
            # to rewrite a different flash layout. No install token is issued.
            return {**official,'limitation':official['reason'],'stock_restore':request.get('action')=='inspect_stock'}
        if request.get('action')=='inspect_stock':
            report=companion_stock.prepare(raw).report
        else:
            report=release_firmware.inspect_bytes(raw)
            if report is None:
                # Unknown files get a readable compatibility result. No legacy
                # private-evidence lookup and no install token on rejection.
                try:report=compatible_firmware.inspect_bytes(raw)
                except ValueError as error:
                    return dict(product='Selected firmware',installable=False,
                        compatibility='Not compatible with this installer',
                        limitation=str(error),package_sha256=hashlib.sha256(raw).hexdigest())
        token=uuid.uuid4().hex;directory=self.root/token;directory.mkdir(parents=True,exist_ok=False)
        path=directory/'package.fwsc';path.write_bytes(raw)
        report.update(inspection=token,installable=bool(report['runtime_preflight_qualified'] and os.name=='nt'),
                      limitation='Restores the supported original application only; device identity and calibration are preserved. This does not restore original user settings.' if report.get('stock_restore') else 'Checks the unit memory layout and calibration before replacing the application. Stock patch export is not supported. Keep power and USB connected.' if report.get('release_profile') else 'An unqualified or mismatched package cannot be installed. This package needs its matching review record before installation.')
        if report.get('compatible_profile'):
            report['limitation']='Custom firmware: updater and memory layout are compatible, but this application has not been tested as an FMER release. Back up all sounds and projects first. The application may interpret saved data differently, and Companion library management requires a supported FMER 733-736 identity. Install only firmware from a source you trust.'
        (directory/'inspection.json').write_bytes(library.canonical(report));self.packages[token]=(path,report)
        return report

    def _save(self,job):
        directory=self.root/job['id'];directory.mkdir(parents=True,exist_ok=True)
        destination=directory/'job.json';temp=directory/'job.pending.json'
        with temp.open('wb') as stream:stream.write(library.canonical(job));stream.flush();os.fsync(stream.fileno())
        os.replace(temp,destination)

    def status(self,identifier):
        with self.guard:
            if not re.fullmatch(r'[a-f0-9]{32}',identifier):raise ValueError('Unknown operation')
            if identifier not in self.jobs:
                path=self.root/identifier/'job.json'
                if not path.is_file():raise ValueError('Unknown operation')
                job=library.strict_loads(path.read_bytes())
                if job['state']=='running' and job.get('action')!='recovery':
                    job.update(state='interrupted',message='Server stopped during this operation; inspect device state before retrying',error='Operation interrupted; no automatic retry')
                    self._save(job)
                self.jobs[identifier]=job
            job=self.jobs[identifier]
            if job.get('action')=='recovery' and job['state']=='running' and identifier!=self.active:
                directory=self.root/identifier
                if companion_recovery.live_worker(directory):
                    try:
                        progress=companion_recovery._json(directory/'recovery-progress.json')
                        job.update(message=progress.get('message','The recovery worker is still running'),progress=progress)
                    except (OSError,ValueError):pass
                elif (directory/'recovery-result.json').is_file():
                    result=companion_recovery._json(directory/'recovery-result.json')
                    result.update(companion_recovery.presentation(result))
                    failed=result.get('status')=='recovery_transfer_failed'
                    job.update(state='failed' if failed else 'complete',result=result,message=result.get('message','Recovery worker completed'),finished=datetime.now(timezone.utc).isoformat())
                    if failed:job['outcome']=dict(title=result.get('message','Recovery stopped'),explanation='The recovery worker stopped after Companion closed. Its records were retained.',next_step=result.get('next_step','Inspect the saved record before continuing.'))
                    self._save(job)
                else:
                    pending=companion_recovery.pending_approval(directory)
                    job.update(state='interrupted',message='Windows approval may still be pending' if pending else 'Recovery worker stopped without a completion record',error='No automatic retry; inspect the saved recovery operation')
                    if pending:job['result']=dict(status='approval_pending',allowed_actions=['cancel_approval'],message='Cancel any old Windows approval prompt, then cancel this pending recovery approval before starting again.')
                    self._save(job)
            return deepcopy(self.jobs[identifier])

    def backup(self,identifier):
        job=self.status(identifier)
        value=job.get('backup_path') or job.get('progress',{}).get('backup_path')
        if not isinstance(value,str):raise ValueError('No pre-transfer backup is available for this operation')
        path=Path(value).resolve()
        root=(self.device.root/'device-logs').resolve()
        if not path.is_relative_to(root) or path.name!='unit-backup.fmer-backup.json':
            raise ValueError('Backup is outside the operation archive')
        raw=path.read_bytes()
        if len(raw)>library.MAX_FILE_BYTES:raise ValueError('Backup exceeds size limit')
        value=library.strict_loads(raw);archive.validate(value)
        return value

    def start(self,request):
        library.fields(request,{'action','request','inspection','confirmation','loadout','unit_profile','operation','recovery'},'operation')
        companion_recovery.assert_device_available(self.root.parent,allow_pending=request.get('recovery') if request.get('action')=='recovery' and request.get('operation')=='cancel_approval' else None)
        unit=None
        if request.get('unit_profile'):
            if not hasattr(self,'units'):raise ValueError('Named unit profiles are unavailable')
            selected_unit=self.units.get(request['unit_profile'])
            unit=dict(id=selected_unit['id'],name=selected_unit['name'],hardware_identity_verified=False)
        library.choice(request.get('action'),{'device','install','recovery'},'operation')
        if request['action']=='recovery':
            if 'loadout' in request or 'request' in request:raise ValueError('Recovery uses its own reviewed workflow; choose instrument loadouts after FMER startup verification')
            self.recovery.validate(request)
        elif 'operation' in request or 'recovery' in request:raise ValueError('Recovery fields require a recovery operation')
        elif request['action']=='device':
            if request.get('loadout') is not None:raise ValueError('Loadout installation requires a firmware job')
            req=request.get('request')
            if not isinstance(req,dict):raise ValueError('Missing device operation')
            if req.get('action') not in {'community_capture','probe','backup_all','restore_all','deploy_library','instrument_rename','instrument_copy','instrument_swap','pull','push','load','project_pull','project_push','project_load','project_save','catalog','project_catalog','record','stop_recording','battery_history','midi_read','midi_set','reset_defaults','reset_user','clear_user'}:raise ValueError('Unsupported device operation')
            if req['action']=='restore_all':archive.validate(req.get('backup'))
        else:
            selected=self.packages.get(request.get('inspection'))
            if not selected or not selected[1]['installable']:raise ValueError('Select a qualified firmware package first')
            if request.get('confirmation')!='Install '+selected[1]['product']:raise ValueError('Confirm the exact firmware target')
            if request.get('loadout') is not None:
                if selected[1].get('release_profile') not in __import__('release_firmware').PROFILE_FORMATS:raise ValueError('Automatic loadouts require the included FMER release, not stock or custom firmware')
                checked=companion_loadouts.bank_assignment(request['loadout'])
                if request['loadout'].get('confirmation')!=checked['plan']['confirmation']:raise ValueError('Confirm the reviewed loadout')
        with self.guard:
            if self.closing:raise library.LibraryConflict('Companion is closing. Reopen it to continue.')
            if self.active is not None:raise library.LibraryConflict('A device operation is already running')
            identifier=uuid.uuid4().hex
            job=dict(id=identifier,action=request['action'],state='running',message='Preparing operation',operation=request.get('operation',request.get('request',{}).get('action',request['action'])),progress={},created=datetime.now(timezone.utc).isoformat(),result=None,error=None)
            if unit:job['unit_profile']=unit
            self.jobs[identifier]=job;self.active=identifier;self._save(job)
            threading.Thread(target=self._run,args=(identifier,deepcopy(request)),daemon=True).start()
            return deepcopy(job)

    def _run(self,identifier,request):
        def progress(message,**details):
            with self.guard:
                self.jobs[identifier].update(message=message,progress=details)
                if details.get('backup_path'):self.jobs[identifier]['backup_path']=details['backup_path']
                if details.get('identity'):self.jobs[identifier]['identity']=details['identity']
                if details.get('discovery'):
                    history=self.jobs[identifier].setdefault('diagnostics',{}).setdefault('discovery',[])
                    history.append(deepcopy(details['discovery']))
                    del history[:-8]
                self._save(self.jobs[identifier])
        try:
            if request['action']=='recovery':
                with self.device.lock._lock():
                    self.device.stop_recording()
                    result=self.recovery.run(identifier,request,progress)
                with self.guard:self.jobs[identifier]['result']=deepcopy(result)
                if result.get('status')=='recovery_transfer_failed':
                    raise ValueError(result.get('error','Recovery did not complete'))
            elif request['action']=='device':result=self.device.dispatch(request['request'],progress)
            else:
                path,report=self.packages[request['inspection']]
                package=companion_stock.prepare(path.read_bytes()) if report.get('stock_restore') else flash.qualify_package(path,report['package_sha256'],report['loader_sha256'])
                if not report.get('stock_restore'):flash.require_write_qualification(package) # Recheck all pins immediately before port access.
                if os.name!='nt':raise ValueError('Firmware transport is currently qualified on Windows only')
                with self.device.lock._lock():
                    self.device.stop_recording()
                    progress('Preparing firmware installation')
                    last_progress=[0.0]
                    def update_progress(event,**values):
                        if event=='identity':progress('Connected to '+values['identity'],identity=values['identity'])
                        elif event in ('discovery_ports','discovery_timeout'):
                            progress('Checking the FM-1 USB MIDI connection',discovery=dict(event=event,**values))
                        elif event=='compatibility_metadata':progress('Device compatibility details collected',metadata=values['metadata'])
                        elif event=='metadata_page':
                            with self.guard:self.jobs[identifier].setdefault('diagnostics',{}).setdefault('metadata_pages',[]).append(values)
                            progress('Reading compatibility details',done=values['page']+1,total=20,unit='pages')
                        elif event=='update_phase':progress(values['phase'],phase=values['phase'])
                        elif event=='accepted_request' and (time.monotonic()-last_progress[0]>.2 or values.get('terminal')):
                            last_progress[0]=time.monotonic()
                            progress('Preparing updater' if values['stage']==1 else 'Transferring firmware',
                                     done=values['covered_required_bytes'],total=values['required_bytes'],unit='bytes',stage=values['stage'])
                    journal=flash.Journal(self.root/identifier/'flash',progress=update_progress)
                    try:
                        loadout_result=None
                        if request.get('loadout') is not None or package.report.get('release_profile'):
                            def checkpoint(value):
                                with self.guard:
                                    self.jobs[identifier]['result']=deepcopy(value)
                                    if value.get('backup_path'):self.jobs[identifier]['backup_path']=value['backup_path']
                                    self._save(self.jobs[identifier])
                            loadout_result=companion_install_loadout.run(hardware_bridge.WinMM(),package,journal,request.get('loadout'),
                                self.device.root/'device-logs'/identifier,progress,checkpoint)
                        elif report.get('stock_restore'):companion_stock.perform(hardware_bridge.WinMM(),path.read_bytes(),journal)
                        else:flash.perform_update(hardware_bridge.WinMM(),package,journal)
                        result=dict(success=True,firmware=report['product'],package_sha256=report['package_sha256'],journal=str(journal.directory))
                        if loadout_result is not None:result.update(loadout_result)
                    finally:journal.close()
            with self.guard:self.jobs[identifier].update(state='complete',message=result.get('message','Operation complete') if request['action']=='recovery' else 'Operation complete',result=result)
        except Exception as e:
            with self.guard:self.jobs[identifier].update(state='failed',message='Operation stopped. Your diagnostic record has been saved.',error=(str(e)+' The instrument stopped responding while preparing the updater. Close other MIDI apps, power the unit off and on, reconnect it, then Check connection before retrying. If it repeats, export this operation record; changing cables is unlikely to help.' if 'Stage 1 timed out' in str(e) else str(e)),traceback=traceback.format_exc())
        finally:
            with self.guard:
                job=self.jobs[identifier]
                if job['state']=='failed':job['outcome']=companion_errors.explain(job.get('error',''),bool(job.get('progress',{}).get('metadata')))
                if job['state']=='failed' and request['action']=='recovery' and job.get('result'):
                    result=job['result']
                    job['outcome']=dict(title=result.get('message','Recovery stopped'),explanation='The recovery operation did not finish. Its records and any backup files remain on this computer.',next_step=result.get('next_step','Export the operation record before continuing.'))
                if job['state']=='failed' and (job.get('result') or {}).get('firmware_installed'):
                    count=len(job['result'].get('completed',[]))
                    job['outcome']=dict(title='FMER installed; loadout needs attention',
                        explanation=f'Firmware installation completed, but the full operation did not finish. {count} instrument writes were verified. '+str(job.get('error','')),
                        next_step='Download the backup and operation record. Check the connection, then review the installed bank before explicitly sending the profile again. Firmware does not need to be reinstalled.')
                self.jobs[identifier]['finished']=datetime.now(timezone.utc).isoformat();self.active=None;self._save(self.jobs[identifier])
