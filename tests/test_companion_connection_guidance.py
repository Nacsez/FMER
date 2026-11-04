import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import companion_errors


class PostWriteGuidanceTests(unittest.TestCase):
    def test_transferred_but_unverified_precedes_nested_generic_connection_errors(self):
        prefix='The firmware transfer finished, but its startup could not be confirmed over USB.'
        for detail in ('midiInAddBuffer returned MMRESULT 6',
                       'Timed out waiting for FM-1_736; [discovery:no_ports]',
                       'Multiple candidate instruments', 'Final-verification USB target changed'):
            with self.subTest(detail=detail):
                result=companion_errors.explain(prefix+' Details: '+detail)
                self.assertEqual(result['title'],'Firmware transferred; startup not yet verified')
                self.assertIn('not yet verified',result['explanation'])
                self.assertIn('without writing',result['next_step'])
                self.assertIn('Do not start another firmware installation',result['next_step'])
                self.assertNotIn(detail,result['explanation'])

    def test_unqualified_generic_errors_do_not_claim_a_completed_transfer(self):
        for message in ('midiInAddBuffer returned MMRESULT 6','Stage 2 timed out',
                        'Timed out waiting for FM-1_736; [discovery:no_ports]'):
            self.assertNotEqual(companion_errors.explain(message)['title'],
                                'Firmware transferred; startup not yet verified')

class Guidance(unittest.TestCase):
    def test_v16_layout_refusal_is_not_reported_as_a_cable_failure(self):
        result=companion_errors.explain('This FM-1 is running Original V16, which uses a different storage layout. It needs a V16 migration installer that preserves that layout; this route is not ready yet. No updater or firmware data was sent. You can still use V16 Bank Export to save instruments as DX7 files.')
        self.assertIn('different installation route',result['title'])
        self.assertIn('No updater or firmware was sent',result['explanation'])
        self.assertIn('Bank Export',result['next_step'])
        self.assertNotIn('reconnect',result['next_step'])

    def test_discovery_distinguishes_device_from_patches(self):
        for reason, title in [('no_ports','connection not found'),('unrecognized_ports','connection not found'),('incomplete_pair','Only one'),('identity_timeout','no usable firmware reply')]:
            with self.subTest(reason=reason):
                result=companion_errors.explain(f'Timed out waiting for None; [discovery:{reason}]; no automatic reset or rollback sent')
                self.assertIn(title,result['title'])
                self.assertIn('operation record',result['next_step'])
        legacy=companion_errors.explain('Timed out waiting for None; no automatic reset or rollback sent')
        self.assertIn('physical unit',legacy['explanation'])
        self.assertIn('PC/NORMAL',legacy['next_step'])

    def test_transition_failure_never_claims_no_write_or_recommends_blind_reset(self):
        for expected in ('ota-FM-1_935','FM-1_735'):
            result=companion_errors.explain(f'Timed out waiting for {expected}; [discovery:no_ports]; no automatic reset or rollback sent')
            self.assertIn('Keep the unit powered on',result['next_step'])
            self.assertNotIn('application was not written',result['explanation'])
            self.assertNotIn('power the unit off',result['next_step'])

    def test_multiple_devices_explain_one_at_a_time(self):
        result=companion_errors.explain('Multiple candidate instruments; refusing ambiguous updater connection')
        self.assertIn('More than one',result['title'])
        self.assertIn('each unit separately',result['next_step'])

    def test_busy_input_and_output_have_actionable_guidance(self):
        for operation in ('midiInOpen','midiOutOpen'):
            result=companion_errors.explain(operation+' returned MMRESULT 7')
            self.assertEqual(result['title'],'The MIDI port is already in use')
            self.assertIn('Ableton',result['next_step'])
        self.assertNotEqual(companion_errors.explain('midiInOpen returned MMRESULT 2')['title'],'The MIDI port is already in use')
