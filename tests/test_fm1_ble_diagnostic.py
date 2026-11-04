import unittest
import fm1_ble_diagnostic as ble
from tests.test_fm1_native_state import reply


class BleDiagnosticTests(unittest.TestCase):
    def test_audio_worst_has_same_block_partition_and_read_only_request(self):
        self.assertEqual(ble.audio_worst_request()[-3:],bytes([34,12,247]))
        flags=127|(4<<8)|(1<<16)
        got=ble.parse_audio_worst(reply(34,[1,1,52800,9600,40800,2400,123,flags,40,40]))
        self.assertEqual((got['total_us'],got['event_us'],got['dsp_us'],got['post_us']),(2200,400,1700,100))
        self.assertEqual((got['voices'],got['engine'],got['audio_half']),(4,1,123))
        self.assertTrue(got['scope_published']);self.assertTrue(got['usb_alt_and_go'])
        self.assertFalse(ble.parse_audio_worst(reply(34,[1]+[0]*9))['valid'])
        paused=ble.parse_audio_worst(reply(34,[1,1,240,0,0,240,4,32,0,0]))
        self.assertFalse(paused['dsp_rendered']);self.assertEqual(paused['post_us'],10)

    def test_audio_worst_rejects_inconsistent_ticks_flags_and_missing_record(self):
        values=[1,1,52800,9600,40800,2400,123,127|(4<<8),40,40]
        for bad in (values[:-1],values+[0],[2]+values[1:]):
            with self.assertRaises(ValueError):ble.parse_audio_worst(reply(34,bad))
        for index,value in ((1,2),(1,0),(2,0),(3,9601),(7,0),(7,1<<7),(7,7<<8),(7,1<<17),(8,-1),(9,0x100000000)):
            bad=values.copy();bad[index]=value
            with self.subTest(index=index,value=value),self.assertRaises(ValueError):ble.parse_audio_worst(reply(34,bad))

    def test_rx_observations_keep_raw_fields_and_unknown_status(self):
        self.assertEqual(ble.rx_observation_request()[-3:],bytes([34,11,247]))
        first=[20,1|(3<<25),0x85<<16,0x2200|(0x27<<16),0xc4e2|(0x8295<<16)]
        adoption=[402,1|(3<<25),0x9401|(0x85<<16),0x2200|(0x27<<16),0xc4e2|(0x8295<<16)]
        got=ble.parse_rx_observation(reply(34,[1,1,7,1,3]+first+adoption+[0]))
        self.assertEqual(got['first_find']['raw_words'],first)
        self.assertFalse(got['first_find']['good_status_type5_length34'])
        self.assertTrue(got['adoption']['good_status_type5_length34'])
        self.assertEqual(got['adoption']['lastchmap'],39)
        self.assertNotIn('channel',got['adoption'])
        self.assertEqual(ble.parse_rx_observation(reply(34,[1]+[0]*15))['first_find'],None)
        self.assertEqual(ble.parse_rx_observation(reply(34,[1,1,8,2,0]+[0]*11))['adoption'],None)

    def test_rx_observations_reject_bad_extent_roles_masks_and_reserved_bits(self):
        values=[1,1,7,1,3]+[20,3<<25,0x85<<16,0x2200,0]+[402,3<<25,1|(0x85<<16),0x2200,0]+[0]
        for bad in (values[:-1],values+[0],[2]+values[1:]):
            with self.assertRaises(ValueError):ble.parse_rx_observation(reply(34,bad))
        for index,value in ((1,2),(2,0),(3,2),(4,1),(4,4),(6,0),(6,5<<25),(6,1<<31),(15,1),(9,-1),(9,0x100000000)):
            bad=values.copy();bad[index]=value
            with self.subTest(index=index,value=value),self.assertRaises(ValueError):ble.parse_rx_observation(reply(34,bad))
        bad=values.copy();bad[4]=2
        with self.assertRaises(ValueError):ble.parse_rx_observation(reply(34,bad))

    def test_establishment_v6_handoff_audio_observations_are_bounded_and_optional(self):
        values=[6,1,4,1,2,0,1,0,0,0,0,0,0,65535,0,65535,0,62,3,110000,2,0,0,0,
                9,2,5,1,1450,1450,2,1,17,420,1430,1438,40,40,41,41,41,1000]
        self.assertEqual(len(values),42)
        got=ble.parse_establishment(reply(34,values))
        self.assertEqual(got['state7_published_us'],1430)
        self.assertEqual(got['audio_halves_state7']-got['audio_halves_begin'],1)
        self.assertEqual(got['audio_last_us_done'],1000)
        old=[5]+values[1:33]
        self.assertEqual({k:got[k] for k in ble.ESTABLISHMENT_V5_FIELDS if k!='schema'},
                         {k:v for k,v in ble.parse_establishment(reply(34,old)).items()
                          if k not in ('schema','first_event_seen','first_valid_rx_seen')})
        for bad in (values[:-1],values+[0],[7]+values[1:],[5]+values[1:]):
            with self.assertRaises(ValueError):ble.parse_establishment(reply(34,bad))
        for index in range(33,42):
            for bad_value in (-1,0x100000000):
                bad=values.copy();bad[index]=bad_value
                with self.subTest(index=index,bad=bad_value),self.assertRaises(ValueError):ble.parse_establishment(reply(34,bad))
        values[1]=0;values[2]=values[3]=0;values[33:]=[0xffffffff]*9
        got=ble.parse_establishment(reply(34,values))
        self.assertEqual(got['audio_halves_rx'],0xffffffff)

    def test_establishment_v5_transition_observations_preserve_v4_extent(self):
        values=[5,1,3,1,2,0,1,0,0,0,0,0,0,65535,0,65535,0,0,0,0,2,0,0,0,
                9,2,6,2,84,0xffffffff,3,3,11000]
        got=ble.parse_establishment(reply(34,values))
        self.assertEqual((got['interval'],got['win_size'],got['win_offset']),(9,2,6))
        self.assertEqual(got['peripheral_setup_path'],2)
        self.assertEqual(got['peripheral_rx_setup_us'],0xffffffff)
        self.assertEqual(got['zero_event_count'],3)
        self.assertFalse(got['first_event_seen'])
        for index,value in ((0,6),(24,3201),(25,9),(26,3201),(27,3),(29,0x100000000),(30,-1)):
            bad=values.copy();bad[index]=value
            with self.subTest(index=index),self.assertRaises(ValueError):ble.parse_establishment(reply(34,bad))
        for bad in (values[:-1],values+[0],[4]+values[1:], [5]+values[1:24]):
            with self.assertRaises(ValueError):ble.parse_establishment(reply(34,bad))
        values[1]=0;values[2]=values[3]=0
        self.assertEqual(ble.parse_establishment(reply(34,values))['available'],0)

    def test_establishment_read_is_strict_and_independent_of_menu_schema(self):
        self.assertEqual(ble.establishment_request()[-3:],bytes([34,10,247]))
        values=[4,1,7,2,7,1,2,1,5,4785,7,7,0,0,11000,65535,0,62,3,81000,30,3,0,0]
        result=ble.parse_establishment(reply(34,values))
        self.assertEqual((result['role'],result['setup_us'],result['close_reason']),(2,4785,62))
        self.assertTrue(result['first_event_seen']);self.assertFalse(result['first_valid_rx_seen'])
        with self.assertRaises(ValueError):ble.parse_status(reply(34,values))
        with self.assertRaises(ValueError):ble.parse_menu(reply(34,values))
        for index,value in ((0,3),(1,2),(3,3),(8,11),(10,65536),(11,65536),(13,65536),
                            (15,65536),(17,256),(18,7),(21,5),(4,0x100000000)):
            bad=values.copy();bad[index]=value
            with self.subTest(index=index),self.assertRaises(ValueError):ble.parse_establishment(reply(34,bad))
        for bad in (values[:-1],values+[0]):
            with self.assertRaises(ValueError):ble.parse_establishment(reply(34,bad))
        unavailable=[4,0]+[0]*22;unavailable[13]=unavailable[15]=65535
        got=ble.parse_establishment(reply(34,unavailable))
        self.assertEqual(got['available'],0);self.assertFalse(got['first_event_seen'])
        values[4]=0xffffffff
        self.assertEqual(ble.parse_establishment(reply(34,values))['init_hits'],0xffffffff)

    def test_menu_state_distinguishes_choice_actual_mode_and_midi_readiness(self):
        self.assertEqual(ble.menu_request()[-3:],bytes([34,9,247]))
        values=[3,1,4,0,2,2,0,1,1,0,0x1234,1,1,2,3,4,5,198,0]
        result=ble.parse_menu(reply(34,values))
        self.assertEqual(result['state'],4)  # Connecting is not MIDI Ready.
        self.assertEqual(result['peer_address'],'C6:05:04:03:02:01')
        values[2]=5;values[4]=0
        result=ble.parse_menu(reply(34,values))
        self.assertEqual((result['mode'],result['active_mode']),(0,2))
        for index,value in ((0,2),(1,2),(2,9),(3,9),(4,3),(7,9),(10,65536),(11,2),(12,256),(18,6)):
            bad=values.copy();bad[index]=value
            with self.subTest(index=index),self.assertRaises(ValueError):ble.parse_menu(reply(34,bad))
        with self.assertRaises(ValueError):ble.parse_menu(reply(34,values[:-1]))

    def test_retained_crash_evidence_available_without_radio(self):
        self.assertEqual(ble.crash_request()[-2:],bytes([36,247]))
        values=[1,1,0x43525348,1,1,0x02001234,0,0,1<<12,0x1c78000]+[0]*14
        got=ble.parse_crash(reply(36,values))
        self.assertEqual(got['pc'],0x02001234)
        self.assertEqual(got['debug_flags'],1<<12)
        for index,value in ((0,2),(1,2),(2,0),(18,256),(20,256),(22,2)):
            bad=values.copy();bad[index]=value
            with self.subTest(index=index),self.assertRaises(ValueError):ble.parse_crash(reply(36,bad))
        with self.assertRaises(ValueError):ble.parse_crash(reply(36,values[:-1]))
        empty=[1,0]+[0]*22
        self.assertFalse(ble.parse_crash(reply(36,empty))['valid'])

    def test_packets_are_bounded_and_explicit(self):
        self.assertEqual(ble.status_request()[-2:], bytes([34,247]))
        self.assertEqual(ble.peer_request(7)[-3:], bytes([34,8,247]))
        self.assertEqual(ble.action_request(2,1)[-4:], bytes([35,2,1,247]))
        for action,value in ((0,1),(1,1),(2,2),(3,7),(3,8),(4,0),(-1,0),(True,0)):
            with self.subTest(action=action,value=value),self.assertRaises(ValueError):ble.action_request(action,value)

    def test_connect_guards_address_and_kind_not_only_mutable_row(self):
        wire=ble.connect_request(7,'C6:05:04:03:02:01',True)
        self.assertEqual(wire[6:],bytes([35,3,7,1,0,1,0,2,0,3,0,4,0,5,12,6,247]))
        self.assertEqual(len(wire),23)
        for row,address,kind in ((8,'C6:05:04:03:02:01',True),(0,'C6:5:04:03:02:01',True),
                (0,'C6:05:04:03:02:GG',True),(0,'C6:05:04:03:02:01',1)):
            with self.subTest(address=address,kind=kind),self.assertRaises(ValueError):
                ble.connect_request(row,address,kind)

    def test_status_distinguishes_disabled_from_ready_and_rejects_bad_extent(self):
        values=[1]+[0]*41
        result=ble.parse_status(reply(34,values))
        self.assertFalse(result['ready']);self.assertFalse(result['enabled'])
        values[1]=29;values[32:38]=[1,2,3,4,5,198];values[38]=1
        self.assertEqual(ble.parse_status(reply(34,values))['address'],'C6:05:04:03:02:01')
        self.assertTrue(ble.parse_status(reply(34,values))['ready'])
        for index,value in ((0,2),(1,128),(5,65),(7,9),(23,9),(38,2),(41,8192)):
            bad=values.copy();bad[index]=value
            with self.subTest(index=index),self.assertRaises(ValueError):ble.parse_status(reply(34,bad))
        with self.assertRaises(ValueError):ble.parse_status(reply(34,values[:-1]))

    def test_peer_address_and_name_and_action(self):
        values=[2,0,1,1,1,2,3,4,5,198]+list(b'FMER'+bytes(13))
        peer=ble.parse_peer(reply(34,values));self.assertEqual(peer['name'],'FMER')
        self.assertEqual(peer['address'],'C6:05:04:03:02:01')
        self.assertTrue(ble.parse_action(reply(35,[3,0]))['accepted'])
        self.assertFalse(ble.parse_action(reply(35,[3,3]))['accepted'])
        values[-1]=65
        with self.assertRaises(ValueError):ble.parse_peer(reply(34,values))


if __name__ == '__main__':unittest.main()
