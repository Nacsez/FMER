# SPDX-License-Identifier: GPL-3.0-only
"""Cross-check the enabled V16 installer against its actual release artifacts.

No device, private backup or development receipt is needed. Corresponding Source
omits release payloads/catalogs, so only the three artifact checks may be skipped
there; the public admission, worker, profile and source checks still execute.
"""
import hashlib
import json
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import companion_recovery_worker as worker
import fm1_package as package
import fm1_rom_source as helper
import fm1_v16_source_profile as profile
import release_firmware as release

ADMISSION = 'docs/release/V16_736_ADMISSION.json'
PROFILE = 'fm1-compatible-to-736-r2'
PAYLOAD = 'fmer736-compatible-r2.fwsc'
PUBLIC_SOURCES = {
    name: 'tools/' + name for name in (
        'fm1_rom_source.py', 'fm1_rom_source_backup.py', 'fm1_rom_source_write.py',
        'fm1_rom_migration_recovery.py', 'fm1_v16_source_profile.py',
        'fm1_v16_migration_plan.py', 'fm1_clock_boot.py')
}
PUBLIC_SOURCES.update({
    'clock_boot.h': 'firmware/fm1/clock_boot.h',
    'CLOCK_PROVENANCE.json': 'firmware/fm1/CLOCK_PROVENANCE.json',
})


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class V16ReleaseAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.assertIs(type(worker.INSTALL_QUALIFIED), bool)
        if not worker.INSTALL_QUALIFIED:
            self.skipTest('V16 installation is deliberately not release-admitted')
        self.raw = (ROOT / ADMISSION).read_bytes()
        self.admission = json.loads(self.raw)

    def test_enabled_worker_cites_exact_qualified_public_receipt(self):
        data = self.admission
        self.assertEqual(data['schema'], 1)
        self.assertIs(data['install_qualified'], True)
        self.assertEqual(data['status'], 'qualified_composed')
        self.assertEqual(data['pending_release_gates'], {})
        self.assertIs(data['source_profile_update_pending'], False)
        text = (ROOT / 'tools/companion_recovery_worker.py').read_text(encoding='utf8')
        # The citation is immediately attached to this gate, not a digest that
        # happens to occur elsewhere in a module or a caller-controlled token.
        citation = re.search(
            r'^# docs/release/V16_736_ADMISSION\.json\s*\n'
            r'# SHA256 ([0-9a-f]{64})\s*\nINSTALL_QUALIFIED\s*=\s*True\b',
            text, re.MULTILINE)
        self.assertIsNotNone(citation)
        self.assertEqual(citation.group(1), digest(self.raw))

    def test_only_receipt_target_has_source_profile_admission(self):
        target = self.admission['target']
        self.assertEqual(set(target), {'package_sha256', 'elf_sha256', 'flash_sha256'})
        for value in target.values():
            self.assertRegex(value, r'^[0-9a-f]{64}$')
        self.assertEqual(profile.TARGETS, {target['package_sha256']: target['flash_sha256']})
        scope = self.admission['source_scope']
        self.assertEqual(scope['code_prefix_bytes'], profile.SOURCE_PREFIX_END)
        self.assertEqual(scope['code_prefix_sha256'], profile.SOURCE_PREFIX_SHA256)
        self.assertEqual(scope['matching_backup_passes_required'], 2)
        self.assertEqual(scope['full_backup_bytes'], helper.FLASH_BYTES)
        self.assertIs(scope['identity_alone_sufficient'], False)

    def test_admitted_migration_and_clock_sources_are_current(self):
        pins = self.admission['public_source_sha256']
        self.assertEqual(set(pins), set(PUBLIC_SOURCES))
        for name, path in PUBLIC_SOURCES.items():
            with self.subTest(source=path):
                self.assertEqual(digest((ROOT / path).read_bytes()), pins[name])
        source = self.admission['source_helper']
        self.assertEqual(source['binary_sha256'], helper.RAW_SHA256)
        self.assertEqual(source['binary_bytes'], helper.RAW_BYTES)
        self.assertEqual(source['commit'], helper.COMMIT)
        self.assertEqual(source['license'], 'MIT')
        self.assertIs(source['vendor_binary_bundled'], False)

    def test_composed_scope_does_not_claim_direct_or_universal_recovery(self):
        data = self.admission
        self.assertEqual(data['qualification_method'], 'composed')
        limits = data['scope_limits']
        for key in (
            'direct_v16_to_final_payload_rom_transfer_physically_exercised',
            'physical_power_loss_or_torn_flash_recovery_qualified',
            'arbitrary_bootloader_compatible', 'universal_unbrick_supported',
            'stock_v15_under_preserved_v16_boot_qualified',
            'alternate_admin_account_uac_usability_qualified',
            'source_helper_clock_is_audio_clock_claim',
        ):
            with self.subTest(limit=key):
                self.assertIs(limits[key], False)
        self.assertEqual(data['protected_intervals'], [list(x) for x in profile.shape.PROTECTED])
        self.assertEqual(data['application_interval'], [profile.shape.APP_BEGIN, profile.shape.APP_END])
        self.assertEqual(data['initialized_fmer_journal_interval'],
                         [profile.shape.JOURNAL_BEGIN, profile.shape.JOURNAL_END])
        self.assertIs(data['offline_writer_cases']['no_automatic_write_retry'], True)

    def test_completed_runtime_evidence_keeps_original_reserve_threshold(self):
        data = self.admission
        for key in (
            'physical_v16_to_intermediate_and_cold_start', 'exact_final_writer_simulation',
            'exact_final_source_reproduction', 'exact_final_offline_checks', 'menu',
            'mixed', 'short', 'ordinary_final_update_and_full_preservation',
            'final_connected_long', 'final_physical_cold_recall',
        ):
            self.assertIs(data['evidence_completed'][key], True, key)
        measured = data['measured_runtime']
        self.assertEqual(measured['unchanged_cpu_reserve_gate_us'], 2177)
        long = measured['long_capture']
        self.assertGreaterEqual(long['seconds'], 600)
        self.assertGreaterEqual(long['unforced_tail_seconds_minimum'], 60)
        self.assertEqual(len(long['per_unit_peak_us']), 2)
        for value in long['per_unit_peak_us']:
            self.assertIs(type(value), int)
            self.assertGreater(value, 0)
            self.assertLessEqual(value, 2177)
        self.assertGreater(long['sent_clocks'], 20000)
        self.assertEqual(long['sent_clocks'], long['received_clocks'])
        for key in ('functional_pass', 'cpu_reserve_pass', 'original_state_restored'):
            self.assertIs(long[key], True)
        cold = measured['physical_cold_recall']
        self.assertEqual(cold['units'], 2)
        self.assertIs(cold['original_musical_state_preserved'], True)
        self.assertIs(cold['both_clock_paths_qualified'], True)

    def test_public_evidence_contains_opaque_receipts_without_private_paths(self):
        data = self.admission
        self.assertTrue(data['sanitized_evidence'])
        for label, item in data['sanitized_evidence'].items():
            self.assertRegex(label, r'^[a-zA-Z0-9_.-]+$')
            self.assertEqual(set(item), {'sha256'})
            self.assertRegex(item['sha256'], r'^[0-9a-f]{64}$')
        text = json.dumps(data).lower()
        for token in ('pciroot', 'usbroot', 'interface_sha256', 'private/',
                      'private\\', 'artifacts/', 'artifacts\\', 'before_sha256',
                      'after_sha256', 'full_backup_sha256', 'native_before_sha256',
                      'native_after_sha256'):
            self.assertNotIn(token, text)
        self.assertIsNone(re.search(r'[a-z]:[\\/]|(?:[0-9a-f]{2}:){5}[0-9a-f]{2}', text))

    def test_bundled_catalog_matches_receipt_and_current_execution_sources(self):
        path = ROOT / 'firmware/releases/catalog.json'
        if not path.is_file():
            self.skipTest('Source-only tree has no bundled firmware catalog')
        catalog = json.loads(path.read_bytes())
        entries = [item for item in catalog['releases'] if item['id'] == PROFILE]
        self.assertEqual(len(entries), 1)
        entry = entries[0]
        self.assertEqual(entry['filename'], PAYLOAD)
        self.assertEqual(entry['product'], 'FM-1_736')
        self.assertEqual(entry['package_sha256'], self.admission['target']['package_sha256'])
        self.assertTrue(entry['source_files'])
        for pin in entry['source_files']:
            path = Path(pin['path'])
            self.assertFalse(path.is_absolute())
            self.assertNotIn('..', path.parts)
            with self.subTest(source=pin['path']):
                self.assertEqual(digest((ROOT / path).read_bytes()), pin['sha256'])

    def test_actual_bundled_package_decodes_to_admitted_flash(self):
        path = ROOT / 'firmware/releases' / PAYLOAD
        if not path.is_file():
            self.skipTest('Source-only tree has no bundled firmware payload')
        raw = path.read_bytes()
        self.assertEqual(digest(raw), self.admission['target']['package_sha256'])
        product, _, files = package.decode_package(raw, compatible_identity=True)
        self.assertEqual(product, 'FM-1_736')
        flash = files['flash.bin']['payload']
        self.assertEqual(len(flash), profile.shape.APP_END)
        self.assertEqual(digest(flash), self.admission['target']['flash_sha256'])

    def test_shared_metadata_does_not_hide_other_bundled_releases(self):
        path = ROOT / 'firmware/releases/catalog.json'
        if not path.is_file():
            self.skipTest('Source-only tree has no bundled firmware catalog')
        entries = json.loads(path.read_bytes())['releases']
        self.assertTrue(entries)
        payloads = [path.parent / item['filename'] for item in entries]
        if not any(item.is_file() for item in payloads):
            self.skipTest('Source-only tree has no bundled firmware payloads')
        # Once a bundle exists, a missing individual payload is a packaging
        # failure, not permission to skip the older release's admission check.
        self.assertTrue(all(item.is_file() for item in payloads))
        available = release.available()
        self.assertEqual({item['id'] for item in available}, {item['id'] for item in entries})
        self.assertEqual(len(available), len(entries))
        for item in available:
            with self.subTest(release=item['id']):
                self.assertIs(item['available'], True, item.get('error'))


if __name__ == '__main__':
    unittest.main()
