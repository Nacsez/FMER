"""736 uses native12 and explicitly adds BLE clock without widening older peers."""
from copy import deepcopy
from pathlib import Path
from unittest.mock import Mock
import unittest,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import companion_archive as archive
import companion_device as device
import fm1_native_bridge_v28 as old
import fm1_native_bridge_v29 as current
import fm1_flash_transport as transport
import fm1_package as package
import fm1_session as capture
from tests.test_companion_product import unit_backup


class Compatibility736(unittest.TestCase):
    def test_checkpoint_readback_keeps_catalog_and_backup_usable_without_new_write_action(self):
        # Firmware reports its internal startup checkpoint as last action13.
        # This is observable status, not permission for a new PC write opcode.
        values=[4,1,0,13,0,0,8,8,64,127,19,0,9,0,0,123,0,current.native.SIZE,3,65535,0,16,0]
        wire=current.native.PREFIX+bytes([21])+(' '.join(map(str,values))).encode()+bytes([247])
        session=Mock(verified_identity=current.IDENTITY)
        client=device.native_client(current.IDENTITY,session,Mock())
        saved=archive.validate(unit_backup());raw=archive.decode(saved['live'])
        def request(packet,label):
            opcode=packet[len(current.native.PREFIX)]
            if opcode==21:return wire
            self.assertIn(opcode,(23,29))
            slot=packet[len(current.native.PREFIX)+1]
            present=opcode==23 and slot>=64
            fields=[slot,int(present),19,0,0]+([32]*10 if present else [0]*10)
            return current.native.PREFIX+bytes([opcode])+(' '.join(map(str,fields))).encode()+bytes([247])
        client.request=Mock(side_effect=request)
        catalog=client.list_slots()
        self.assertEqual(catalog['status']['action'],13)
        self.assertEqual(sum(x['present'] for x in catalog['slots']),64)
        self.assertFalse(catalog['flash_writes'])
        client.snapshot=Mock(return_value=(raw,dict(live_generation=4)))
        client.status=Mock(return_value=dict(live_generation=4))
        client.midi_status=Mock(return_value=dict(settings=[0]*8))
        client.read_slot=Mock(return_value=(raw,{}))
        backup=archive.validate(archive.capture(client))
        self.assertEqual(backup['identity'],current.IDENTITY)
        self.assertEqual(sum(x is not None for x in backup['instruments']),64)
        session._send.assert_not_called()
        with self.assertRaises(ValueError):current.store_action_request(13,0,4,19)
        self.assertEqual(current.store_action_request(12,0,4,19)[len(current.native.PREFIX)],22)
        with self.assertRaises(ValueError):old.parse_store_status(wire)
        invalid=values.copy();invalid[3]=14
        with self.assertRaises(ValueError):current.parse_store_status(current.native.PREFIX+bytes([21])+(' '.join(map(str,invalid))).encode()+bytes([247]))

    def test_usb_audio_v2_reports_intentional_pauses_without_redefining_older_status(self):
        def frame(values):
            return capture.PREFIX+bytes([31])+(' '.join(map(str,values))).encode()+bytes([247])
        original=[1,500,1,1,1,1,1,264,*range(12)]
        latest=[2,*original[1:],3,6]
        parsed=current.parse_usb_audio(frame(latest))
        self.assertEqual(parsed['intentional_pauses'],3)
        self.assertEqual(parsed['intentional_pause_packets'],6)
        self.assertEqual(parsed['ring_frames'],264)
        self.assertEqual(old.parse_usb_audio(frame(original))['schema'],1)
        for invalid in (original,latest[:-1],[3,*latest[1:]]):
            with self.assertRaises(ValueError):current.parse_usb_audio(frame(invalid))
        with self.assertRaises(ValueError):old.parse_usb_audio(frame(latest))

    def test_new_bridge_requires_exact_identity_and_older_bridge_stays_strict(self):
        for identity in ('FM-1_734','FM-1_735','FM-1_737',None):
            session=Mock(verified_identity=identity)
            with self.assertRaisesRegex(RuntimeError,'exact'):
                current.NativeBridge(session,Mock())
            session._send.assert_not_called()
        session=Mock(verified_identity=current.IDENTITY)
        client=device.native_client(current.IDENTITY,session,Mock())
        self.assertIsInstance(client,current.NativeBridge)
        self.assertIs(current.native,old.native)
        self.assertIn(old.IDENTITY,device.BRIDGES)
        session.verified_identity=old.IDENTITY
        with self.assertRaisesRegex(RuntimeError,'lost exact'):client.request(b'bad','test')
        session._send.assert_not_called()

    def test_ble_clock_is_736_only_and_old_domains_unchanged(self):
        settings=[0,0,1,3,0,1,0,0]
        self.assertEqual(current.midi_settings_request(settings,0)[-9:-1],bytes(settings))
        with self.assertRaises(ValueError):old.midi_settings_request(settings,0)
        for source in (0,1,2):
            settings[3]=source
            self.assertEqual(current.midi_settings_request(settings,12),old.midi_settings_request(settings,12))
        for source in (-1,4,True):
            settings[3]=source
            with self.assertRaises(ValueError):current.midi_settings_request(settings,0)

    def test_backup_restoration_rejects_unsupported_clock_before_any_write(self):
        value=unit_backup();payload=deepcopy(value['payload']);payload['identity']=current.IDENTITY;payload['midi'][3]=3
        saved=archive.seal(payload);self.assertEqual(archive.validate(saved)['midi'][3],3)
        payload=deepcopy(payload);payload['identity']=old.IDENTITY
        with self.assertRaises(ValueError):archive.validate(archive.seal(payload))
        client=Mock();client.session.verified_identity=old.IDENTITY
        with self.assertRaisesRegex(ValueError,'requires FMER736'):archive.restore(client,saved,Path('unused'))
        client.push_slot.assert_not_called();client.push_project.assert_not_called();client.restore.assert_not_called()

    def test_session_and_package_admit_736_explicitly_not_arbitrary_versions(self):
        capture.require_identity(current.IDENTITY)
        self.assertIn(current.IDENTITY,capture.SYNC_IDENTITIES)
        self.assertIn(current.IDENTITY,capture.NATIVE_IDENTITIES)
        self.assertIn(current.IDENTITY,transport.SUPPORTED_TARGET_IDS)
        self.assertIn(current.IDENTITY,package.SUPPORTED_PRODUCTS)
        with self.assertRaises(ValueError):capture.require_identity('FM-1_737')
        self.assertNotIn('FM-1_737',transport.SUPPORTED_TARGET_IDS)

if __name__=='__main__':unittest.main()
