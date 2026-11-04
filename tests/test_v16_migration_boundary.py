# SPDX-License-Identifier: GPL-3.0-only
"""Known V16 source layout refusal must precede all updater writes. No devices."""
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
import companion_stock as stock
import fm1_flash_transport as transport
import inspect_firmware_candidate as inspect
import stock_v16_research as v16


class V16MigrationBoundaryTests(unittest.TestCase):
    def session(self, identity='FM-1_016'):
        session = Mock()
        session.verified_identity = identity
        session.close.return_value = []
        return session

    def test_fmer_install_refuses_v16_before_staging_and_closes_port(self):
        session, journal, package = self.session(), Mock(), Mock()
        package.report = {'compatible_layout': True}
        with patch.object(transport, 'require_write_qualification'), \
                patch.object(transport, 'update_identities', return_value=('compatible-FM-1', 'ota-FM-1_935', 'FM-1_736')), \
                patch.object(transport, 'find_session', return_value=session) as find, \
                patch.object(transport, 'serve') as serve:
            with self.assertRaisesRegex(transport.UpdateError, 'V16 migration installer.*No updater or firmware data was sent'):
                transport.perform_update(Mock(), package, journal)
        serve.assert_not_called()
        session.loader_control.assert_not_called()
        session.close.assert_called_once()
        find.assert_called_once()
        event = next(call for call in journal.record.call_args_list if call.args[0] == 'source_layout_migration_required')
        self.assertFalse(event.kwargs['updater_staged'])
        self.assertFalse(event.kwargs['firmware_data_sent'])

    def test_current_v15_application_restore_is_not_a_v16_downgrade(self):
        session = self.session()
        with patch.object(stock, 'prepare', return_value=Mock()), \
                patch.object(transport, 'find_session', return_value=session), \
                patch.object(transport, 'serve') as serve:
            with self.assertRaisesRegex(transport.UpdateError, 'different storage layout'):
                stock.perform(Mock(), b'previously validated stock payload', Mock())
        serve.assert_not_called()
        session.loader_control.assert_not_called()
        session.close.assert_called_once()

    def test_diagnostic_guard_does_not_widen_or_replace_existing_admission(self):
        for identity in ('FM-1_015', 'FM-1_734', 'FM-1_735', 'FM-1_736', 'ota-FM-1_935'):
            journal = Mock()
            transport.require_source_layout_before_staging(identity, journal)
            journal.record.assert_not_called()
        # Returning from this narrow guard grants no write token or package.
        self.assertIsNone(transport.require_source_layout_before_staging('FM-1_9999999', Mock()))

    def test_pinned_v16_descriptor_covers_old_updater_record(self):
        source = ROOT/'third_party/acquired/stock-v16-20261022/FM-1.fwsc'
        if not source.exists():
            self.skipTest('Optional private V16 acquisition unavailable')
        report = inspect.inspect(source.read_bytes(), v16.SHA256)
        self.assertEqual(report['product'], 'FM-1_016')
        sequence = next(item for item in report['application_headers'] if item['name'] == 'SEQ64')
        self.assertEqual((sequence['address'], sequence['bytes']), (0xDA000, 0x12000))
        self.assertLessEqual(sequence['address'], 0xE7F00)
        self.assertLess(0xE7F00, sequence['address']+sequence['bytes'])
        self.assertFalse(report['installable'])


if __name__ == '__main__':
    unittest.main()
