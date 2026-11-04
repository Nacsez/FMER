# SPDX-License-Identifier: GPL-3.0-only
import hashlib
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import fm1_rom_source as source
import fm1_rom_protocol as legacy


class FakeROM:
    def __init__(self, corrupt=False, wrong_clock=False):
        self.blocks={}
        self.calls=[]
        self.corrupt=corrupt
        self.wrong_clock=wrong_clock

    def execute(self, command, *, data_out=None, data_in=0):
        source.validate_transfer(command,data_out,data_in)
        self.calls.append(command)
        if command==source.INQUIRY:
            return bytes.fromhex('0080020220000000574c38322020202055424f4f54312e303020202020202020312e3030')
        op=int.from_bytes(command[:2],'big')
        address=int.from_bytes(command[2:6],'big')
        if op==0xFB06:
            self.blocks[address]=data_out
            return b''
        if op==0xFD07:
            block=self.blocks[address]
            return bytes([block[0]^1])+block[1:] if self.corrupt else block
        if op==0xFD05:return bytes([address//512%256])*512
        answer=bytearray(command[:2]+bytes(14))
        if op==0xFC40:
            answer[2:9]=b'MFLR1.2'
            answer[10:14]=source.RAM_BASE.to_bytes(4,'big')
            answer[14:]=bytes((15,0 if self.wrong_clock else 96))
        if op==0xFC09:answer[6:8]=legacy.crc_cipher((0x980F).to_bytes(2,'little'))[::-1]
        if op==0xFC0A:
            answer[2]=3;answer[4:8]=(0x856014).to_bytes(4,'little')
        if op==0xFC41:answer[2:6]=(0x12345678).to_bytes(4,'big')
        return bytes(answer)


class SourceReaderTests(unittest.TestCase):
    def fixture(self, **kwargs):
        raw=bytes((i*37)%256 for i in range(source.RAW_BYTES))
        pin=patch.object(source,'RAW_SHA256',hashlib.sha256(raw).hexdigest())
        pin.start();self.addCleanup(pin.stop)
        fake=FakeROM(**kwargs)
        return raw,fake,source.Reader(fake.execute)

    def test_lifecycle_verifies_all_ram_before_jump(self):
        raw,fake,reader=self.fixture()
        info=reader.start(raw)
        ops=[int.from_bytes(c[:2],'big') for c in fake.calls]
        self.assertEqual(ops[1:13],[0xFB06]*12)
        self.assertEqual(ops[13:25],[0xFD07]*12)
        self.assertEqual(ops[25],0xFB08)
        self.assertEqual(info['cpu_mhz'],96)
        self.assertEqual(reader.read_flash(0),bytes(512))
        self.assertEqual(reader.flash_crc32(),0x12345678)
        with self.assertRaises(source.Error):reader.start(raw)

    def test_changed_source_sends_nothing(self):
        raw,fake,reader=self.fixture()
        with self.assertRaises(source.Error):reader.start(bytes(len(raw)))
        self.assertEqual(fake.calls,[])

    def test_corrupt_ram_prevents_jump_and_poisons_session(self):
        raw,fake,reader=self.fixture(corrupt=True)
        with self.assertRaises(source.Error):reader.start(raw)
        self.assertNotIn(0xFB08,[int.from_bytes(c[:2],'big') for c in fake.calls])
        before=len(fake.calls)
        with self.assertRaises(source.Error):reader.read_flash(0)
        self.assertEqual(len(fake.calls),before)

    def test_unqualified_clock_prevents_flash_access(self):
        raw,fake,reader=self.fixture(wrong_clock=True)
        with self.assertRaises(source.Error):reader.start(raw)
        self.assertNotIn(0xFD05,[int.from_bytes(c[:2],'big') for c in fake.calls])

    def test_flash_writes_other_ram_and_unbounded_commands_refused(self):
        for op in (0xFB00,0xFB01,0xFB02,0xFB04,0xFC12,0xFC43,0xFC44,0xFC45):
            with self.subTest(op=op),self.assertRaises(source.Error):
                source.validate_transfer(source.cdb(op),data_in=16)
        for address in (0x1C02000,source.RAM_BASE-512,source.RAM_BASE+source.WIRE_BYTES):
            with self.assertRaises(source.Error):
                source.validate_transfer(source.cdb(0xFD07,address.to_bytes(4,'big')+b'\x02\0'),data_in=512)
        with self.assertRaises(source.Error):
            source.validate_transfer(source.cdb(0xFD05,(0x100000).to_bytes(4,'big')+b'\x02\0'),data_in=512)
        with self.assertRaises(source.Error):
            legacy.validate_transfer(source.cdb(0xFD07,source.RAM_BASE.to_bytes(4,'big')+b'\x02\0'),data_in=512)

    def test_os_session_rejects_wrong_ram_payload_before_ioctl(self):
        raw,fake,reader=self.fixture()
        session=source.session_class()(None,None,None,raw)
        wire=source.wire_image(raw)
        changed=bytes([wire[0]^1])+wire[1:512]
        command=source.cdb(0xFB06,source.RAM_BASE.to_bytes(4,'big')+b'\x02\0\0'+legacy.crc16(changed).to_bytes(2,'little'))
        with self.assertRaises(source.Error):session._admit_vendor_transfer(command,changed,0)

    def test_exact_local_compiled_helper_pin(self):
        path=Path(__file__).resolve().parents[1]/'artifacts/v16-migration-20261103/mboot-target-r2/loader.bin'
        if not path.exists():self.skipTest('Private candidate build not present')
        self.assertEqual(len(source.wire_image(path.read_bytes())),source.WIRE_BYTES)

    def test_attach_checks_running_code_without_upload_or_jump(self):
        raw,fake,_=self.fixture()
        wire=source.wire_image(raw)
        fake.blocks={source.RAM_BASE+p:wire[p:p+512] for p in range(0,len(wire),512)}
        # The ELF's mutable data and BSS may change, but no executable byte may.
        p=source.RAM_BASE+5632
        fake.blocks[p]=fake.blocks[p][:source.IMMUTABLE_BYTES-5632]+bytes(6144-source.IMMUTABLE_BYTES)
        reader=source.AttachedReader(fake.execute)
        self.assertTrue(reader.start(raw)['attachment'])
        ops=[int.from_bytes(c[:2],'big') for c in fake.calls]
        self.assertNotIn(0xFB06,ops);self.assertNotIn(0xFB08,ops)
        self.assertEqual(ops.count(0xFD07),12)

    def test_attach_wrong_code_poisoned_before_identity_and_flash(self):
        raw,fake,_=self.fixture(corrupt=True)
        wire=source.wire_image(raw)
        fake.blocks={source.RAM_BASE+p:wire[p:p+512] for p in range(0,len(wire),512)}
        reader=source.AttachedReader(fake.execute)
        with self.assertRaises(source.Error):reader.start(raw)
        self.assertEqual(reader.state,'failed')
        self.assertNotIn(0xFC40,[int.from_bytes(c[:2],'big') for c in fake.calls])
        self.assertNotIn(0xFD05,[int.from_bytes(c[:2],'big') for c in fake.calls])

    def test_attached_os_profile_forbids_upload_and_jump(self):
        raw,_,_=self.fixture()
        session=source.session_class(attach_only=True)(None,None,None,raw)
        wire=source.wire_image(raw)
        command=source.cdb(0xFB06,source.RAM_BASE.to_bytes(4,'big')+b'\x02\0\0'+legacy.crc16(wire[:512]).to_bytes(2,'little'))
        with self.assertRaises(source.Error):session._admit_vendor_transfer(command,wire[:512],0)
        with self.assertRaises(source.Error):session._admit_vendor_transfer(source.cdb(0xFB08,source.RAM_BASE.to_bytes(4,'big')+b'\0\1'),None,16)


if __name__=='__main__':unittest.main()
