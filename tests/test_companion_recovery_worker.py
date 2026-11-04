# SPDX-License-Identifier: GPL-3.0-only
"""Fixed-worker request, lineage, progress and failure behavior without hardware."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import companion_recovery_worker as worker
import fm1_rom_backup as backup
import fm1_rom_source as source
import fm1_v16_source_profile as profile

class WorkerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.operations=self.root/'operations';self.operations.mkdir()
        self.target={'location':'PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(10)','interface_sha256':'a'*64}
        self.number=0
        p=patch.dict(os.environ,{'FMER_DATA_DIR':str(self.root)});p.start();self.addCleanup(p.stop)
    def job(self,operation='backup',**fields):
        self.number+=1;folder=self.operations/f'{self.number:032x}';folder.mkdir()
        request={'schema':1,'operation':operation,'target':dict(self.target),**fields}
        path=folder/'recovery-request.json';worker.atomic_json(path,request)
        return folder,path,request
    def source_job(self):
        folder,path,request=self.job()
        journal=backup.Journal(folder/'recovery-events')
        raw=b'\xff'*source.FLASH_BYTES
        candidate={'location_paths':[self.target['location']],'location_sha256':'b'*64}
        journal.record('source_backup_intent',candidate=candidate)
        journal.record('source_helper_admitted',raw_sha256=source.RAW_SHA256)
        for name in ('flash-pass-1.bin','flash-pass-2.bin'):(journal.directory/name).write_bytes(raw)
        result={'status':'verified_source_double_dump','rom_sha256':worker.sha(raw),
                'helper':{'raw_sha256':source.RAW_SHA256},'candidate':candidate,'source_job':folder.name,'allowed_actions':['review']}
        receipt=backup.write_report(journal,result);journal.close()
        result=dict(result,**receipt,target=self.target,operation='backup',
                    raw_report_sha256=worker.sha((folder/'recovery-events/report.json').read_bytes()))
        result['source_report_sha256']=result['raw_report_sha256']
        worker.atomic_json(folder/'recovery-result.json',result)
        return folder,result
    def next_job(self,prior,result,operation='review',**fields):
        return self.job(operation,prior_job=prior.name,
                        prior_report_sha256=worker.sha((prior/'recovery-result.json').read_bytes()),**fields)
    def test_request_is_fixed_schema_and_belongs_to_operation_root(self):
        job,path,request=self.job();self.assertEqual(worker.validate_request(path)[1],request)
        for field,value in (('schema',True),('operation','erase'),('target',{'location':self.target['location']}),('confirmation','yes'),('program','anything')):
            altered=dict(request);altered[field]=value;worker.atomic_json(path,altered)
            with self.subTest(field=field),self.assertRaises(ValueError):worker.validate_request(path)
        worker.atomic_json(path,request)
        with self.assertRaises(ValueError):worker.validate_request(path,allowed_data_roots=[self.root/'elsewhere'])
    def test_review_uses_exact_original_receipt_dump_and_unit(self):
        prior,result=self.source_job();job,path,request=self.next_job(prior,result)
        actual=worker.source_evidence(job,request)
        self.assertEqual(actual[3],actual[4]);self.assertEqual(len(actual[3]),source.FLASH_BYTES)
        (prior/'recovery-events/flash-pass-2.bin').write_bytes(b'\x00'*source.FLASH_BYTES)
        with self.assertRaisesRegex(ValueError,'changed or differ'):worker.source_evidence(job,request)
    def test_original_source_lineage_cannot_be_rebound_to_another_unit(self):
        prior,result=self.source_job();job,path,request=self.next_job(prior,result)
        changed=dict(result,target={**self.target,'interface_sha256':'f'*64})
        worker.atomic_json(prior/'recovery-result.json',changed)
        request['prior_report_sha256']=worker.sha((prior/'recovery-result.json').read_bytes())
        with self.assertRaisesRegex(ValueError,'different physical unit'):worker.source_evidence(job,request)
    def test_changed_receipt_or_journal_is_not_reused(self):
        prior,result=self.source_job();job,path,request=self.next_job(prior,result)
        (prior/'recovery-events/events.jsonl').write_text('{}\n',encoding='utf8')
        with self.assertRaisesRegex(ValueError,'journal changed'):worker.source_evidence(job,request)
        worker.atomic_json(prior/'recovery-result.json',{**result,'extra':'changed'})
        with self.assertRaisesRegex(ValueError,'result changed'):worker.previous(job,request)
    def test_worker_keeps_full_success_result_and_reports_human_progress(self):
        # Review is nonadmin and has no hardware path. Its complete source
        # metadata must survive write_report(), which returns only a receipt.
        prior,result=self.source_job();job,path,request=self.next_job(prior,result)
        output={'status':'migration_review_required','source_job':prior.name,
                'source_report_sha256':result['source_report_sha256'],'plan_sha256':'c'*64,
                'plan':{'sector_count':189},'allowed_actions':[],'install_qualified':False}
        with patch.object(worker,'process',return_value=output):actual=worker.run_request(path)
        for key,value in output.items():self.assertEqual(actual[key],value)
        self.assertEqual(worker.load_json(job/'recovery-result.json'),actual)
        self.assertEqual(worker.load_json(job/'recovery-progress.json')['stage'],'complete')
        marker=worker.load_json(job/'recovery-worker.json')
        self.assertEqual(marker['state'],'finished');self.assertTrue(marker['result_written'])
        self.assertEqual(marker['pid'],os.getpid())
        with patch.object(worker,'process') as action,self.assertRaisesRegex(ValueError,'already finished'):worker.run_request(path)
        action.assert_not_called()
    def test_durable_running_marker_precedes_operation_and_cannot_be_reused(self):
        prior,result=self.source_job();job,path,request=self.next_job(prior,result)
        def inspect_marker(*args):
            marker=worker.load_json(job/'recovery-worker.json')
            self.assertEqual(marker['state'],'running');self.assertFalse(marker['result_written'])
            raise RuntimeError('Injected review failure')
        with patch.object(worker,'process',side_effect=inspect_marker):actual=worker.run_request(path)
        self.assertEqual(actual['status'],'recovery_transfer_failed')
        (job/'recovery-result.json').unlink()
        with patch.object(worker,'process') as action,self.assertRaises(FileExistsError):worker.run_request(path)
        action.assert_not_called()
    def test_cancelled_late_uac_child_never_opens_hardware(self):
        prior,result=self.source_job();job,path,request=self.next_job(prior,result)
        worker.atomic_json(job/'recovery-launch.json',{'state':'cancelled'})
        with patch.object(worker,'process') as action,self.assertRaisesRegex(ValueError,'cancelled'):
            worker.run_request(path)
        action.assert_not_called();self.assertFalse((job/'recovery-worker.json').exists())
    def test_cross_worker_lease_blocks_second_operation_without_waiting(self):
        prior,result=self.source_job();job,path,request=self.next_job(prior,result)
        with worker.worker_lease(prior),patch.object(worker,'process') as action,self.assertRaisesRegex(ValueError,'Another recovery'):
            worker.run_request(path)
        action.assert_not_called();self.assertFalse((job/'recovery-worker.json').exists())
    def test_atomic_json_never_follows_or_truncates_preexisting_temp(self):
        path=self.root/'result.json';temporary=self.root/'.result.json.fixed.tmp';temporary.write_bytes(b'preserve')
        with patch.object(worker.uuid,'uuid4',return_value=SimpleNamespace(hex='fixed')),self.assertRaises(FileExistsError):
            worker.atomic_json(path,{'new':'data'})
        self.assertEqual(temporary.read_bytes(),b'preserve');self.assertFalse(path.exists())
    def test_failed_review_retains_only_validated_backup_lineage(self):
        prior,result=self.source_job();job,path,request=self.next_job(prior,result)
        # Missing package occurs after source_evidence validated the receipt.
        actual=worker.run_request(path)
        self.assertEqual(actual['status'],'recovery_transfer_failed')
        self.assertEqual(actual['source_job'],prior.name)
        self.assertEqual(actual['source_report_sha256'],result['source_report_sha256'])
        self.assertEqual(actual['allowed_actions'],[])
        self.assertEqual(worker.load_json(job/'recovery-progress.json')['stage'],'stopped')
    def test_failed_unvalidated_source_does_not_claim_downloadable_backup(self):
        prior,result=self.source_job();job,path,request=self.next_job(prior,result)
        (prior/'recovery-events/flash-pass-1.bin').write_bytes(b'bad')
        actual=worker.run_request(path)
        self.assertNotIn('source_job',actual)
        self.assertEqual(actual['allowed_actions'],[])
    def test_install_requires_exact_review_and_qualification_gate(self):
        prior,result=self.source_job();job,path,request=self.next_job(prior,result,operation='install',confirmation=worker.CONFIRMATION)
        (job/'package.fwsc').write_bytes(b'target')
        manifest={'plan':'test'};journal=worker.ProgressJournal(job/'recovery-events',job)
        self.addCleanup(journal.close)
        with patch.object(profile,'plan_migration',return_value=object()),patch.object(profile,'verify_plan',return_value=manifest),patch.object(worker,'INSTALL_QUALIFIED',False),patch.object(worker.writer,'perform') as write:
            with self.assertRaisesRegex(ValueError,'qualification gate'):worker.process(job,request,journal)
            write.assert_not_called()
        bad=dict(request,confirmation='yes');worker.atomic_json(path,bad)
        with self.assertRaisesRegex(ValueError,'Explicit storage'):worker.validate_request(path)
    def test_enabled_gate_still_needs_matching_review_and_only_offers_restart_after_write(self):
        # Exercise the enabled path through the real lineage/plan-hash checks,
        # replacing only device transport and the independently tested planner.
        source_job,original=self.source_job()
        reviewed,_,review_request=self.next_job(source_job,original)
        package=b'reviewed target';(reviewed/'package.fwsc').write_bytes(package)
        manifest={'plan':'exact reviewed test transaction'};plan=object()
        journal=worker.ProgressJournal(reviewed/'recovery-events',reviewed);self.addCleanup(journal.close)
        helper=self.root/'helper.bin';helper.write_bytes(b'reviewed helper')
        api=object()
        with patch.object(profile,'plan_migration',return_value=plan),patch.object(profile,'verify_plan',return_value=manifest),patch.object(worker,'INSTALL_QUALIFIED',True),patch.object(worker,'HELPER',helper),patch.object(backup,'WindowsDiskAPI',return_value=api) as opened,patch.object(worker.writer,'perform',return_value={'status':'verified_rom_migration_restart_required','cold_restart_required':True,'fmer_startup_verified':False}) as write:
            review=worker.process(reviewed,review_request,journal)
            self.assertEqual(review['allowed_actions'],['install']);opened.assert_not_called();write.assert_not_called()
            review.update(target=self.target,operation='review')
            worker.atomic_json(reviewed/'recovery-result.json',review)
            job,path,request=self.next_job(reviewed,review,operation='install',confirmation=worker.CONFIRMATION)
            (job/'package.fwsc').write_bytes(package)
            install_journal=worker.ProgressJournal(job/'recovery-events',job);self.addCleanup(install_journal.close)
            with self.assertRaisesRegex(ValueError,'exact reviewed'):
                worker.process(job,dict(request,confirmation='different choice'),install_journal)
            with patch.object(profile,'verify_plan',return_value={'plan':'changed'}),self.assertRaisesRegex(ValueError,'exact reviewed'):
                worker.process(job,request,install_journal)
            opened.assert_not_called();write.assert_not_called()
            result=worker.process(job,request,install_journal)
            write.assert_called_once_with(api,b'reviewed helper',install_journal,plan,expected_candidate=original['candidate'])
            self.assertEqual(result['allowed_actions'],['verify'])
            self.assertTrue(result['cold_restart_required']);self.assertFalse(result['fmer_startup_verified'])
            self.assertEqual(result['source_job'],source_job.name)
            self.assertEqual(result['source_report_sha256'],original['source_report_sha256'])
    def test_reattach_requires_admitted_exact_reader_and_same_location(self):
        prior,result=self.source_job()
        candidate=worker._known_running_helper(prior,result,self.target)
        self.assertIn(self.target['location'],candidate['location_paths'])
        with self.assertRaisesRegex(ValueError,'different physical USB'):
            worker._known_running_helper(prior,result,{**self.target,'location':'PCIROOT(0)#USB(99)'})
    def test_progress_tracks_both_backup_passes_and_sector_completion(self):
        job,path,request=self.job();journal=worker.ProgressJournal(job/'recovery-events',job)
        self.addCleanup(journal.close)
        journal.record('source_backup_progress',pass_number=2,completed=65536,total=source.FLASH_BYTES)
        progress=worker.load_json(job/'recovery-progress.json')
        self.assertEqual(progress['done'],source.FLASH_BYTES+65536)
        self.assertEqual(progress['total'],2*source.FLASH_BYTES)
        journal.record('migration_sector_verified',step=12,total=189)
        progress=worker.load_json(job/'recovery-progress.json')
        self.assertEqual((progress['done'],progress['total']),(12,189))
    def test_complete_unknown_layout_backup_is_retained_without_install_action(self):
        job,path,request=self.job();journal=worker.ProgressJournal(job/'recovery-events',job);self.addCleanup(journal.close)
        helper=self.root/'helper.bin';helper.write_bytes(b'helper')
        candidate=SimpleNamespace(public=lambda:{'location_sha256':'b'*64})
        def read(*args,**kwargs):
            for name in ('flash-pass-1.bin','flash-pass-2.bin'):(journal.directory/name).write_bytes(b'\xff'*source.FLASH_BYTES)
            return {'status':'verified_source_double_dump','rom_sha256':'c'*64,'helper':{'raw_sha256':source.RAW_SHA256}}
        with patch.object(worker,'HELPER',helper),patch.object(source,'wire_image'),patch.object(worker,'enter_rom',return_value=(object(),candidate)),patch.object(worker.source_backup,'perform',side_effect=read),patch.object(profile,'attest',side_effect=profile.shape.MigrationPlanError('Unknown source layout')):
            actual=worker.process(job,request,journal)
        self.assertEqual(actual['status'],'source_backup_layout_unsupported')
        self.assertTrue(actual['backup_complete']);self.assertFalse(actual['flash_write_commands_sent'])
        self.assertEqual(actual['allowed_actions'],[]);self.assertEqual(actual['source_job'],job.name)
    def test_registry_roots_are_explicit_registered_profiles_not_arbitrary_paths(self):
        class Key:
            def __init__(self,name):self.name=name
            def __enter__(self):return self
            def __exit__(self,*args):pass
        class Registry:
            HKEY_LOCAL_MACHINE=object();REG_SZ=1;REG_EXPAND_SZ=2
            def OpenKey(self,parent,name):return Key(name)
            def EnumKey(self,key,index):
                if index==0:return 'not-a-profile'
                if index==1:return 'S-1-5-21-1000'
                error=OSError('No more');error.winerror=259;raise error
            def QueryValueEx(self,key,name):return str(self_root/'other-user'),1
            def ExpandEnvironmentStrings(self,value):return value
        self_root=self.root
        self.assertEqual(worker.windows_profile_roots(Registry()),[self.root/'other-user/AppData/Local/FMER/Companion'])
    def test_diagnosis_is_readonly_and_binds_the_failed_plan_and_original_backup(self):
        source_job,original=self.source_job()
        failed,failedpath,failedreq=self.next_job(source_job,original,operation='install',confirmation=worker.CONFIRMATION)
        manifest={'reviewed':'test-plan'}
        journal=backup.Journal(failed/'recovery-events');journal.record('migration_plan_reviewed',manifest=manifest)
        failure={'status':'recovery_transfer_failed','source_job':source_job.name,'source_report_sha256':original['source_report_sha256']}
        receipt=backup.write_report(journal,failure);journal.close()
        failure.update(receipt,target=self.target,operation='install',raw_report_sha256=worker.sha((failed/'recovery-events/report.json').read_bytes()))
        worker.atomic_json(failed/'recovery-result.json',failure)
        job,path,request=self.next_job(failed,failure,operation='diagnose');(job/'package.fwsc').write_bytes(b'reviewed-package')
        helper=self.root/'helper.bin';helper.write_bytes(b'helper')
        candidate=SimpleNamespace(public=lambda:original['candidate'])
        api=SimpleNamespace(enumerate=lambda:[candidate]);journal=worker.ProgressJournal(job/'recovery-events',job);self.addCleanup(journal.close)
        def read(*args,**kwargs):
            self.assertTrue(kwargs['attach_only'])
            (journal.directory/'flash-pass-1.bin').write_bytes(b'\xff'*source.FLASH_BYTES)
            return {'status':'verified_source_double_dump'}
        import fm1_rom_migration_recovery as recovery
        with patch.object(worker,'HELPER',helper),patch.object(profile,'plan_migration',return_value=object()),patch.object(profile,'verify_plan',return_value=manifest),patch.object(backup,'WindowsDiskAPI',return_value=api),patch.object(backup,'select_candidate',return_value=candidate),patch.object(worker.source_backup,'perform',side_effect=read),patch.object(recovery,'assess',return_value={'status':'interrupted_plan_recognized'}) as assess,patch.object(worker.writer,'perform') as write,patch.object(worker,'enter_rom') as enter:
            actual=worker.process(job,request,journal)
            assess.assert_called_once();write.assert_not_called();enter.assert_not_called()
        self.assertEqual(actual['status'],'migration_diagnosis_complete')
        self.assertEqual(actual['source_job'],source_job.name)
        self.assertFalse(actual['automatic_resume']);self.assertFalse(actual['flash_write_commands_sent'])

if __name__=='__main__':unittest.main()
