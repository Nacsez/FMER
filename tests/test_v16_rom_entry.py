# SPDX-License-Identifier: GPL-3.0-only
import sys
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import fm1_v16_rom_entry as entry


class Session:
    def __init__(self, identity=entry.IDENTITY):
        self.identity = identity
        self.sent = []

    def identify(self):
        return self.identity

    def _send(self, raw, purpose):
        self.sent.append((raw, purpose))


class Journal:
    def __init__(self, fail=False):
        self.events = []
        self.fail = fail

    def record(self, event, **fields):
        if self.fail:
            raise OSError("disk full")
        self.events.append((event, fields))


class V16RomEntryTests(unittest.TestCase):
    def test_source_pin_refuses_missing_and_changed_package_before_identity(self):
        for raw in (b"", bytes(entry.SOURCE_BYTES), b"FM-1_016"):
            session = Session()
            with self.assertRaises(entry.transport.UpdateError):
                entry.enter(session, Journal(), raw)
            self.assertEqual(session.sent, [])

    @patch.object(entry, "qualify_source", return_value={"flash_writes": False})
    def test_only_exact_v16_identity_can_request_entry(self, _):
        for identity in ("FM-1_015", "FM-1_736", "ota-FM-1_015", "FM-1_a16", ""):
            with self.subTest(identity=identity):
                session = Session(identity)
                with self.assertRaises(entry.transport.UpdateError):
                    entry.enter(session, Journal(), b"fixture")
                self.assertEqual(session.sent, [])

    @patch.object(entry, "qualify_source", return_value={"flash_writes": False})
    def test_durable_intent_precedes_only_soft_key(self, _):
        session, journal = Session(), Journal()
        result = entry.enter(session, journal, b"fixture")
        self.assertEqual(session.sent, [(entry.ROM_KEY, "reviewed_stock_v16_nonstaging_rom_entry")])
        self.assertEqual([event for event, _ in journal.events], ["v16_rom_entry_intent", "v16_rom_entry_sent"])
        self.assertFalse(result["rom_verified"])
        self.assertFalse(result["flash_writes"])
        self.assertFalse(result["update_loader_staged"])

    @patch.object(entry, "qualify_source", return_value={"flash_writes": False})
    def test_durable_intent_failure_never_resets(self, _):
        session = Session()
        with self.assertRaises(OSError):
            entry.enter(session, Journal(fail=True), b"fixture")
        self.assertEqual(session.sent, [])

    def test_exact_local_publisher_source_static_proof(self):
        path = ROOT / "third_party/acquired/stock-v16-20261022/FM-1.fwsc"
        if not path.is_file():
            self.skipTest("Private publisher source is intentionally not redistributed")
        proof = entry.qualify_source(path.read_bytes())
        self.assertEqual(proof["source_sha256"], entry.SOURCE_SHA256)
        self.assertFalse(proof["installed_code_hash_attested"])

    def test_product_entry_needs_no_stock_asset_and_never_admits_writes(self):
        session,journal=Session(),Journal()
        result=entry.enter_reviewed(session,journal)
        self.assertEqual(session.sent,[(entry.ROM_KEY,'reviewed_stock_v16_nonstaging_rom_entry')])
        self.assertFalse(result['rom_verified']);self.assertFalse(result['flash_writes'])
        self.assertFalse(journal.events[0][1]['installed_code_hash_attested'])
        bad=Session('FM-1_015')
        with self.assertRaises(entry.transport.UpdateError):entry.enter_reviewed(bad,Journal())
        self.assertEqual(bad.sent,[])

    def test_product_entry_journal_failure_never_sends(self):
        session=Session()
        with self.assertRaises(OSError):entry.enter_reviewed(session,Journal(fail=True))
        self.assertEqual(session.sent,[])


if __name__ == "__main__":
    unittest.main()
