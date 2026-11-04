# SPDX-License-Identifier: GPL-3.0-only
"""Observed fresh-storage protocol regression; no device access."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import fm1_native_bridge_v29 as bridge


# Amethyst's first FMER736 startup after V16 migration, 2026-11-04 UTC.
# Contains storage counters/checksums only; no unit identity or musical data.
FRESH_STATUS = bytes.fromhex(
    'f0 7d 46 4d 45 52 15 34 20 31 20 30 20 32 20 36 35 35 33 35 20 31 20 '
    '30 20 30 20 31 32 38 20 36 35 35 33 35 20 30 20 30 20 37 33 20 30 20 '
    '30 20 32 30 33 34 35 33 37 37 39 30 20 30 20 34 30 30 30 20 33 20 '
    '36 35 35 33 35 20 30 20 31 36 20 30 f7')


def changed(**fields):
    values = dict(zip(bridge.STORE_FIELDS, bridge.native._decimal_fields(FRESH_STATUS, 21)))
    values.update(fields)
    return bridge.native.PREFIX + bytes([21]) + ' '.join(str(values[k]) for k in bridge.STORE_FIELDS).encode('ascii') + bytes([247])


class FreshStorageTests(unittest.TestCase):
    def test_observed_fresh_boot_exposes_default_instruments_without_recalled_slot(self):
        result = bridge.parse_store_status(FRESH_STATUS)
        self.assertEqual((result['ready'], result['busy'], result['valid_slots']), (1, 0, 128))
        self.assertEqual((result['slot'], result['latest_slot'], result['latest_project']), (65535, 65535, 65535))
        self.assertEqual((result['result_name'], result['blank_cells'], result['generation']), ('empty', 73, 0))

    def test_no_slot_sentinel_is_not_allowed_during_transfer_or_success(self):
        for fields in ({'ready': 0}, {'busy': 1}, {'action': 1}, {'action': 9}, {'result': 0},
                       {'job': 1}, {'finished_job': 1}, {'latest_slot': 0}, {'latest_project': 0},
                       {'slot': 128}, {'slot': 65534}, {'slot': 65536}):
            with self.subTest(fields=fields), self.assertRaises(bridge.native.NativeStateError):
                bridge.parse_store_status(changed(**fields))

    def test_named_slot_replies_and_other_storage_guards_remain_validated(self):
        self.assertEqual(bridge.parse_store_status(changed(slot=127, result=0, job=1, finished_job=1))['slot'], 127)
        for fields in ({'native_bytes': 3999}, {'schema': 3}, {'project_capacity': 17},
                       {'valid_slots': 129}, {'fx_default': 720}, {'blank_cells': 74}):
            with self.subTest(fields=fields), self.assertRaises(bridge.native.NativeStateError):
                bridge.parse_store_status(changed(**fields))

    def test_no_slot_sentinel_cannot_be_used_in_commands(self):
        for make in (lambda: bridge.slot_request(23, 65535), lambda: bridge.slot_request(24, 65535),
                     lambda: bridge.store_action_request(1, 65535, 0, 0),
                     lambda: bridge.store_action_request(2, 65535, 0, 0)):
            with self.assertRaises(bridge.native.NativeStateError): make()


if __name__ == '__main__': unittest.main()
