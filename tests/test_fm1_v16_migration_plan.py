# SPDX-License-Identifier: GPL-3.0-only
"""Offline sector-plan boundaries; never imports a hardware transport."""
from dataclasses import replace
from pathlib import Path
import struct,sys,unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import fm1_v16_migration_plan as plan

class SectorBoundaryTests(unittest.TestCase):
    def images(self,initialize=False):
        before=bytes((i//4096)%251 for i in range(plan.FLASH_BYTES));after=bytearray(before)
        after[plan.APP_BEGIN:plan.APP_END]=b'\x5a'*(plan.APP_END-plan.APP_BEGIN)
        if initialize:after[plan.JOURNAL_BEGIN:plan.JOURNAL_END]=b'\xff'*(plan.JOURNAL_END-plan.JOURNAL_BEGIN)
        return before,bytes(after)
    def test_every_interrupted_step_preserves_protected_ranges_and_invalidates_header_until_commit(self):
        for initialize in (False,True):
            before,after=self.images(initialize);steps=plan._sectors(before,after,initialize)
            flash=bytearray(before)
            self.assertEqual(steps[-1].address,0x4000)
            self.assertEqual(steps[0].address,0x4000)
            self.assertEqual(steps[0].purpose,'invalidate_application_header')
            self.assertEqual(steps[0].programming_ranges,())
            self.assertTrue(steps[0].erase_required)
            self.assertEqual(len({s.address for s in steps}),len(steps)-1)
            self.assertEqual(steps[-1].before,b'\xff'*4096)
            self.assertFalse(steps[-1].erase_required)
            self.assertEqual(steps[-1].programming_ranges,((0x4002,4094),(0x4000,2)))
            for index,step in enumerate(steps):
                self.assertEqual(bytes(flash[step.address:step.address+4096]),step.before)
                self.assertEqual(step.address%4096,0)
                flash[step.address:step.address+4096]=step.after
                for lo,hi in plan.PROTECTED:self.assertEqual(bytes(flash[lo:hi]),before[lo:hi])
                if index<len(steps)-1:self.assertEqual(bytes(flash[0x4000:0x5000]),b'\xff'*4096)
            self.assertEqual(bytes(flash),after)
            # Full backup reverses every planned byte, without guessing a V16
            # patch/pattern codec or relying on the target's new native format.
            for step in reversed(steps):flash[step.address:step.address+4096]=step.before
            self.assertEqual(bytes(flash),before)
    def test_no_protected_byte_or_implicit_storage_conversion(self):
        before,after=self.images()
        for offset in (0,0x3fff,0x93000,0x960e8,0x96fff,0xe0000,0xff000,0xfffff):
            changed=bytearray(after);changed[offset]^=1
            with self.subTest(offset=offset),self.assertRaises(plan.MigrationPlanError):plan._sectors(before,bytes(changed),False)
        changed=bytearray(after);changed[0x97000]^=1
        with self.assertRaises(plan.MigrationPlanError):plan._sectors(before,bytes(changed),False)
        with self.assertRaises(plan.MigrationPlanError):plan._sectors(before,bytes(changed),True)
        for invalid in (1,None,'yes'):
            with self.assertRaises(plan.MigrationPlanError):plan._sectors(before,after,invalid)
    def test_no_unnecessary_sector_erase_or_headerless_commit(self):
        before,after=self.images();steps=plan._sectors(before,after,False)
        self.assertTrue(all(s.before!=s.after for s in steps))
        with self.assertRaises(plan.MigrationPlanError):plan._sectors(before,before,False)
        changed=bytearray(after);changed[0x4000:0x5000]=before[0x4000:0x5000]
        with self.assertRaises(plan.MigrationPlanError):plan._sectors(before,bytes(changed),False)
    def test_active_record_detection_is_conservative_and_readonly(self):
        flash=bytearray(b'\xff'*plan.FLASH_BYTES);at=0xe7f00
        record=bytearray(80);struct.pack_into('<H',record,6,0x5441)
        struct.pack_into('<H',record,0,plan.package.crc16(record[2:]));flash[at:at+80]=record
        before=bytes(flash);self.assertEqual(plan.active_update_records(before),(at,))
        self.assertEqual(bytes(flash),before)
        flash[at]^=1;self.assertEqual(plan.active_update_records(bytes(flash)),())
    def test_wrong_extents_types_and_unpinned_inputs_rejected(self):
        for raw in (b'',bytes(1024),bytearray(plan.FLASH_BYTES)):
            with self.assertRaises(plan.MigrationPlanError):plan.plan_migration(raw,raw,b'')
        with self.assertRaises(plan.MigrationPlanError):plan.plan_migration(bytes(plan.FLASH_BYTES),bytes(plan.FLASH_BYTES),b'')
        with self.assertRaises(plan.MigrationPlanError):plan.verify_plan({'sectors':[]})

class ActualPinnedPlanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root=ROOT/'private/rom-backups/Amethyst-V16-release736-stable/20261103T231712.507272Z-18ddbba5'
        package=ROOT/'artifacts/release-736-r2/package-e/fmer736-compatible-r2.fwsc'
        if not all(p.is_file() for p in (root/'flash-pass-1.bin',root/'flash-pass-2.bin',package)):
            raise unittest.SkipTest('Optional private exact-unit V16 double backup and candidate absent')
        cls.before=(root/'flash-pass-1.bin').read_bytes();cls.second=(root/'flash-pass-2.bin').read_bytes();cls.package=package.read_bytes()
        cls.init=plan.plan_migration(cls.before,cls.second,cls.package,initialize_fmer_journal=True)
    def test_reviewed_conversion_and_default_preservation_are_separate(self):
        migration=self.init;review=plan.verify_plan(migration)
        self.assertTrue(review['ready_for_reviewed_bench']);self.assertFalse(review['hardware_qualified']);self.assertFalse(review['public_installable'])
        self.assertFalse(review['atomic']);self.assertEqual(review['last_sector_address'],0x4000)
        self.assertEqual(review['sector_count'],189)
        self.assertEqual(review['unique_sector_count'],188)
        self.assertFalse(review['static_recovery']['physical_rom_fallback_qualified'])
        self.assertEqual(migration.after[0x97000:0xe0000],b'\xff'*0x49000)
        for lo,hi in plan.PROTECTED:self.assertEqual(migration.before[lo:hi],migration.after[lo:hi])
        preserved=plan.plan_migration(self.before,self.second,self.package)
        self.assertFalse(preserved.ready_for_reviewed_bench)
        self.assertEqual(preserved.before[0x97000:0xe0000],preserved.after[0x97000:0xe0000])
        with self.assertRaisesRegex(plan.MigrationPlanError,'explicitly review'):plan.verify_plan(preserved)
        self.assertFalse(plan.verify_plan(preserved,require_ready=False)['ready_for_reviewed_bench'])
    def test_mutated_plan_order_contents_preimage_and_claims_cannot_be_admitted(self):
        p=self.init;wrong=bytearray(p.after);wrong[0x4000]^=1
        bad=(replace(p,after=bytes(wrong)),replace(p,sectors=tuple(reversed(p.sectors))),
             replace(p,sectors=p.sectors[:-1]),replace(p,sectors=p.sectors[1:]),replace(p,initialize_fmer_journal=False),
             replace(p,sectors=(*p.sectors[:-1],replace(p.sectors[-1],before=p.before[0x4000:0x5000]))),
             replace(p,journal_nonblank_sectors=()),replace(p,sectors=(replace(p.sectors[0],purpose='anything'),*p.sectors[1:])))
        for altered in bad:
            with self.subTest(altered=altered.sectors[0].address),self.assertRaises(plan.MigrationPlanError):plan.verify_plan(altered)
    def test_actual_header_body_byte_and_bit_prefixes_do_not_publish_entry(self):
        target=self.init.after[0x4000:0x4020]
        self.assertTrue(plan.application_header_valid(self.init.before[0x4000:0x4020]))
        self.assertTrue(plan.application_header_valid(target))
        # Enumerate ascending byte-program prefixes and both bit orders within
        # the in-flight byte. This is a bounded NOR prefix fault model, not a
        # proof for every possible arbitrary parallel partially-programmed page.
        for bit_order in (range(8),range(7,-1,-1)):
            header=bytearray(b'\xff'*32)
            self.assertFalse(plan.application_header_valid(bytes(header)))
            for position in range(2,32):
                for bit in bit_order:
                    header[position]&=target[position]|~(1<<bit)&255
                    self.assertFalse(plan.application_header_valid(bytes(header)))
            self.assertEqual(header[2:],target[2:])
    def test_crc_publication_cannot_validate_any_other_two_byte_value(self):
        target=self.init.after[0x4000:0x4020]
        valid=[]
        for crc in range(65536):
            head=crc.to_bytes(2,'little')+target[2:]
            if plan.application_header_valid(head):valid.append(head[:2])
        self.assertEqual(valid,[target[:2]])
        # At the point the final two bytes may become valid, every other byte
        # in the flash image must already be final; no patch/header/program
        # data remains to be written after this publication step.
        flash=bytearray(self.init.before)
        for step in self.init.sectors[:-1]:flash[step.address:step.address+4096]=step.after
        commit=self.init.sectors[-1]
        flash[0x4002:0x5000]=commit.after[2:]
        self.assertEqual(flash[:0x4000],self.init.after[:0x4000])
        self.assertEqual(flash[0x4002:],self.init.after[0x4002:])
        self.assertFalse(plan.application_header_valid(bytes(flash[0x4000:0x4020])))
    def test_backup_and_target_pins_are_checked_before_plan(self):
        changed=bytearray(self.before);changed[-1]^=1
        with self.assertRaises(plan.MigrationPlanError):plan.plan_migration(self.before,bytes(changed),self.package)
        with self.assertRaises(plan.MigrationPlanError):plan.plan_migration(bytes(changed),bytes(changed),self.package)
        changed=bytearray(self.package);changed[-1]^=1
        with self.assertRaises(plan.MigrationPlanError):plan.plan_migration(self.before,self.second,bytes(changed))

if __name__=='__main__':unittest.main()
