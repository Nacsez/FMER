# SPDX-License-Identifier: GPL-3.0-only
"""Fault-injected source-helper migration tests through the real SCSI adapter."""
import ctypes as ct
import hashlib
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zlib
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import fm1_rom_backup as backup
import fm1_rom_source as source
import fm1_rom_source_backup as reader_backup
import fm1_rom_source_write as writer
import fm1_v16_migration_plan as planner
import fm1_rom_migration_recovery as recovery
from test_fm1_rom_backup import FakeStorage,MemoryJournal

class SourceStorage(FakeStorage):
    def __init__(self,raw,flash,*,fail_mutation=None,corrupt_read_at=None,
                 corrupt_final_body=False,nor_error_after=None,partial_mutation=None):
        super().__init__()
        self.flash=bytearray(flash)
        wire=source.wire_image(raw)
        self.blocks={source.RAM_BASE+p:wire[p:p+512] for p in range(0,len(wire),512)}
        self.writes=[]
        self.fail_mutation=fail_mutation
        self.corrupt_read_at=corrupt_read_at
        self.corrupt_final_body=corrupt_final_body
        self.nor_error_after=nor_error_after
        self.partial_mutation=partial_mutation
    def ioctl(self,handle,code,src,src_bytes,target,target_bytes):
        packet=ct.cast(target,ct.POINTER(backup.ScsiPacket)).contents
        spt=packet.spt;cdb=bytes(spt.Cdb[:spt.CdbLength]);op=int.from_bytes(cdb[:2],'big')
        at=int.from_bytes(cdb[2:6],'big')
        answer=bytearray(cdb[:2]+bytes(14))
        if op==0xFC40:
            answer[2:9]=b'MFLR1.2';answer[10:14]=source.RAM_BASE.to_bytes(4,'big');answer[14:]=bytes((15,96))
        elif op==0xFC41:answer[2:6]=(zlib.crc32(self.flash)&0xffffffff).to_bytes(4,'big')
        elif op==0xFC46:
            if self.nor_error_after is not None and len(self.writes)>=self.nor_error_after:answer[2]=1
        elif op==0xFD05:
            answer=self.flash[at:at+512]
            if self.corrupt_read_at==at:answer[0]^=1
            if self.corrupt_final_body and at==0x4000 and self.flash[0x4000:0x4002]==b'\xff\xff' and any(x[0]==0xFB04 and x[1]==0x4f00 for x in self.writes):answer[2]^=1
        elif op==0xFB01:
            self.writes.append((op,at,4096))
            n=128 if len(self.writes)==self.partial_mutation else 4096
            self.flash[at:at+n]=b'\xff'*n
        elif op==0xFB04:
            data=ct.string_at(spt.DataBuffer,spt.DataTransferLength)
            self.writes.append((op,at,len(data)))
            if len(self.writes)==self.partial_mutation:data=data[:max(1,len(data)//2)]
            self.flash[at:at+len(data)]=bytes(a&b for a,b in zip(self.flash[at:at+len(data)],data))
            answer=None
        else:return super().ioctl(handle,code,src,src_bytes,target,target_bytes)
        self.calls.append(('cdb',cdb))
        if op in (0xFB01,0xFB04) and len(self.writes) in (self.fail_mutation,self.partial_mutation):
            raise backup.BackupError('Injected lost completion after NOR mutation')
        if answer is not None:ct.memmove(spt.DataBuffer,bytes(answer),len(answer))
        spt.SenseInfoLength=0
        return ct.sizeof(backup.ScsiPacket)

class WriterTests(unittest.TestCase):
    def fixture(self,**kwargs):
        raw=bytes((i*37)%256 for i in range(source.RAW_BYTES))
        pin=patch.object(source,'RAW_SHA256',hashlib.sha256(raw).hexdigest());pin.start();self.addCleanup(pin.stop)
        verify=patch.object(planner,'verify_plan',return_value={'test_fixture':True});verify.start();self.addCleanup(verify.stop)
        before=bytes((i//4096)%256 for i in range(source.FLASH_BYTES));after=bytearray(before)
        head=bytes((i*13)%251 for i in range(4096))
        after[0x4000:0x5000]=head;after[0x5000:0x6000]=b'\x31'*4096
        after[0x97000:0x98000]=b'\xff'*4096
        sectors=(planner.Sector(0x4000,before[0x4000:0x5000],b'\xff'*4096,'invalidate_application_header'),
                 planner.Sector(0x5000,before[0x5000:0x6000],bytes(after[0x5000:0x6000]),'application'),
                 planner.Sector(0x97000,before[0x97000:0x98000],b'\xff'*4096,'initialize_native_journal'),
                 planner.Sector(0x4000,b'\xff'*4096,head,'commit_application_header'))
        plan=SimpleNamespace(before=before,after=bytes(after),sectors=sectors,package_bytes=b'qualified-test-package')
        return raw,plan,SourceStorage(raw,before,**kwargs)

    def test_complete_real_transport_order_and_final_crc(self):
        raw,plan,api=self.fixture();journal=MemoryJournal()
        result=writer.perform(api,raw,journal,plan,expected_candidate=api.candidate.public())
        self.assertEqual(bytes(api.flash),plan.after)
        self.assertEqual(api.writes[0],(0xFB01,0x4000,4096))
        self.assertEqual(api.writes[-1],(0xFB04,0x4000,2))
        self.assertEqual(len([x for x in api.writes if x[0]==0xFB01 and x[1]==0x4000]),1)
        self.assertTrue(result['cold_restart_required'])
        self.assertFalse(result['fmer_startup_verified'])
        events=[e['event'] for e in journal.events]
        publish=next(i for i,e in enumerate(journal.events) if e['event']=='migration_mutation_intent' and e['address']==0x4000 and e['operation']=='program_page')
        self.assertLess(events.index('migration_header_body_verified'),publish)
        self.assertFalse(any(c[1][:2] in (b'\xfb\x06',b'\xfb\x08') for c in api.calls if c[0]=='cdb'))

    def test_changed_preimage_never_erases(self):
        raw,plan,api=self.fixture();api.flash[0x5000]^=1
        with self.assertRaisesRegex(source.Error,'changed since backup'):
            writer.perform(api,raw,MemoryJournal(),plan,expected_candidate=api.candidate.public())
        self.assertEqual(api.writes,[])

    def test_journal_failure_prevents_first_erase(self):
        raw,plan,api=self.fixture()
        with self.assertRaises(OSError):
            writer.perform(api,raw,MemoryJournal(fail='migration_mutation_intent'),plan,expected_candidate=api.candidate.public())
        self.assertEqual(api.writes,[])

    def test_lost_completion_stops_no_retry_and_keeps_header_invalid(self):
        raw,plan,api=self.fixture(fail_mutation=3)
        with self.assertRaisesRegex(backup.BackupError,'lost completion'):
            writer.perform(api,raw,MemoryJournal(),plan,expected_candidate=api.candidate.public())
        self.assertEqual(len(api.writes),3)
        self.assertEqual(api.flash[0x4000:0x5000],b'\xff'*4096)
        self.assertEqual(api.flash[:0x4000],plan.before[:0x4000])
        self.assertEqual(api.flash[0xff000:],plan.before[0xff000:])
        self.assertEqual(api.calls[-1][0],'close')

    def test_os_boundary_refuses_unarmed_reordered_and_protected_writes(self):
        raw,plan,api=self.fixture();session=writer.session_class()(api,api.candidate,MemoryJournal(),raw,plan)
        op=writer.erase(0x4000)
        with self.assertRaises(source.Error):session._admit_vendor_transfer(op.command,None,16)
        session.arm(plan.before)
        for address in (0,0xff000,0x5000):
            with self.assertRaises(source.Error):session._admit_vendor_transfer(writer.erase(address).command,None,16)
        self.assertEqual(session.next_mutation,0)

    def test_final_header_body_corruption_never_publishes_crc(self):
        raw,plan,api=self.fixture(corrupt_final_body=True)
        with self.assertRaisesRegex(source.Error,'Header body differs'):
            writer.perform(api,raw,MemoryJournal(),plan,expected_candidate=api.candidate.public())
        self.assertEqual(api.flash[0x4000:0x4002],b'\xff\xff')
        self.assertNotIn((0xFB04,0x4000,2),api.writes)
        self.assertEqual(api.calls[-1][0],'close')

    def test_helper_nor_error_stops_without_any_following_mutation(self):
        raw,plan,api=self.fixture(nor_error_after=3);journal=MemoryJournal()
        with self.assertRaisesRegex(source.Error,'NOR error'):
            writer.perform(api,raw,journal,plan,expected_candidate=api.candidate.public())
        self.assertEqual(len(api.writes),3)
        self.assertEqual(len([x for x in journal.events if x['event']=='migration_mutation_complete']),2)
        self.assertEqual(api.flash[0x4000:0x5000],b'\xff'*4096)

    def test_torn_erase_and_program_are_retained_for_explicit_diagnosis(self):
        for index in (1,3):
            with self.subTest(index=index):
                raw,plan,api=self.fixture(partial_mutation=index);journal=MemoryJournal()
                with self.assertRaisesRegex(backup.BackupError,'lost completion'):
                    writer.perform(api,raw,journal,plan,expected_candidate=api.candidate.public())
                self.assertEqual(len(api.writes),index)
                assessment=recovery.assess(plan,bytes(api.flash),journal.events)
                self.assertTrue(assessment['pending_mutation'])
                self.assertFalse(assessment['automatic_resume'])
                self.assertEqual(api.flash[:0x4000],plan.before[:0x4000])

    def test_source_backup_retains_partial_evidence_without_verified_result(self):
        raw,plan,api=self.fixture(corrupt_read_at=0x2000)
        with tempfile.TemporaryDirectory() as tmp:
            journal=MemoryJournal(tmp)
            with self.assertRaisesRegex(backup.BackupError,'CRC32 differ'):
                reader_backup.perform(api,raw,journal,expected_location_sha256=api.candidate.public()['location_sha256'],attach_only=True)
            self.assertEqual((Path(tmp)/'flash-pass-1.bin').stat().st_size,source.FLASH_BYTES)
            self.assertFalse((Path(tmp)/'flash-pass-2.bin').exists())
            self.assertNotIn('source_backup_verified',[e['event'] for e in journal.events])
            self.assertEqual(api.writes,[])

    def test_recovery_recognizes_completed_nor_with_lost_completion(self):
        raw,plan,api=self.fixture(fail_mutation=3);journal=MemoryJournal()
        with self.assertRaises(backup.BackupError):
            writer.perform(api,raw,journal,plan,expected_candidate=api.candidate.public())
        result=recovery.assess(plan,bytes(api.flash),journal.events)
        self.assertEqual(result['status'],'interrupted_plan_recognized')
        self.assertTrue(result['pending_mutation'])
        self.assertFalse(result['write_authorized'])
        self.assertFalse(result['automatic_resume'])
        damaged=bytearray(api.flash);damaged[0xff001]^=1
        with self.assertRaisesRegex(planner.MigrationPlanError,'Protected'):
            recovery.assess(plan,bytes(damaged),journal.events)
        damaged=bytearray(api.flash);damaged[0x6000]^=1
        with self.assertRaisesRegex(planner.MigrationPlanError,'outside'):
            recovery.assess(plan,bytes(damaged),journal.events)

    def test_recovery_refuses_journal_with_missing_or_reordered_intent(self):
        raw,plan,api=self.fixture(fail_mutation=1);journal=MemoryJournal()
        with self.assertRaises(backup.BackupError):
            writer.perform(api,raw,journal,plan,expected_candidate=api.candidate.public())
        events=[dict(e) for e in journal.events]
        for event in events:
            if event['event']=='migration_mutation_intent':event['address']=0x5000
        with self.assertRaisesRegex(planner.MigrationPlanError,'exact ordered'):
            recovery.assess(plan,bytes(api.flash),events)
        with self.assertRaises(planner.MigrationPlanError):recovery.assess(plan,bytes(api.flash),[])

if __name__=='__main__':unittest.main()
