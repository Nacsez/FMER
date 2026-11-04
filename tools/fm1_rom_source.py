# SPDX-License-Identifier: GPL-3.0-only
"""Pinned source-built MFLR reader. No flash-write or arbitrary-command API.

Protocol: jvitkauskas/m-bootloader @ 64b74d009e6d21fe85ca60754b7c01d438214804
(MIT, Julius Vitkauskas). FMER's host code is original. Start only in freshly
entered ROM, not through a previously installed opaque vendor RAM helper.
The target helper changes the recognized ROM clock to 96 MHz; no audio-mode
power/performance claim follows. The target's write services are never exposed
by this read-only command profile.
"""
from __future__ import annotations
import hashlib
import time
import fm1_rom_protocol as rom

COMMIT = "64b74d009e6d21fe85ca60754b7c01d438214804"
RAW_BYTES = 5908
RAW_SHA256 = "7286e044586ba693d0c3bacd4a05aa44cee090dd30c085caebe0db8421000794"
# Exact ELF map: immutable .text/.rodata end here; the following eight bytes
# are timer_mhz/read_width, followed by alignment and mutable BSS.
IMMUTABLE_BYTES = 0x170C
RAM_BASE = 0x01C20000
WIRE_BYTES = 6144
FLASH_BYTES = 0x100000
BLOCK_BYTES = 512
INQUIRY = rom.INQUIRY_CDB
Error = rom.RomProtocolError


def wire_image(raw: bytes) -> bytes:
    if type(raw) is not bytes or len(raw) != RAW_BYTES or hashlib.sha256(raw).hexdigest() != RAW_SHA256:
        raise Error("Source RAM helper does not match the reviewed build")
    padded = raw.ljust(WIRE_BYTES, b"\0")
    return b"".join(rom.crc_cipher(padded[p:p+512]) for p in range(0, WIRE_BYTES, 512))


def cdb(op, args=b""):
    return (op.to_bytes(2, "big") + args).ljust(16, b"\xff")


def _range(address, length, start, stop):
    if length != 512 or address % 512 or not start <= address <= stop-512:
        raise Error("Read-only helper transfer is outside its fixed range")


def validate_transfer(command, data_out=None, data_in=0):
    if type(command) is not bytes or type(data_in) is not int or data_in < 0:
        raise Error("Invalid immutable command")
    if data_out is not None and type(data_out) is not bytes:
        raise Error("Output must be immutable bytes")
    if command == INQUIRY:
        if data_out is not None or data_in != 36:
            raise Error("Invalid INQUIRY framing")
        return "inquiry"
    if len(command) != 16:
        raise Error("Vendor CDB must be exactly 16 bytes")
    op = int.from_bytes(command[:2], "big")
    if op in (0xFB06, 0xFD07, 0xFD05):
        address, length = int.from_bytes(command[2:6], "big"), int.from_bytes(command[6:8], "big")
        _range(address, length, 0 if op == 0xFD05 else RAM_BASE,
               FLASH_BYTES if op == 0xFD05 else RAM_BASE+WIRE_BYTES)
        if op == 0xFB06:
            if (data_in or data_out is None or len(data_out) != 512 or command[8] != 0
                    or command[9:11] != rom.crc16(data_out).to_bytes(2, "little")
                    or command[11:] != b"\xff"*5):
                raise Error("Invalid fixed RAM upload framing")
            return "write_ram"
        if data_out is not None or data_in != 512 or command[8:] != b"\xff"*8:
            raise Error("Invalid bounded read framing")
        return "read_flash" if op == 0xFD05 else "read_ram"
    allowed = {
        cdb(0xFB08, RAM_BASE.to_bytes(4, "big")+b"\0\1"): "jump_ram",
        cdb(0xFC09, bytes.fromhex("00ac6900")): "chip_key",
        cdb(0xFC0A): "flash_identity",
        cdb(0xFC40): "source_identity",
        cdb(0xFC46): "source_status",
        cdb(0xFC41, bytes(4)+FLASH_BYTES.to_bytes(4, "big")): "full_flash_crc32",
    }
    if command not in allowed or data_out is not None or data_in != 16:
        raise Error("Command is not admitted by the read-only source-helper profile")
    return allowed[command]


class Reader:
    def __init__(self, execute, progress=None):
        self.execute, self.progress = execute, progress
        self.state, self.sequence = "new", 0

    def _exchange(self, command, *, data_out=None, data_in=0):
        if self.state == "failed":
            raise Error("Source-reader session failed; no further commands allowed")
        try:
            operation = validate_transfer(command, data_out, data_in)
            self.sequence += 1
            if self.progress:
                self.progress(dict(event="command_start", sequence=self.sequence, state=self.state, operation=operation))
            result = self.execute(command, data_out=data_out, data_in=data_in)
            if type(result) is not bytes or len(result) != data_in:
                raise Error("Incorrect source-helper transfer byte count")
            if self.progress:
                self.progress(dict(event="command_complete", sequence=self.sequence, state=self.state, operation=operation))
            return result
        except BaseException:
            self.state = "failed"
            raise

    def _reply(self, op, args=b""):
        value = self._exchange(cdb(op, args), data_in=16)
        if value[:2] != op.to_bytes(2, "big"):
            self.state = "failed"
            raise Error("Source-helper response opcode differs")
        return value

    def start(self, raw):
        if self.state != "new":
            raise Error("Source helper may only start once")
        wire = wire_image(raw)  # Qualification before any command.
        try:
            identity = rom.parse_inquiry(self._exchange(INQUIRY, data_in=36))
            self.state = "uploading"
            for offset in range(0, WIRE_BYTES, 512):
                block = wire[offset:offset+512]
                args = (RAM_BASE+offset).to_bytes(4, "big")+b"\x02\0\0"+rom.crc16(block).to_bytes(2, "little")
                self._exchange(cdb(0xFB06,args),data_out=block)
            self.state = "verifying_ram"
            for offset in range(0,WIRE_BYTES,512):
                args=(RAM_BASE+offset).to_bytes(4,"big")+b"\x02\0"
                if self._exchange(cdb(0xFD07,args),data_in=512) != wire[offset:offset+512]:
                    raise Error("Source-helper RAM readback differs; execution refused")
            self.state="starting"
            self._reply(0xFB08,RAM_BASE.to_bytes(4,"big")+b"\0\1")
            return self._identify(identity)
        except BaseException:
            self.state="failed"
            raise

    def _identify(self, identity):
        try:
            hello=self._reply(0xFC40)
            if hello[2:9] != b"MFLR1.2" or int.from_bytes(hello[10:14],"big") != RAM_BASE or hello[14:] != bytes((15,96)):
                raise Error("Source-helper identity, entry, capabilities or clock differs")
            key_reply=self._reply(0xFC09,bytes.fromhex("00ac6900"))
            key=int.from_bytes(rom.crc_cipher(key_reply[6:8][::-1]),"little")
            flash=self._reply(0xFC0A)
            if key != 0x980F or flash[2] != 3 or int.from_bytes(flash[4:8],"little") != 0x856014:
                raise Error("Unqualified chip key or flash device")
            if self._reply(0xFC46)[2]:
                raise Error("Source-helper initialization reported an error")
            self.state="ready"
            return dict(source_commit=COMMIT, raw_sha256=RAW_SHA256, raw_bytes=RAW_BYTES,
                        wire_bytes=WIRE_BYTES, ram_base=RAM_BASE, cpu_mhz=96,
                        chip_key=key, flash_id=0x856014, flash_bytes=FLASH_BYTES,
                        inquiry=identity, flash_write_commands_allowed=False)
        except BaseException:
            self.state="failed"
            raise

    def read_flash(self, address):
        if self.state != "ready":
            raise Error("Flash reads require an admitted source helper")
        return self._exchange(cdb(0xFD05,address.to_bytes(4,"big")+b"\x02\0"),data_in=512)

    def flash_crc32(self):
        if self.state != "ready":
            raise Error("Flash CRC requires an admitted source helper")
        return int.from_bytes(self._reply(0xFC41,bytes(4)+FLASH_BYTES.to_bytes(4,"big"))[2:6],"big")


class AttachedReader(Reader):
    """Read-only reattachment to this exact running helper; never uploads/jumps.

    The caller must bind an earlier admission receipt to the same physical ROM
    interface. RAM is independently checked before any flash read, so a stale
    receipt alone is insufficient. Mutable data/BSS are excluded deliberately.
    """
    def start(self, raw):
        if self.state != "new":
            raise Error("Source helper may only attach once")
        wire = wire_image(raw)
        try:
            identity=rom.parse_inquiry(self._exchange(INQUIRY,data_in=36))
            self.state="verifying_running_ram"
            for offset in range(0, IMMUTABLE_BYTES, 512):
                args=(RAM_BASE+offset).to_bytes(4,"big")+b"\x02\0"
                actual=self._exchange(cdb(0xFD07,args),data_in=512)
                count=min(512,IMMUTABLE_BYTES-offset)
                if actual[:count] != wire[offset:offset+count]:
                    raise Error("Running source-helper executable differs; attachment refused")
            return dict(self._identify(identity),attachment=True,immutable_ram_bytes_verified=IMMUTABLE_BYTES)
        except BaseException:
            self.state="failed"
            raise


def session_class(*, attach_only=False):
    # Keep pure parsers importable on non-Windows hosts.
    import fm1_rom_backup as backup
    class SourceSession(backup.RomSession):
        def __init__(self, api, candidate, journal, raw):
            self.source_wire = wire_image(raw)
            super().__init__(api,candidate,journal)

        def _admit_vendor_transfer(self, command, data_out, data_in):
            kind=validate_transfer(command,data_out,data_in)
            if attach_only and kind in ("write_ram","jump_ram"):
                raise Error("Attached source reader may not upload or execute RAM")
            if kind=="write_ram":
                offset=int.from_bytes(command[2:6],"big")-RAM_BASE
                if data_out != self.source_wire[offset:offset+512]:
                    raise Error("RAM upload differs from the pinned source helper")
    return SourceSession
