# SPDX-License-Identifier: GPL-3.0-only
"""Exact-plan ROM migration writer. No generic write CLI or automatic retry.

Every mutation is derived from an immutable, independently revalidated plan.
The complete preimage is read on the same handle before arming any write; the
device is left in ROM for an explicit cold restart after full final verification.
This module does not qualify an image or authorize a physical operation itself.
"""
from __future__ import annotations
from dataclasses import dataclass
import hashlib
import zlib
import fm1_rom_backup as backup
import fm1_rom_source as source
import fm1_v16_migration_plan as planner

def verify_execution_plan(plan):
    if type(plan) is planner.MigrationPlan:return planner.verify_plan(plan)
    import fm1_v16_source_profile as profile
    if type(plan) is profile.GenericMigrationPlan:return profile.verify_plan(plan)
    # Preserve refusal at the original boundary; no duck-typed write plans.
    return planner.verify_plan(plan)


@dataclass(frozen=True)
class Mutation:
    operation:str
    address:int
    command:bytes
    payload:bytes|None
    data_in:int

def erase(address):
    return Mutation('erase_sector',address,source.cdb(0xFB01,address.to_bytes(4,'big')),None,16)

def program(address,data):
    if type(data) is not bytes or not 1<=len(data)<=256 or address//256!=(address+len(data)-1)//256:
        raise source.Error('Program must be immutable and fit one NOR page')
    args=address.to_bytes(4,'big')+len(data).to_bytes(2,'big')+b'\0'+source.rom.crc16(data).to_bytes(2,'little')
    return Mutation('program_page',address,source.cdb(0xFB04,args),data,0)

def chunks(start,data):
    offset=0
    while offset<len(data):
        count=min(256-(start+offset)%256,len(data)-offset)
        yield program(start+offset,data[offset:offset+count])
        offset+=count

def mutations(plan):
    verify_execution_plan(plan)
    result=[]
    for sector in plan.sectors:
        if sector.before!=b'\xff'*4096:
            result.append(erase(sector.address))
        if sector.after==b'\xff'*4096:continue
        if sector.address==planner.APP_BEGIN and sector.purpose=='commit_application_header':
            if sector.before!=b'\xff'*4096 or sector.after[:2]==b'\xff\xff':
                raise source.Error('Header publication requires erased preimage and non-erased checksum')
            result.extend(chunks(sector.address+2,sector.after[2:]))
            result.append(program(sector.address,sector.after[:2]))
        else:result.extend(chunks(sector.address,sector.after))
    return tuple(result)

def session_class():
    base=source.session_class(attach_only=True)
    class PlanSession(base):
        def __init__(self,api,candidate,journal,raw,plan):
            self.plan=plan
            self.mutations=mutations(plan)
            self.next_mutation=0
            self.write_ready=False
            super().__init__(api,candidate,journal,raw)

        def arm(self,current):
            verify_execution_plan(self.plan)
            if self.failed or self.write_ready or type(current) is not bytes or current!=self.plan.before:
                raise source.Error('Exact current full preimage required before arming writes')
            self.write_ready=True

        def _admit_vendor_transfer(self,command,data_out,data_in):
            if command[:2] not in (b'\xfb\x01',b'\xfb\x04'):
                return super()._admit_vendor_transfer(command,data_out,data_in)
            if not self.write_ready or self.next_mutation>=len(self.mutations):
                raise source.Error('Write before verified preimage or after completed plan')
            expected=self.mutations[self.next_mutation]
            if (command,data_out,data_in)!=(expected.command,expected.payload,expected.data_in):
                raise source.Error('Mutation differs from the next exact plan operation')
            # Advance before I/O: any error poisons RomSession; this operation
            # cannot be silently replayed after a partial USB/NOR operation.
            self.next_mutation+=1
    return PlanSession

def _full_read(reader,journal,event):
    image=bytearray()
    for address in range(0,source.FLASH_BYTES,512):
        image.extend(reader.read_flash(address))
        if address%65536==0:
            journal.record(event,completed=len(image),total=source.FLASH_BYTES)
    value=bytes(image)
    if zlib.crc32(value)&0xffffffff!=reader.flash_crc32():
        raise source.Error('Complete host and helper flash CRC32 differ')
    return value

def _sector_read(reader,address):
    return b''.join(reader.read_flash(address+p) for p in range(0,4096,512))

def perform(api,raw,journal,plan,*,expected_candidate):
    """One reviewed transaction; caller must preserve report even on failure."""
    manifest=verify_execution_plan(plan)
    source.wire_image(raw)
    candidate=backup.select_candidate(api.enumerate())
    if candidate.public()!=expected_candidate:
        raise backup.BackupError('Migration target differs from reviewed source-reader receipt')
    journal.record('migration_plan_reviewed',manifest=manifest,automatic_retry=False)
    with session_class()(api,candidate,journal,raw,plan) as session:
        reader=source.AttachedReader(session.execute)
        helper=reader.start(raw)
        journal.record('migration_source_helper_admitted',helper=helper)
        current=_full_read(reader,journal,'migration_preimage_progress')
        if current!=plan.before:
            raise source.Error('Live full flash changed since backup; nothing erased')
        # Journal.record is durable before arm; no failed log may permit writes.
        journal.record('migration_preimage_verified',sha256=hashlib.sha256(current).hexdigest())
        session.arm(current)

        def send(operation):
            journal.record('migration_mutation_intent',index=session.next_mutation,
                           operation=operation.operation,address=operation.address,
                           bytes=len(operation.payload) if operation.payload is not None else 4096,
                           payload_sha256=hashlib.sha256(operation.payload).hexdigest() if operation.payload is not None else None)
            answer=session.execute(operation.command,data_out=operation.payload,data_in=operation.data_in)
            if operation.data_in and (len(answer)!=16 or answer[:2]!=operation.command[:2]):
                raise source.Error('Erase response differs; no retry')
            if reader._reply(0xFC46)[2]:
                raise source.Error('Source helper reported a NOR error; no retry')
            journal.record('migration_mutation_complete',index=session.next_mutation-1,
                           operation=operation.operation,address=operation.address)

        for index,sector in enumerate(plan.sectors):
            if _sector_read(reader,sector.address)!=sector.before:
                raise source.Error('Sequential sector preimage changed; stop before mutation')
            if sector.before!=b'\xff'*4096:
                send(erase(sector.address))
                if _sector_read(reader,sector.address)!=b'\xff'*4096:
                    raise source.Error('Erase verification failed; no programming attempted')
            if sector.after!=b'\xff'*4096:
                publishing=sector.address==planner.APP_BEGIN and sector.purpose=='commit_application_header'
                start=2 if publishing else 0
                for operation in chunks(sector.address+start,sector.after[start:]):send(operation)
                if publishing:
                    expected=b'\xff\xff'+sector.after[2:]
                    if _sector_read(reader,sector.address)!=expected:
                        raise source.Error('Header body differs; checksum publication refused')
                    journal.record('migration_header_body_verified',address=sector.address,
                                   checksum_bytes_still_erased=True)
                    send(program(sector.address,sector.after[:2]))
            if _sector_read(reader,sector.address)!=sector.after:
                raise source.Error('Sector readback differs; stop without retry or restart')
            journal.record('migration_sector_verified',step=index+1,total=len(plan.sectors),
                           address=sector.address,purpose=sector.purpose,
                           sha256=hashlib.sha256(sector.after).hexdigest())
        final=_full_read(reader,journal,'migration_final_progress')
        if final!=plan.after or session.next_mutation!=len(session.mutations):
            raise source.Error('Complete final image or operation count differs')
        result=dict(status='verified_rom_migration_restart_required',
                    before_sha256=hashlib.sha256(plan.before).hexdigest(),
                    after_sha256=hashlib.sha256(final).hexdigest(),package_sha256=hashlib.sha256(plan.package_bytes).hexdigest(),
                    mutations=session.next_mutation,sector_steps=len(plan.sectors),
                    source_helper=dict(helper,flash_write_commands_allowed=True,
                                       write_scope='Only the exact reviewed immutable mutation sequence after complete live preimage verification'),
                    automatic_retry=False,cold_restart_required=True,
                    fmer_startup_verified=False,interrupted_write_recovery_physically_tested=False)
        journal.record('migration_final_verified',**result)
        return result
