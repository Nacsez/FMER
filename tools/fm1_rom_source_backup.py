# SPDX-License-Identifier: GPL-3.0-only
"""Source-helper two-pass raw backup; no reset, MIDI or flash-write entry point."""
from __future__ import annotations
import binascii
import hashlib
import os
import fm1_rom_source as source
import fm1_rom_backup as backup


def perform(api, raw, journal, *, expected_location_sha256, expected_rom_sha256=None, attach_only=False):
    if type(attach_only) is not bool:
        raise backup.BackupError("Source-reader attachment choice must be explicit bool")
    source.wire_image(raw)
    candidate = backup.select_candidate(api.enumerate())
    if candidate.public()["location_sha256"] != expected_location_sha256:
        raise backup.BackupError("Source-reader device is not at the reviewed physical location")
    journal.record("source_backup_intent", candidate=candidate.public(),
                   source_commit=source.COMMIT, helper_sha256=source.RAW_SHA256,
                   flash_write_commands_allowed=False, attach_only=attach_only)
    def progress(row):
        row=dict(row)
        name=row.pop("event")
        row["protocol_sequence"]=row.pop("sequence")
        journal.record("source_"+name,**row)
    dumps=[]
    with source.session_class(attach_only=attach_only)(api,candidate,journal,raw) as session:
        reader=(source.AttachedReader if attach_only else source.Reader)(session.execute,progress)
        helper=reader.start(raw)
        journal.record("source_helper_admitted",**helper)
        before_crc=reader.flash_crc32()
        for index in (1,2):
            name=f"flash-pass-{index}.bin"
            target=journal.directory/name
            digest=hashlib.sha256()
            crc=0
            with target.open("xb") as stream:
                for address in range(0,source.FLASH_BYTES,512):
                    block=reader.read_flash(address)
                    stream.write(block);digest.update(block);crc=binascii.crc32(block,crc)
                    if address%65536==0:
                        journal.record("source_backup_progress",pass_number=index,
                                       completed=address+512,total=source.FLASH_BYTES)
                stream.flush();os.fsync(stream.fileno())
            after_crc=reader.flash_crc32()
            if crc != before_crc or crc != after_crc:
                raise backup.BackupError("Host and source-helper whole-flash CRC32 differ")
            value=digest.hexdigest()
            if expected_rom_sha256 is not None and value != expected_rom_sha256:
                raise backup.BackupError("Source-reader output differs from its qualification reference")
            dumps.append(dict(file=name,bytes=source.FLASH_BYTES,sha256=value,crc32=crc))
            journal.record("source_backup_pass_verified",pass_number=index,**dumps[-1])
        if dumps[0]["sha256"] != dumps[1]["sha256"]:
            raise backup.BackupError("Source-helper full backup passes differ")
    result=dict(status="verified_source_double_dump",candidate=candidate.public(),helper=helper,
                dumps=dumps,rom_sha256=dumps[0]["sha256"],flash_write_commands_sent=False,
                source_profile="MFLR1.2 fixed reader",clock_context="ROM helper reports96MHz; unrelated to audio/runtime power qualification")
    journal.record("source_backup_verified",**result)
    return result
