# SPDX-License-Identifier: GPL-3.0-only
"""Explicit, serialized Companion recovery orchestration; no import-time access.

The browser chooses operation IDs, never physical targets, paths or executables.
The separately reviewed elevated worker performs ROM access. A successful write
still requires a physical restart and a separate normal-MIDI verification.
"""
from __future__ import annotations

import ctypes
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

import fm1_flash_transport as flash
import hardware_bridge
import library
import unit_endpoints
import fm1_bench
import fm1_clock_boot

ROOT = Path(__file__).resolve().parents[1]
OPERATIONS = {'identify', 'usb_diagnosis', 'backup', 'recheck', 'review', 'install', 'diagnose', 'verify', 'cancel_approval'}
CONFIRM_BACKUP = 'Enter V16 recovery and back up this unit'
CONFIRM_INSTALL = 'Replace V16 with FMER and initialize FMER storage'
TOKEN = re.compile(r'[a-f0-9]{32}')
BACKUP_FILES = {'original-rom.bin': 'flash-pass-1.bin',
                'verification-rom.bin': 'flash-pass-2.bin',
                'readback-report.json': 'report.json'}


def _json(path: Path) -> dict:
    raw = path.read_bytes()
    if len(raw) > 8 * 1024 * 1024:
        raise ValueError('Recovery record exceeds its size limit')
    value = library.strict_loads(raw)
    if not isinstance(value, dict):
        raise ValueError('Invalid recovery record')
    return value


def _atomic(path: Path, value: dict):
    temp = path.with_suffix('.pending.json')
    with temp.open('wb') as stream:
        stream.write(library.canonical(value)); stream.flush(); os.fsync(stream.fileno())
    os.replace(temp, path)


def process_matches(pid, creation):
    """True live exact process, False exited/reused PID, None access unknown."""
    if os.name != 'nt':
        return None
    from ctypes import wintypes
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
    kernel.OpenProcess.restype=wintypes.HANDLE
    kernel.GetProcessTimes.argtypes=[wintypes.HANDLE]+[ctypes.POINTER(wintypes.FILETIME)]*4
    kernel.GetProcessTimes.restype=wintypes.BOOL
    kernel.WaitForSingleObject.argtypes=[wintypes.HANDLE,wintypes.DWORD]
    kernel.WaitForSingleObject.restype=wintypes.DWORD
    kernel.CloseHandle.argtypes=[wintypes.HANDLE]
    handle=kernel.OpenProcess(0x1000|0x100000,False,pid)
    if not handle:
        return False if ctypes.get_last_error()==87 else None
    try:
        if kernel.WaitForSingleObject(handle,0)==0:return False
        times=[wintypes.FILETIME() for _ in range(4)]
        if not kernel.GetProcessTimes(handle,*[ctypes.byref(item) for item in times]):return None
        actual=(times[0].dwHighDateTime<<32)|times[0].dwLowDateTime
        return actual==creation
    finally:kernel.CloseHandle(handle)


def live_worker(directory):
    marker=directory/'recovery-worker.json'
    if not marker.is_file():return False
    try:
        value=_json(marker)
        # The worker commits this after device handles and journal close; its
        # process lease is released by the immediately following finally block.
        # Offline Review shares the still-live Companion PID, so process
        # liveness alone would permanently block subsequent operations.
        if value.get('state')=='finished':return False
        if type(value.get('pid')) is not int or type(value.get('process_creation_filetime')) is not int:return True
        return process_matches(value['pid'],value['process_creation_filetime']) is not False
    except (OSError,ValueError):return True


def pending_approval(directory):
    if (directory/'recovery-worker.json').exists():return False
    path=directory/'recovery-launch.json'
    if not path.exists():return False
    try:return _json(path).get('state') in ('awaiting_approval','started')
    except (OSError,ValueError):return True


def assert_device_available(data_root, *, allow_pending=None):
    for directory in (Path(data_root)/'operations').glob('*'):
        if not TOKEN.fullmatch(directory.name):continue
        if live_worker(directory):
            raise library.LibraryConflict('A recovery worker is still running. Keep its unit connected and open Firmware to view the saved operation. No second device action can start.')
        if directory.name!=allow_pending and pending_approval(directory):
            raise library.LibraryConflict('A previous Windows approval may still be pending. Cancel that prompt, then open Firmware and cancel its saved pending approval before starting another device action.')


def launch_worker(request_path: Path, progress):
    """Run the one packaged worker with UAC, hidden console, and wait for exit.

    No timer terminates an in-progress ROM write. UI HTTP requests remain served
    by the normal process while its serialized device job waits here.
    """
    if _json(request_path).get('operation') == 'review':
        import companion_recovery_worker
        progress('Reviewing the backed-up V16 layout and new FMER storage', phase='review')
        return companion_recovery_worker.run_request(request_path)
    if os.name != 'nt':
        raise ValueError('V16 recovery is currently available on Windows only')
    import fm1_rom_source
    helper=ROOT/'recovery/rom-source-loader.bin'
    if not helper.is_file():
        raise ValueError('The included recovery reader is missing. Extract the complete Companion ZIP into a new folder and reopen it. No recovery command was sent.')
    fm1_rom_source.wire_image(helper.read_bytes())
    from ctypes import wintypes
    worker = ROOT / 'tools/companion_recovery_worker.py'
    if not worker.is_file():
        raise ValueError('This package does not include the reviewed recovery worker')
    executable = Path(sys.executable)
    windowless = executable.with_name('pythonw.exe')
    if windowless.is_file():
        executable = windowless

    class ExecuteInfo(ctypes.Structure):
        _fields_ = [('cbSize', wintypes.DWORD), ('fMask', wintypes.ULONG),
                    ('hwnd', wintypes.HWND), ('lpVerb', wintypes.LPCWSTR),
                    ('lpFile', wintypes.LPCWSTR), ('lpParameters', wintypes.LPCWSTR),
                    ('lpDirectory', wintypes.LPCWSTR), ('nShow', ctypes.c_int),
                    ('hInstApp', wintypes.HINSTANCE), ('lpIDList', ctypes.c_void_p),
                    ('lpClass', wintypes.LPCWSTR), ('hkeyClass', wintypes.HKEY),
                    ('dwHotKey', wintypes.DWORD), ('hIcon', wintypes.HANDLE),
                    ('hProcess', wintypes.HANDLE)]

    shell = ctypes.WinDLL('shell32', use_last_error=True)
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    shell.ShellExecuteExW.argtypes = [ctypes.POINTER(ExecuteInfo)]
    shell.ShellExecuteExW.restype = wintypes.BOOL
    kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel.WaitForSingleObject.restype = wintypes.DWORD
    kernel.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    kernel.GetExitCodeProcess.restype = wintypes.BOOL
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    params = subprocess.list2cmdline(['-B', str(worker), '--request', str(request_path)])
    info = ExecuteInfo(cbSize=ctypes.sizeof(ExecuteInfo), fMask=0x40 | 0x100,
                       lpVerb='runas', lpFile=str(executable), lpParameters=params,
                       lpDirectory=str(ROOT), nShow=0)
    progress('Approve the Windows administrator prompt to continue', phase='administrator')
    _atomic(request_path.parent/'recovery-launch.json',dict(state='awaiting_approval',created=datetime.now(timezone.utc).isoformat()))
    if not shell.ShellExecuteExW(ctypes.byref(info)):
        code = ctypes.get_last_error()
        _atomic(request_path.parent/'recovery-launch.json',dict(state='cancelled',error=code))
        if code == 1223:
            raise ValueError('Administrator approval was cancelled. No recovery worker started. Select the action again when ready.')
        raise OSError(code, 'Windows could not start the recovery worker')
    _atomic(request_path.parent/'recovery-launch.json',dict(state='started'))
    latest = None
    changed=time.monotonic();advised=False
    try:
        while True:
            try:
                item = _json(request_path.parent / 'recovery-progress.json')
                if item != latest:
                    latest = item
                    changed=time.monotonic();advised=False
                    details = {key: item[key] for key in ('done', 'total', 'unit', 'phase', 'stage') if key in item}
                    progress(str(item.get('message') or 'Working on recovery'), **details)
            except (OSError, ValueError, TypeError):
                pass  # an atomic progress replacement may briefly be unavailable
            if not advised and time.monotonic()-changed>30:
                advised=True
                progress('Still waiting for the recovery worker. Keep power and USB connected; no automatic retry or cancellation is being performed.',phase='waiting')
            state = kernel.WaitForSingleObject(info.hProcess, 250)
            if state == 0:
                break
            if state != 258:
                # Do not release the device lock while an elevated worker may
                # still be running. A failed wait is retried, never a write.
                time.sleep(.25)
        code = wintypes.DWORD()
        if not kernel.GetExitCodeProcess(info.hProcess, ctypes.byref(code)):
            raise OSError(ctypes.get_last_error(), 'Unable to read recovery process completion')
    finally:
        kernel.CloseHandle(info.hProcess)
    path = request_path.parent / 'recovery-result.json'
    if not path.is_file():
        raise ValueError(f'Recovery stopped without a final record (process {code.value}). Keep the unit connected and export the operation record. No automatic retry was attempted.')
    result = _json(path)
    if code.value and result.get('status') not in ('failed', 'recovery_transfer_failed'):
        raise ValueError(f'Recovery process ended with code {code.value}; its record must be checked before continuing')
    return result


def physical_target(rows):
    if any(len(rows[group])!=1 for group in ('inputs','outputs')):
        raise ValueError('Exactly one physical USB MIDI input and output are required')
    selected=(rows['inputs'][0],rows['outputs'][0])
    if not re.fullmatch(r'[a-f0-9]{64}',selected[0].get('interface_sha256','')) or selected[0].get('interface_sha256')!=selected[1].get('interface_sha256'):
        raise ValueError('MIDI input/output physical interfaces differ')
    common=set(selected[0].get('location_paths',[]))&set(selected[1].get('location_paths',[]))
    eligible=[]
    for location in common:
        try:unit_endpoints.filter_location(rows,location)
        except ValueError:continue
        eligible.append(location)
    # Stock016 exposes one PCI path plus an ACPI alias on the qualified unit.
    # Additional PCI paths can be virtual aliases rather than physical leaves;
    # do not guess which one will survive the transition to ROM USB.
    if len(eligible)!=1:
        raise ValueError('Windows reported ambiguous physical USB locations. Connect the V16 unit directly to a computer USB port and identify it again.')
    return dict(location=eligible[0],interface_sha256=selected[0]['interface_sha256'])


def identify(progress, directory: Path) -> dict:
    """Identify exactly one physical stock016 pair without resetting it."""
    api = hardware_bridge.WinMM()
    ports = api.enumerate()
    ports = {group: [row for row in ports[group] if flash.PORT_NAME.fullmatch(row['name'])]
             for group in ('inputs', 'outputs')}
    if any(len(ports[group]) != 1 for group in ports):
        raise ValueError('Connect only the V16 unit for recovery. Exactly one FM-1 MIDI input and output are required.')
    rows = unit_endpoints.annotate(api, ports)
    selected = (rows['inputs'][0], rows['outputs'][0])
    target=physical_target(rows)
    journal = flash.Journal(directory / 'identification')
    try:
        progress('Identifying the connected V16 unit', phase='identify')
        with flash.MidiSession(api, selected, journal) as session:
            identity = session.identify()
            if identity != 'FM-1_016':
                raise ValueError(f'This recovery route requires Original V16; the unit reports {identity}. Use ordinary firmware installation for supported FMER or V15.')
        return dict(status='v16_identified', identity=identity, target=target,
                    allowed_actions=['backup'], flash_writes=False,
                    message='Original V16 identified. The next action enters recovery and reads two complete backups; it does not write firmware.')
    finally:
        journal.close()


class Recovery:
    def __init__(self, jobs):
        self.jobs = jobs

    def prior(self, identifier):
        if not isinstance(identifier, str) or not TOKEN.fullmatch(identifier):
            raise ValueError('Choose an existing recovery operation')
        job = self.jobs.status(identifier)
        if job.get('action') != 'recovery' or not isinstance(job.get('result'), dict):
            raise ValueError('This operation is not a recovery checkpoint')
        return job

    def validate(self, request):
        operation = request.get('operation')
        if operation not in OPERATIONS:
            raise ValueError('Unknown recovery action')
        if operation in ('identify','usb_diagnosis'):
            if request.get('recovery') or request.get('confirmation'):
                raise ValueError('Identify starts a new recovery session')
            return
        if operation=='cancel_approval':
            identifier=request.get('recovery')
            if not isinstance(identifier,str) or not TOKEN.fullmatch(identifier):raise ValueError('Choose a saved pending approval')
            directory=self.jobs.root/identifier
            if live_worker(directory) or not pending_approval(directory):raise ValueError('No cancellable pending approval remains; refresh the recovery record')
            if request.get('confirmation')!='Cancel pending recovery approval':raise ValueError('Confirm that the previous Windows approval prompt has been cancelled')
            return
        previous = self.prior(request.get('recovery'))
        result = previous['result']
        if operation not in result.get('allowed_actions', []):
            raise ValueError('This recovery action is not available from the saved checkpoint. Review its next step first.')
        if operation == 'backup' and request.get('confirmation') != CONFIRM_BACKUP:
            raise ValueError('Confirm entering recovery and making the full-ROM backup')
        if operation == 'install' and request.get('confirmation') != result.get('required_confirmation'):
            raise ValueError('Confirm the exact reviewed V16 migration and new FMER storage')
        if operation in ('review', 'install'):
            selected = self.jobs.packages.get(request.get('inspection'))
            if not selected or not selected[1].get('installable') or selected[1].get('release_profile') != 'fm1-compatible-to-736-r2':
                raise ValueError('Inspect the included FMER736 revision2 package before reviewing V16 migration')
            if operation == 'install' and selected[1].get('package_sha256') != result.get('package_sha256'):
                raise ValueError('The firmware package differs from the reviewed migration. Review this package first.')

    def run(self, identifier, request, progress):
        self.validate(request)  # repeat against durable state immediately before work
        directory = self.jobs.root / identifier
        operation = request['operation']
        if operation=='usb_diagnosis':
            import fm1_usb_recovery_diagnosis
            progress('Inspecting Windows USB device information; no instrument commands are sent',phase='inspect')
            result=fm1_usb_recovery_diagnosis.inspect()
            _atomic(directory/'recovery-result.json',result)
            return result
        if operation=='cancel_approval':
            import companion_recovery_worker
            prior=self.jobs.root/request['recovery']
            with companion_recovery_worker.worker_lease(prior):
                if live_worker(prior):raise ValueError('The recovery worker started; wait for it to finish')
                _atomic(prior/'recovery-launch.json',dict(state='cancelled',cancelled_utc=datetime.now(timezone.utc).isoformat()))
            return dict(status='approval_cancelled',allowed_actions=[],message='Pending approval cancelled. Identify the connected unit again before starting a new recovery.')
        if operation == 'identify':
            result = identify(progress, directory)
            _atomic(directory / 'recovery-result.json', result)
            return result
        previous = self.prior(request['recovery'])
        target = previous['result'].get('target')
        if not isinstance(target, dict):
            raise ValueError('Recovery checkpoint is missing its verified physical target')
        if operation == 'verify':
            return self.verify(directory, previous, progress)
        parent_path = self.jobs.root / previous['id'] / 'recovery-result.json'
        payload = dict(schema=1, operation=operation, target=target)
        if operation != 'backup':
            payload.update(prior_job=previous['id'], prior_report_sha256=hashlib.sha256(parent_path.read_bytes()).hexdigest())
        if operation == 'install':
            payload['confirmation'] = request['confirmation']
        if operation in ('review', 'install'):
            source, report = self.jobs.packages[request['inspection']]
            if hashlib.sha256(source.read_bytes()).hexdigest() != report['package_sha256']:
                raise ValueError('Reviewed firmware bytes changed; inspect the package again')
            shutil.copyfile(source, directory / 'package.fwsc')
        elif operation=='diagnose':
            source=self.jobs.root/previous['id']/'package.fwsc'
            expected=previous['result'].get('package_sha256')
            if not expected or hashlib.sha256(source.read_bytes()).hexdigest()!=expected:
                raise ValueError('The interrupted installation package no longer matches its receipt')
            shutil.copyfile(source,directory/'package.fwsc')
        _atomic(directory / 'recovery-request.json', payload)
        result = launch_worker(directory / 'recovery-request.json', progress)
        # Retain the service-selected target in every checkpoint. The worker
        # must report the same one; it cannot substitute a second USB unit.
        if result.get('target', target) != target:
            raise ValueError('Recovery worker returned a different physical target')
        result['target'] = target
        result['operation'] = operation
        if operation in ('review', 'install'):
            result['package_sha256'] = report['package_sha256']
        result.update(presentation(result))
        _atomic(directory / 'recovery-result.json', result)
        return result

    def image_verification(self, previous):
        """Bind repeated startup checks to the durable original ROM readback.

        This is evidence of the earlier image verification, not a new live flash
        read or permission to reinstall. Completed diagnosis remains a readback
        proof rather than being relabeled as a successful writer transaction.
        """
        current = previous['result']
        retained = current.get('image_verification')
        identifier = retained.get('job') if isinstance(retained, dict) else previous['id']
        if not isinstance(identifier, str) or not TOKEN.fullmatch(identifier):
            raise ValueError('The saved installation verification record is missing')
        path = self.jobs.root / identifier / 'recovery-result.json'
        raw = path.read_bytes(); saved = _json(path)
        digest = hashlib.sha256(raw).hexdigest()
        if retained and retained.get('result_sha256') != digest:
            raise ValueError('The saved installation verification record changed')
        for key in ('target', 'source_job', 'source_report_sha256', 'package_sha256'):
            if saved.get(key) != current.get(key):
                raise ValueError('Installation verification lineage differs: ' + key)
        for key in ('source_report_sha256', 'package_sha256', 'raw_report_sha256'):
            if not re.fullmatch(r'[a-f0-9]{64}', str(saved.get(key, ''))):
                raise ValueError('Installation verification is missing its ' + key)
        report_path = path.parent / 'recovery-events' / 'report.json'
        if hashlib.sha256(report_path.read_bytes()).hexdigest() != saved['raw_report_sha256']:
            raise ValueError('The installation readback report changed')
        report = _json(report_path)
        if report.get('status') != saved.get('status') or report.get('package_sha256') != saved['package_sha256']:
            raise ValueError('The installation readback report does not match its checkpoint')
        if saved['status'] == 'verified_rom_migration_restart_required':
            method = 'verified_write_readback'
            rom_hash = saved.get('after_sha256')
            if report.get('after_sha256') != rom_hash:
                raise ValueError('The verified image differs from the installation report')
        elif saved['status'] == 'migration_diagnosis_complete':
            method = 'completed_image_readback_diagnosis'
            diagnosis = saved.get('diagnosis', {})
            if (report.get('diagnosis') != diagnosis or diagnosis.get('status') != 'already_written_verify_startup'
                    or diagnosis.get('protected_intervals_unchanged') is not True
                    or diagnosis.get('current_sha256') != diagnosis.get('target_sha256')):
                raise ValueError('Read-only diagnosis did not verify a complete protected image')
            rom_hash = diagnosis.get('current_sha256')
        else:
            raise ValueError('No completed image readback is available for startup verification')
        if not re.fullmatch(r'[a-f0-9]{64}', str(rom_hash)):
            raise ValueError('The verified image checksum is missing')
        source = self.prior(saved.get('source_job'))['result']
        if (source.get('status') not in ('verified_source_double_dump', 'recovery_backup_ready')
                or source.get('raw_report_sha256') != saved['source_report_sha256']
                or source.get('target') != saved.get('target')):
            raise ValueError('The original verified backup lineage differs')
        source_report = self.jobs.root / saved['source_job'] / 'recovery-events' / 'report.json'
        if hashlib.sha256(source_report.read_bytes()).hexdigest() != saved['source_report_sha256']:
            raise ValueError('The original backup report changed')
        if saved['target']['location'] not in _json(source_report).get('candidate', {}).get('location_paths', []):
            raise ValueError('The original backup belongs to a different USB location')
        proof = dict(job=identifier, result_sha256=digest, raw_report_sha256=saved['raw_report_sha256'],
                     package_sha256=saved['package_sha256'], rom_sha256=rom_hash, method=method)
        if retained and proof != retained:
            raise ValueError('The saved image-verification evidence changed')
        return proof

    def verify(self, directory, previous, progress):
        prior = previous['result']; target = prior['target']
        proof = self.image_verification(previous)  # Validate before opening MIDI.
        result = dict(status='verified_rom_migration_restart_required', target=target,
                      source_job=prior['source_job'], source_report_sha256=prior['source_report_sha256'],
                      package_sha256=prior['package_sha256'], image_verification=proof,
                      installed_image_verified=True, fmer_startup_verified=False,
                      allowed_actions=['verify'], flash_writes=False,
                      image_verification_scope='Saved complete ROM readback; startup verification does not reread flash',
                      verification_scope='Normal FMER identity, native state, ready storage, initialized audio and admitted current startup clock; not a full performance or audible-output test')
        def finish():
            result.update(presentation(result))
            _atomic(directory / 'recovery-result.json', result)
            return result
        journal = flash.Journal(directory / 'startup-verification')
        try:
            import fm1_native_bridge_v29 as bridge
            progress('Checking FMER storage, audio initialization and startup clock', phase='verify')
            api = hardware_bridge.WinMM()
            rows = unit_endpoints.filter_location(unit_endpoints.annotate(api, api.enumerate()), target['location'])
            if any(len(rows[group]) != 1 for group in ('inputs', 'outputs')):
                result['verification_error'] = 'The migrated unit is not present as a normal MIDI input/output pair on its original USB port.'
                return finish()
            with flash.MidiSession(api, (rows['inputs'][0], rows['outputs'][0]), journal) as session:
                identity = session.identify(); result['identity'] = identity
                if identity != bridge.IDENTITY:
                    result['verification_error'] = f'Expected FMER736 after restart; received {identity}.'
                    return finish()
                result['status'] = 'fmer_installed_startup_unqualified'
                client = bridge.NativeBridge(session, journal)
                # Gather independent evidence even if one runtime query fails.
                errors = {}
                try:result['diagnostics'] = fm1_bench.query(session, journal, 2)
                except Exception as exc:errors['diagnostics'] = f'{type(exc).__name__}: {exc}'
                try:
                    raw, state = client.snapshot()
                    result['native_sha256'] = hashlib.sha256(raw).hexdigest()
                except Exception as exc:errors['native'] = f'{type(exc).__name__}: {exc}'
                try:result['store'] = client.store_status()
                except Exception as exc:errors['store'] = f'{type(exc).__name__}: {exc}'
                try:
                    diagnostic = result.get('diagnostics', {})
                    result['clock'] = fm1_clock_boot.parse(client.request(fm1_clock_boot.request(), 'recovery_startup_clock'),
                        safe_mode=bool(diagnostic['audio_paused']) if 'audio_paused' in diagnostic else None)
                except Exception as exc:errors['clock'] = f'{type(exc).__name__}: {exc}'
                if errors:result['verification_errors'] = errors
                diagnostic = result.get('diagnostics', {})
                checks = dict(native_valid='native_sha256' in result,
                    storage_ready=result.get('store', {}).get('ready') == 1,
                    audio_initialized=diagnostic.get('dsp_init_failed') == 0,
                    audio_running=diagnostic.get('audio_paused') == 0,
                    clock_profile=result.get('clock', {}).get('current_boot_qualified') is True)
                result['startup_checks'] = checks
                if all(checks.values()) and not errors:
                    result.update(status='fmer_verified', fmer_startup_verified=True, allowed_actions=[])
            return finish()
        except (OSError, RuntimeError, ValueError) as exc:
            # A disconnected/unready runtime is not a failed flash transaction.
            result['verification_error'] = f'{type(exc).__name__}: {exc}'
            if result.get('identity') == bridge.IDENTITY:
                result.update(status='fmer_installed_startup_unqualified',
                              fmer_startup_verified=False, allowed_actions=['verify'])
            return finish()
        finally:
            journal.close()

    def summaries(self):
        rows = []
        for path in sorted(self.jobs.root.glob('*/job.json'), reverse=True):
            if not TOKEN.fullmatch(path.parent.name):
                continue
            try:
                job = self.jobs.status(path.parent.name)
                if job.get('action') != 'recovery':
                    continue
                result = job.get('result') or {}
                rows.append(dict(id=job['id'], created=job['created'], state=job['state'],
                                 status=result.get('status', job['state']), message=result.get('message', job.get('message', '')),
                                 allowed_actions=result.get('allowed_actions', []),pending_approval=pending_approval(path.parent)))
            except (OSError, ValueError):
                continue
        return dict(operations=sorted(rows, key=lambda row: row['created'], reverse=True)[:40])

    def backup_file(self, identifier, name):
        if name not in BACKUP_FILES:
            raise ValueError('Unknown recovery backup file')
        job = self.prior(identifier)
        source = job['result'].get('source_job', identifier)
        if not isinstance(source, str) or not TOKEN.fullmatch(source):
            raise ValueError('No verified original ROM backup is available')
        original = self.prior(source)
        if original['result'].get('status') not in ('verified_source_double_dump', 'recovery_backup_ready','source_backup_layout_unsupported'):
            raise ValueError('The original ROM backup did not complete verification')
        root = self.jobs.root.resolve()
        path = (root / source / 'recovery-events' / BACKUP_FILES[name]).resolve()
        if not path.is_relative_to(root / source) or not path.is_file():
            raise ValueError('Recovery backup is missing or outside this operation archive')
        raw = path.read_bytes()
        receipt = path.parent / 'report.json'
        if hashlib.sha256(receipt.read_bytes()).hexdigest() != original['result'].get('raw_report_sha256'):
            raise ValueError('Recovery backup report no longer matches its saved record')
        if name.endswith('.bin'):
            expected = original['result'].get('rom_sha256')
            if len(raw) != 1024 * 1024 or hashlib.sha256(raw).hexdigest() != expected:
                raise ValueError('Recovery backup checksum does not match its verified record')
        return raw


def presentation(result):
    status = result.get('status')
    if status == 'fmer_verified':
        return dict(message='FMER736 is running; its instrument storage, audio initialization and startup clock checks passed.',
                    next_step='You can now manage banks and projects or apply your chosen instrument loadouts. This startup check does not replace playing and testing the instrument.')
    if status == 'fmer_installed_startup_unqualified':
        return dict(message='FMER is installed and responding, but its startup checks need attention.',
                    next_step='The verified FMER image and original backup remain intact. Leave the unit connected and select Check startup again, or download the backup and export the operation record for support. No firmware will be rewritten. This recovery workflow keeps loadout deployment unavailable until storage, audio and the startup clock pass.')
    if status=='source_backup_layout_unsupported':
        return dict(message='The complete ROM backup is verified, but this installed layout is not supported for migration.',
                    next_step='Download the original ROM and its report. No firmware was written. Turn the unit off, unplug USB for five seconds, then power on and reconnect to return to its original application. Retrying this migration cannot make an unsupported layout compatible.')
    if status=='migration_diagnosis_complete':
        verified='verify' in result.get('allowed_actions',[])
        return dict(message='Read-only installation diagnosis completed.',
                    next_step='The planned image is present. Power off, unplug USB for five seconds, power on and reconnect, then verify FMER.' if verified else
                    'The saved original ROM and current diagnostic reads are retained. No write was resumed. Keep the operation record and original backup; this interrupted state requires a separately reviewed recovery procedure.')
    if status == 'verified_source_double_dump':
        return dict(message='Two complete ROM backups match. Download the original before continuing.',
                    next_step='Review migration to see what will change. The unit is still in recovery mode; no firmware has been written.')
    if status == 'migration_review_required':
        return dict(message='Review the V16 migration before installing.',
                    next_step='V16 instruments and sequences are archived in the original ROM; they are not converted. FMER starts with new instrument banks and projects. Boot code, identity and calibration remain protected.' if result.get('install_qualified') else
                    'The backup and review are complete, but this package has not qualified installation. Download the original ROM. Power off, unplug for five seconds and reconnect to return to V16.')
    if status == 'verified_rom_migration_restart_required':
        return dict(message='The FMER image is verified. A physical restart is required.',
                    next_step='Turn this unit off, unplug USB for five seconds, then power it on and reconnect to the same USB port. Select Verify FMER after restart. Installation is not finished until that check passes.')
    if status == 'recovery_transfer_failed':
        retry = 'recheck' in result.get('allowed_actions', [])
        diagnose = 'diagnose' in result.get('allowed_actions', [])
        read_only=result.get('operation') in ('backup','recheck')
        return dict(message='Recovery paused; the diagnostic record has been saved.',
                    next_step='Windows interrupted the recovery read. Leave the unit powered on and connected, then select Recheck backup. If Windows no longer lists it, reconnect USB to the same port without powering off. This only reconnects to the verified reader and repeats the backup; it does not retry firmware writing.' if retry else
                    'Keep the unit powered on. Download the original ROM and select Check interrupted installation. That read-only check compares the current ROM with the saved plan; it does not resume or retry a write.' if diagnose else
                    'The read-only backup could not complete; firmware has not been written. Turn the unit off, unplug USB for five seconds, then power it on and reconnect directly to the same computer port. Identify V16 again before starting a new backup. No automatic reset or retry was attempted.' if read_only else
                    'No automatic retry was attempted. Download available backups and export the operation record. Follow the saved recovery diagnosis before another write; do not use a different unit or a different ROM backup.')
    return {}
