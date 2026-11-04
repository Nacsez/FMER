# SPDX-License-Identifier: GPL-3.0-only
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import fm1_usb_recovery_diagnosis as diagnosis

class MetadataOnly:
    def __init__(self,result=None,error=None):self.result=result;self.error=error;self.enumerations=0
    def enumerate(self):
        self.enumerations+=1
        if self.error:raise self.error
        return self.result
    def open(self,*args):raise AssertionError('Inspection must never open device handles')
    def ioctl(self,*args):raise AssertionError('Inspection must never send device commands')

class DiagnosisTests(unittest.TestCase):
    def inspect(self,ports=None,rom=None,**kwargs):
        midi=MetadataOnly(ports or {'inputs':[],'outputs':[]});disk=MetadataOnly(rom or [])
        result=diagnosis.inspect(midi_api=midi,disk_api=disk,annotator=lambda api,rows:rows,platform='nt',**kwargs)
        self.assertFalse(result['hardware_commands_sent']);self.assertFalse(result['flash_writes'])
        self.assertEqual(result['allowed_actions'],[])
        self.assertEqual((midi.enumerations,disk.enumerations),(1,1))
        return result
    def test_blank_unit_without_prior_record_gets_readonly_rom_diagnosis(self):
        unit=SimpleNamespace(public=lambda:{'location_paths':['PCIROOT(0)#USB(10)'],'path_sha256':'a'*64})
        result=self.inspect(rom=[unit]);self.assertEqual(result['usb_state'],'rom_interface_detected')
        self.assertIn('diagnosis only',result['next_step']);self.assertFalse(result['automatic_repair'])
    def test_normal_pair_does_not_send_identity_or_claim_v16(self):
        row={'name':'FM-1','id':0,'interface_sha256':'a'*64}
        result=self.inspect({'inputs':[row],'outputs':[row]})
        self.assertEqual(result['usb_state'],'midi_interface_detected')
        self.assertNotIn('identity',result)
    def test_other_midi_devices_are_not_mistaken_for_an_fm1(self):
        result=self.inspect({'inputs':[{'name':'Other synthesizer','id':0}],'outputs':[]})
        self.assertEqual(result['usb_state'],'not_detected')
    def test_ambiguous_and_incomplete_interfaces_never_select_a_unit(self):
        row={'name':'FMER','id':0,'interface_sha256':'a'*64}
        result=self.inspect({'inputs':[row],'outputs':[]});self.assertEqual(result['usb_state'],'midi_interface_incomplete')
        unit=SimpleNamespace(public=lambda:{'path_sha256':'b'*64})
        result=self.inspect({'inputs':[row],'outputs':[row]},[unit]);self.assertEqual(result['usb_state'],'multiple_interfaces')
    def test_metadata_failure_is_not_reported_as_a_bricked_unit(self):
        api=MetadataOnly(error=OSError('enumeration unavailable'))
        result=diagnosis.inspect(midi_api=api,disk_api=api,platform='nt')
        self.assertEqual(result['usb_state'],'inspection_incomplete');self.assertEqual(len(result['inspection_errors']),2)
    def test_other_platform_never_constructs_windows_transport(self):
        result=diagnosis.inspect(platform='posix')
        self.assertEqual(result['usb_state'],'unsupported_platform')

if __name__=='__main__':unittest.main()
