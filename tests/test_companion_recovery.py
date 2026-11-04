# SPDX-License-Identifier: GPL-3.0-only
"""Offline workflow boundaries; no MIDI, UAC or physical ROM access."""
from contextlib import nullcontext, contextmanager
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import companion_recovery as recovery
import library

TARGET={'location':'PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(2)','interface_sha256':'a'*64}


class Jobs:
    def __init__(self,root):self.root=root;self.jobs={};self.packages={}
    def status(self,key):
        if key not in self.jobs:raise ValueError('Unknown operation')
        return self.jobs[key]


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/'operations';self.root.mkdir()
        self.jobs=Jobs(self.root);self.service=recovery.Recovery(self.jobs)
        self.package=b'qualified fixture only';self.package_hash=hashlib.sha256(self.package).hexdigest()
        p=Path(self.tmp.name)/'package.fwsc';p.write_bytes(self.package)
        self.jobs.packages['inspection']=(p,dict(installable=True,release_profile='fm1-compatible-to-736-r2',package_sha256=self.package_hash))

    def job(self,key,result):
        directory=self.root/key;directory.mkdir(exist_ok=True)
        result=dict(result,target=TARGET)
        recovery._atomic(directory/'recovery-result.json',result)
        self.jobs.jobs[key]=dict(id=key,action='recovery',state='complete',created='2026-11-03T00:00:00+00:00',result=result)
        return key

    def run_worker(self,request,worker_result):
        identifier='9'*32;(self.root/identifier).mkdir(exist_ok=True)
        with patch.object(recovery,'launch_worker',return_value=worker_result) as launch:
            result=self.service.run(identifier,request,lambda *a,**k:None)
        payload=json.loads((self.root/identifier/'recovery-request.json').read_bytes())
        return result,payload,launch

    def verified_write(self, *, diagnosis=False):
        source_report=library.canonical(dict(status='verified_source_double_dump',candidate=dict(location_paths=[TARGET['location']])))
        source_hash=hashlib.sha256(source_report).hexdigest()
        source=self.job('2'*32,dict(status='verified_source_double_dump',raw_report_sha256=source_hash))
        folder=self.root/source/'recovery-events';folder.mkdir();(folder/'report.json').write_bytes(source_report)
        record=dict(status='verified_rom_migration_restart_required',package_sha256=self.package_hash,after_sha256='c'*64)
        if diagnosis:
            record=dict(status='migration_diagnosis_complete',package_sha256=self.package_hash,
                        diagnosis=dict(status='already_written_verify_startup',current_sha256='c'*64,
                                       target_sha256='c'*64,protected_intervals_unchanged=True))
        raw=library.canonical(record)
        parent=self.job('1'*32,dict(record,source_job=source,source_report_sha256=source_hash,
            raw_report_sha256=hashlib.sha256(raw).hexdigest(),allowed_actions=['verify']))
        folder=self.root/parent/'recovery-events';folder.mkdir();(folder/'report.json').write_bytes(raw)
        return parent

    def verify_fixture(self, parent, *, diag=None, store=None, clock=None, connected=True, identity=None, key=None, close_error=False):
        import fm1_native_bridge_v29 as bridge
        from tests.test_fm1_native_bridge_v29 import FRESH_STATUS
        from tests.test_fm1_clock_boot import encoded,normalized
        key=key or f'{len(list(self.root.iterdir()))+100:032x}'
        output=self.root/key;output.mkdir(exist_ok=False)
        session=Mock();session.identify.return_value=identity or bridge.IDENTITY
        client=Mock();client.snapshot.return_value=(b'validated native fixture',{})
        client.store_status.side_effect=lambda:store if store is not None else bridge.parse_store_status(FRESH_STATUS)
        if isinstance(clock,Exception):client.request.side_effect=clock
        else:client.request.return_value=clock if clock is not None else encoded(normalized())
        rows=dict(inputs=[dict(id=0)],outputs=[dict(id=1)]) if connected else dict(inputs=[],outputs=[])
        @contextmanager
        def connection():
            try:yield session
            finally:
                if close_error:raise RuntimeError('Simulated handle close error')
        with patch.object(recovery.hardware_bridge,'WinMM'), \
             patch.object(recovery.unit_endpoints,'annotate'), \
             patch.object(recovery.unit_endpoints,'filter_location',return_value=rows), \
             patch.object(recovery.flash,'MidiSession',side_effect=lambda *a,**k:connection()) as opened, \
             patch.object(bridge,'NativeBridge',return_value=client), \
             patch.object(recovery.fm1_bench,'query',return_value=diag or dict(audio_paused=0,dsp_init_failed=0)), \
             patch.object(recovery,'launch_worker') as worker:
            result=self.service.verify(output,self.jobs.jobs[parent],lambda *a,**k:None)
            worker.assert_not_called()
        self.assertEqual(result,json.loads((output/'recovery-result.json').read_text()))
        self.assertEqual(bool(opened.call_count),connected)
        return result,client

    def test_backup_requires_explicit_confirmation_and_worker_fresh_lineage(self):
        parent=self.job('1'*32,dict(status='v16_identified',allowed_actions=['backup']))
        request=dict(operation='backup',recovery=parent)
        with self.assertRaisesRegex(ValueError,'Confirm'):self.service.validate(request)
        request['confirmation']=recovery.CONFIRM_BACKUP
        result,payload,launch=self.run_worker(request,dict(status='verified_source_double_dump',source_job='9'*32,allowed_actions=['review']))
        self.assertEqual(payload,dict(schema=1,operation='backup',target=TARGET))
        self.assertEqual(result['target'],TARGET);launch.assert_called_once()

    def test_real_stock_windows_acpi_alias_is_ignored_but_multiple_pci_paths_refuse(self):
        parent='PCIROOT(0)#PCI(1400)#USBROOT(0)'
        leaf=parent+'#USB(A)'
        row=dict(interface_sha256='a'*64,location_paths=[r'ACPI(_SB_)#ACPI(PCI0)#ACPI(XHCI)#ACPI(RHUB)#ACPI(HS10)',leaf])
        self.assertEqual(recovery.physical_target(dict(inputs=[row],outputs=[dict(row)]))['location'],leaf)
        row=dict(interface_sha256='a'*64,location_paths=[parent,leaf])
        with self.assertRaisesRegex(ValueError,'ambiguous'):recovery.physical_target(dict(inputs=[row],outputs=[dict(row)]))
        row=dict(interface_sha256='a'*64,location_paths=[parent+'#USB(1)',parent+'#USB(2)'])
        with self.assertRaisesRegex(ValueError,'ambiguous'):recovery.physical_target(dict(inputs=[row],outputs=[dict(row)]))
        with self.assertRaisesRegex(ValueError,'interfaces differ'):recovery.physical_target(dict(inputs=[row],outputs=[dict(row,interface_sha256='b'*64)]))

    def test_review_copies_checked_package_and_binds_parent_report(self):
        parent=self.job('1'*32,dict(status='verified_source_double_dump',allowed_actions=['review']))
        result,payload,_=self.run_worker(dict(operation='review',recovery=parent,inspection='inspection'),dict(status='migration_review_required',allowed_actions=[],install_qualified=False))
        self.assertEqual(payload['prior_job'],parent)
        self.assertEqual(payload['prior_report_sha256'],hashlib.sha256((self.root/parent/'recovery-result.json').read_bytes()).hexdigest())
        self.assertEqual((self.root/('9'*32)/'package.fwsc').read_bytes(),self.package)
        self.assertNotIn('install',result['allowed_actions'])
        self.assertIn('has not qualified',result['next_step'])
        self.assertEqual(result['package_sha256'],self.package_hash)

    def test_install_needs_reviewed_gate_confirmation_and_identical_package(self):
        parent=self.job('2'*32,dict(status='migration_review_required',allowed_actions=[],required_confirmation=recovery.CONFIRM_INSTALL,package_sha256=self.package_hash))
        request=dict(operation='install',recovery=parent,inspection='inspection',confirmation=recovery.CONFIRM_INSTALL)
        with self.assertRaisesRegex(ValueError,'not available'):self.service.validate(request)
        self.jobs.jobs[parent]['result']['allowed_actions']=['install']
        self.service.validate(request)
        with self.assertRaisesRegex(ValueError,'Confirm'):self.service.validate(dict(request,confirmation='Install'))
        self.jobs.jobs[parent]['result']['package_sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'differs'):self.service.validate(request)

    def test_target_substitution_is_rejected(self):
        parent=self.job('1'*32,dict(status='v16_identified',allowed_actions=['backup']))
        with self.assertRaisesRegex(ValueError,'different physical target'):
            self.run_worker(dict(operation='backup',recovery=parent,confirmation=recovery.CONFIRM_BACKUP),dict(status='verified_source_double_dump',target=dict(TARGET,location='PCIROOT(0)#USBROOT(0)#USB(4)')))

    def test_backup_download_requires_verified_original_hash_and_fixed_filename(self):
        rom=b'R'*(1024*1024);receipt=b'{"status":"verified"}'
        parent=self.job('1'*32,dict(status='verified_source_double_dump',rom_sha256=hashlib.sha256(rom).hexdigest(),raw_report_sha256=hashlib.sha256(receipt).hexdigest()))
        folder=self.root/parent/'recovery-events';folder.mkdir();(folder/'flash-pass-1.bin').write_bytes(rom);(folder/'report.json').write_bytes(receipt)
        failed=self.job('2'*32,dict(status='recovery_transfer_failed',source_job=parent,allowed_actions=['diagnose']))
        self.assertEqual(self.service.backup_file(failed,'original-rom.bin'),rom)
        for path in ('../job.json','../../private.bin','events.jsonl'):
            with self.assertRaises(ValueError):self.service.backup_file(failed,path)
        (folder/'flash-pass-1.bin').write_bytes(b'X'+rom[1:])
        with self.assertRaisesRegex(ValueError,'checksum'):self.service.backup_file(failed,'original-rom.bin')
        (folder/'report.json').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'report'):self.service.backup_file(failed,'readback-report.json')

    def test_tokens_and_operations_cannot_supply_paths_or_jump_to_writer(self):
        for token in ('../operations','A'*32,'1'*31,None):
            with self.assertRaises(ValueError):self.service.prior(token)
        with self.assertRaises(ValueError):self.service.validate(dict(operation='force_flash'))
        parent=self.job('1'*32,dict(status='v16_identified',allowed_actions=['backup']))
        for action in ('install','review','diagnose','verify'):
            with self.assertRaises(ValueError):self.service.validate(dict(operation=action,recovery=parent))

    def test_read_only_failure_guidance_distinguishes_reattach_from_interrupted_write(self):
        text=recovery.presentation(dict(status='recovery_transfer_failed',allowed_actions=['recheck']))['next_step']
        self.assertIn('does not retry firmware writing',text)
        text=recovery.presentation(dict(status='recovery_transfer_failed',allowed_actions=['diagnose']))['next_step']
        self.assertIn('does not resume or retry a write',text)
        text=recovery.presentation(dict(status='verified_rom_migration_restart_required'))['next_step']
        self.assertIn('not finished until that check passes',text)

    def test_read_only_review_does_not_launch_uac(self):
        path=self.root/('1'*32);path.mkdir();request=path/'recovery-request.json'
        recovery._atomic(request,dict(operation='review'))
        with patch('companion_recovery_worker.run_request',return_value={'status':'migration_review_required'}) as run:
            self.assertEqual(recovery.launch_worker(request,lambda *a,**k:None)['status'],'migration_review_required')
        run.assert_called_once_with(request)

    def test_verify_accepts_observed_fresh_storage_and_preserves_original_lineage(self):
        parent=self.verified_write()
        result,client=self.verify_fixture(parent)
        self.assertEqual(result['status'],'fmer_verified')
        self.assertEqual((result['store']['valid_slots'],result['store']['slot']),(128,65535))
        self.assertEqual((result['source_job'],result['source_report_sha256']),('2'*32,self.jobs.jobs[parent]['result']['source_report_sha256']))
        self.assertTrue(result['fmer_startup_verified'])
        self.assertTrue(result['installed_image_verified'])
        self.assertTrue(all(result['startup_checks'].values()))
        client.request.assert_called_once_with(recovery.fm1_clock_boot.request(),'recovery_startup_clock')
        self.assertEqual(result['image_verification']['method'],'verified_write_readback')

    def test_unqualified_startup_retains_write_proof_and_only_allows_read_only_recheck(self):
        from tests.test_fm1_clock_boot import encoded,normalized
        parent=self.verified_write()
        bad=normalized();bad[2:6]=[3,1,0,0];bad[7:]=[0]*26
        cases=[dict(clock=encoded(bad)),dict(clock=TimeoutError('clock opcode unavailable')),
               dict(clock=b'bad frame'),dict(store=dict(ready=0)),
               dict(diag=dict(audio_paused=1,dsp_init_failed=0)),dict(diag=dict(audio_paused=0,dsp_init_failed=1))]
        for case in cases:
            with self.subTest(case=case):
                result,_=self.verify_fixture(parent,**case)
                self.assertEqual(result['status'],'fmer_installed_startup_unqualified')
                self.assertTrue(result['installed_image_verified'])
                self.assertFalse(result['fmer_startup_verified'])
                self.assertEqual(result['allowed_actions'],['verify'])
                self.assertEqual(result['source_job'],'2'*32)
                self.assertIn('No firmware will be rewritten',result['next_step'])
        # A later explicit read-only retry keeps the original proof, not the
        # incomplete startup checkpoint as a substitute for the write receipt.
        retry=self.job('3'*32,result)
        complete,_=self.verify_fixture(retry,key='8'*32)
        self.assertEqual(complete['status'],'fmer_verified')
        self.assertEqual(complete['image_verification'],result['image_verification'])

    def test_disconnected_or_stock_runtime_remains_restart_required_not_write_failure(self):
        parent=self.verified_write()
        for options in (dict(connected=False),dict(identity='FM-1_016')):
            result,client=self.verify_fixture(parent,**options)
            self.assertEqual(result['status'],'verified_rom_migration_restart_required')
            self.assertEqual(result['allowed_actions'],['verify'])
            self.assertTrue(result['installed_image_verified'])
            self.assertFalse(result['fmer_startup_verified'])
            client.snapshot.assert_not_called();client.request.assert_not_called()

    def test_close_error_cannot_leave_successful_startup_or_loadout_permission(self):
        parent=self.verified_write()
        result,_=self.verify_fixture(parent,close_error=True)
        self.assertEqual(result['status'],'fmer_installed_startup_unqualified')
        self.assertFalse(result['fmer_startup_verified'])
        self.assertTrue(result['installed_image_verified'])
        self.assertEqual(result['allowed_actions'],['verify'])
        self.assertIn('close error',result['verification_error'])

    def test_completed_diagnosis_is_readback_proof_not_a_successful_write_claim(self):
        parent=self.verified_write(diagnosis=True)
        result,_=self.verify_fixture(parent)
        self.assertEqual(result['status'],'fmer_verified')
        self.assertEqual(result['image_verification']['method'],'completed_image_readback_diagnosis')

    def test_changed_image_or_missing_proof_is_refused_before_midi(self):
        parent=self.verified_write()
        report=self.root/parent/'recovery-events/report.json'
        report.write_bytes(b'changed')
        with patch.object(recovery.hardware_bridge,'WinMM') as api:
            with self.assertRaisesRegex(ValueError,'readback report changed'):
                self.service.verify(self.root,self.jobs.jobs[parent],lambda *a,**k:None)
            api.assert_not_called()
        missing=self.job('3'*32,dict(status='verified_rom_migration_restart_required',allowed_actions=['verify']))
        with patch.object(recovery.hardware_bridge,'WinMM') as api:
            with self.assertRaisesRegex(ValueError,'missing'):
                self.service.verify(self.root,self.jobs.jobs[missing],lambda *a,**k:None)
            api.assert_not_called()

    def test_source_unit_substitution_is_refused_before_startup_query(self):
        parent=self.verified_write()
        self.jobs.jobs['2'*32]['result']['target']=dict(TARGET,interface_sha256='f'*64)
        with patch.object(recovery.hardware_bridge,'WinMM') as api:
            with self.assertRaisesRegex(ValueError,'backup lineage differs'):
                self.service.verify(self.root,self.jobs.jobs[parent],lambda *a,**k:None)
            api.assert_not_called()

    def test_live_worker_blocks_new_devices_after_parent_crash_and_pid_reuse_is_safe(self):
        directory=self.root/('1'*32);directory.mkdir()
        recovery._atomic(directory/'recovery-worker.json',dict(pid=123,process_creation_filetime=456,state='running'))
        for alive in (True,None):
            with patch.object(recovery,'process_matches',return_value=alive):
                with self.assertRaisesRegex(library.LibraryConflict,'still running'):recovery.assert_device_available(self.root.parent)
        with patch.object(recovery,'process_matches',return_value=False):recovery.assert_device_available(self.root.parent)
        recovery._atomic(directory/'recovery-worker.json',dict(pid=123,process_creation_filetime=456,state='finished',result_written=True))
        with patch.object(recovery,'process_matches',return_value=True):recovery.assert_device_available(self.root.parent)

    def test_pending_approval_needs_explicit_cancellation_and_does_not_start_a_worker(self):
        directory=self.root/('1'*32);directory.mkdir()
        recovery._atomic(directory/'recovery-launch.json',dict(state='awaiting_approval'))
        with self.assertRaisesRegex(library.LibraryConflict,'approval'):recovery.assert_device_available(self.root.parent)
        recovery.assert_device_available(self.root.parent,allow_pending='1'*32)
        request=dict(operation='cancel_approval',recovery='1'*32,confirmation='Cancel pending recovery approval')
        self.service.validate(request)
        with patch('companion_recovery_worker.worker_lease',return_value=nullcontext()),patch.object(recovery,'launch_worker') as launch:
            result=self.service.run('2'*32,request,lambda *a,**k:None)
        launch.assert_not_called();self.assertEqual(result['status'],'approval_cancelled')
        recovery.assert_device_available(self.root.parent)

    def test_reopened_job_tracks_live_worker_then_consumes_its_durable_result(self):
        import companion_jobs
        identifier='3'*32;directory=self.root/identifier;directory.mkdir()
        recovery._atomic(directory/'job.json',dict(id=identifier,action='recovery',operation='backup',state='running',created='2026-11-03T00:00:00+00:00',progress={},result=None))
        recovery._atomic(directory/'recovery-progress.json',dict(message='Reading original ROM',done=100,total=200))
        service=companion_jobs.Jobs(None,self.root)
        with patch.object(recovery,'live_worker',return_value=True):
            self.assertEqual(service.status(identifier)['state'],'running')
            self.assertEqual(service.status(identifier)['progress']['done'],100)
        recovery._atomic(directory/'recovery-result.json',dict(status='verified_source_double_dump',allowed_actions=['review']))
        with patch.object(recovery,'live_worker',return_value=False):
            result=service.status(identifier)
        self.assertEqual(result['state'],'complete');self.assertEqual(result['result']['allowed_actions'],['review'])


if __name__=='__main__':unittest.main()
