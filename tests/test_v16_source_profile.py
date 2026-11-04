# SPDX-License-Identifier: GPL-3.0-only
"""Public source admission accepts variable saved state, never unknown code."""
from dataclasses import replace
import hashlib
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import fm1_v16_source_profile as profile
import fm1_v16_migration_plan as shape
import fm1_rom_source_write as writer

class SourceAdmissionTests(unittest.TestCase):
    def fixture(self):
        raw=bytes((i//4096)%251 for i in range(shape.FLASH_BYTES))
        p=patch.object(profile,'SOURCE_PREFIX_SHA256',hashlib.sha256(raw[:profile.SOURCE_PREFIX_END]).hexdigest())
        p.start();self.addCleanup(p.stop)
        return raw
    def test_variable_native_state_and_identity_tail_are_not_private_pins(self):
        raw=self.fixture();changed=bytearray(raw)
        for at in (0xa9000,0xba000,0xda000,0xec000,0xff000,0xfffff):changed[at]^=0x47
        report=profile.attest(bytes(changed),bytes(changed))
        self.assertTrue(report['saved_data_variable'])
        self.assertEqual(report['full_backup_sha256'],profile.sha(changed))
        self.assertFalse(report['identity_alone_sufficient'])
        self.assertFalse(report['old935_staging_allowed'])
    def test_unknown_boot_code_and_disagreeing_dumps_are_refused(self):
        raw=self.fixture()
        for at in (0,0x3fff,0x4000,0x92000,0xa8fff):
            changed=bytearray(raw);changed[at]^=1
            with self.subTest(at=at),self.assertRaisesRegex(shape.MigrationPlanError,'code/boot'):
                profile.attest(bytes(changed),bytes(changed))
        changed=bytearray(raw);changed[-1]^=1
        with self.assertRaisesRegex(shape.MigrationPlanError,'copies differ'):profile.attest(raw,bytes(changed))
    def test_pending_spl_record_refuses_installation_without_deleting_it(self):
        raw=bytearray(self.fixture());record=bytearray(80)
        struct.pack_into('<H',record,6,0x5441);struct.pack_into('<H',record,0,shape.package.crc16(record[2:]))
        raw[0xe4f00:0xe4f50]=record;original=bytes(raw)
        with self.assertRaisesRegex(shape.MigrationPlanError,'Pending updater'):profile.attest(original,original)
        self.assertEqual(bytes(raw),original)
    def test_bad_lengths_mutable_bytes_and_unknown_target_are_rejected(self):
        raw=self.fixture()
        for value in (b'',raw[:-1],bytearray(raw)):
            with self.assertRaises(shape.MigrationPlanError):profile.attest(value,value)
        with self.assertRaisesRegex(shape.MigrationPlanError,'reviewed FMER package'):
            profile.plan_migration(raw,raw,b'unknown',initialize_fmer_journal=True)
        with self.assertRaises(shape.MigrationPlanError):profile.verify_plan({'sectors':[]})

class ActualSourceProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source=ROOT/'private/rom-backups/Amethyst-V16-release736-stable/20261103T231712.507272Z-18ddbba5/flash-pass-1.bin'
        candidates=sorted((ROOT/'artifacts/release-736-r2').glob('package-*/fmer736-compatible-r2.fwsc'))
        target=next((path for path in candidates if profile.sha(path.read_bytes()) in profile.TARGETS),None)
        if not source.is_file() or target is None:raise unittest.SkipTest('Optional private V16 qualification input absent')
        cls.source=source.read_bytes();cls.target=target.read_bytes()
    def test_changed_user_storage_creates_distinct_preserving_plan(self):
        raw=bytearray(self.source)
        for at in (0xa9000,0xba000,0xda000,0xec000,0xff000,0xfffff):raw[at]^=0x47
        raw=bytes(raw)
        migration=profile.plan_migration(raw,raw,self.target,initialize_fmer_journal=True)
        report=writer.verify_execution_plan(migration)
        self.assertFalse(report['private_unit_pin_required'])
        self.assertNotEqual(report['before_sha256'],shape.BACKUP_SHA256)
        self.assertEqual(migration.after[shape.JOURNAL_BEGIN:shape.JOURNAL_END],b'\xff'*0x49000)
        for lo,hi in shape.PROTECTED:self.assertEqual(migration.after[lo:hi],raw[lo:hi])
        self.assertEqual(migration.sectors[0].purpose,'invalidate_application_header')
        self.assertEqual(migration.sectors[-1].programming_ranges,((0x4002,4094),(0x4000,2)))
    def test_mutated_plan_or_implicit_storage_conversion_never_admitted(self):
        p=profile.plan_migration(self.source,self.source,self.target,initialize_fmer_journal=True)
        for changed in (replace(p,sectors=p.sectors[1:]),replace(p,sectors=tuple(reversed(p.sectors))),replace(p,initialize_fmer_journal=False)):
            with self.assertRaises(shape.MigrationPlanError):writer.verify_execution_plan(changed)
        uninitialized=profile.plan_migration(self.source,self.source,self.target)
        with self.assertRaisesRegex(shape.MigrationPlanError,'explicitly initialized'):profile.verify_plan(uninitialized)

    def test_superseded_development_packages_have_no_public_write_admission(self):
        for tag in ('e','f'):
            path=ROOT/f'artifacts/release-736-r2/package-{tag}-qualified/fmer736-compatible-r2.fwsc'
            if not path.is_file():continue
            with self.subTest(candidate=tag),self.assertRaisesRegex(shape.MigrationPlanError,'reviewed FMER package'):
                profile.plan_migration(self.source,self.source,path.read_bytes(),initialize_fmer_journal=True)

if __name__=='__main__':unittest.main()
