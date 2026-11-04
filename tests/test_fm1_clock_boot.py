# SPDX-License-Identifier: GPL-3.0-only
import unittest
from pathlib import Path
import sys
import hashlib
import json

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import fm1_clock_boot as clock


def encoded(values):
    return clock.native.PREFIX + bytes([41]) + ' '.join(map(str, values)).encode() + bytes([247])


def normalized():
    before = [0x10200, 0x100, 2, 0x45400203, 0x3F503026, 0, 0, 0x1234, 8, 9, 0x4000, 9]
    after = before.copy()
    after[2], after[5], after[6] = 6, 0x0940022B, 0x0750310C
    return [clock.MAGIC, 1, 2, 0, 15, 15, 27360, 320000000, 360000000] + before + after


class ClockRecordTests(unittest.TestCase):
    def test_adapted_source_and_retained_mit_provenance(self):
        root = Path(__file__).resolve().parents[1]
        record = json.loads((root / 'firmware/fm1/CLOCK_PROVENANCE.json').read_text())
        upstream, local = record['upstream'], record['adaptation']
        for relative, expected in ((upstream['retained_source'], upstream['sha256']),
                                   (upstream['retained_license'], upstream['license_sha256']),
                                   (local['path'], local['sha256'])):
            self.assertEqual(hashlib.sha256((root / relative).read_bytes()).hexdigest(), expected)
        self.assertIn('MIT', (root / 'NOTICE').read_text(encoding='utf-8'))

    def test_request_is_only_read_opcode(self):
        self.assertEqual(clock.request(), clock.native.PREFIX + bytes([41, 247]))

    def test_success_requires_current_boot_not_rescue(self):
        data = encoded(normalized())
        self.assertTrue(clock.parse(data, safe_mode=False)['current_boot_qualified'])
        self.assertFalse(clock.parse(data, safe_mode=True)['current_boot_qualified'])
        self.assertFalse(clock.parse(data)['current_boot_qualified'])
        self.assertEqual(clock.parse(data)['elapsed_us'], 1140)
        for bad in (0, 1, 'false', []):
            with self.assertRaises(ValueError):
                clock.parse(data, safe_mode=bad)

    def test_idempotent_profile(self):
        values = normalized()
        values[2], values[4], values[5], values[7] = 1, 0, 0, 360000000
        values[9:21] = values[21:33]
        self.assertTrue(clock.parse(encoded(values), safe_mode=False)['current_boot_qualified'])

    def test_unavailable_and_refusal_cannot_qualify(self):
        self.assertFalse(clock.parse(encoded([0] * 33))['record_valid'])
        values = normalized()
        values[2:6], values[7:9] = [3, 1, 0, 0], [0, 0]
        values[9:] = [0] * 24
        record = clock.parse(encoded(values), safe_mode=False)
        self.assertTrue(record['record_valid'])
        self.assertEqual(record['status_name'], 'refused')
        self.assertFalse(record['current_boot_qualified'])

    def test_retained_failure_never_qualifies(self):
        values = normalized()
        values[2], values[3], values[8] = 4, 4, 0
        result = clock.parse(encoded(values), safe_mode=True)
        self.assertTrue(result['retained_failure'])
        self.assertFalse(result['current_boot_qualified'])

    def test_reset_during_mmio_retains_incomplete_stage_without_qualifying(self):
        values = normalized()
        values[2], values[4], values[5], values[8] = 0, 9, 8, 0
        result = clock.parse(encoded(values), safe_mode=True)
        self.assertTrue(result['record_valid'])
        self.assertEqual((result['stage'], result['writes']), (9, 8))
        self.assertFalse(result['configured_360'])
        self.assertFalse(result['current_boot_qualified'])
        for status, stage, writes in ((4, 9, 8), (2, 9, 8), (0, 10, 8), (0, 8, 9)):
            bad = values.copy()
            bad[2], bad[4], bad[5] = status, stage, writes
            with self.assertRaises(ValueError):
                clock.parse(encoded(bad), safe_mode=True)

    def test_damaged_evidence_cannot_pass(self):
        for index in (3, 7, 8, 9, 10, 11, 12, 13, 14, 15,
                      17, 18, 20, 21, 22, 23, 24, 25, 26, 27, 29, 30, 32):
            values = normalized()
            values[index] ^= 0x100 if index in (9, 10, 21, 22) else 1
            self.assertFalse(clock.parse(encoded(values), safe_mode=False)['current_boot_qualified'], index)
        values = normalized()
        values[16] ^= 1  # stable SFC field, not the changing busy bit
        self.assertFalse(clock.parse(encoded(values), safe_mode=False)['current_boot_qualified'])

    def test_strict_extent_schema_unsigned_and_opcode(self):
        good = normalized()
        bad_cases = [good[:-1], good + [0]]
        for index, value in ((0, 1), (1, 2), (2, 5), (3, 6), (4, 16), (5, 14),
                             (6, -1), (6, 0x100000000)):
            bad = good.copy()
            bad[index] = value
            bad_cases.append(bad)
        for bad in bad_cases:
            with self.assertRaises(ValueError):
                clock.parse(encoded(bad))
        wrong = clock.native.PREFIX + bytes([40]) + b'0 ' * 32 + b'0\xf7'
        with self.assertRaises(ValueError):
            clock.parse(wrong)


if __name__ == '__main__':
    unittest.main()
