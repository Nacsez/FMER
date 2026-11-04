# SPDX-License-Identifier: GPL-3.0-only
"""Pure, exact-build V16 -> FMER736r2 bench migration plan. No device access.

This is not admission to the MIDI updater. It deliberately does not stage935 in
V16 VM. A separately reviewed ROM writer may consume a verified plan only after
an exact-device double backup, explicit review and same-handle preimage check.
Current pins describe one Amethyst backup and one candidate, not all V16 units.

Boot [0,4000), gap [93000,97000), and tail [E0000,100000) are preserved exactly.
The application [4000,93000) uses the target's reviewed encrypted image. Sector
4000 is erased and verified first, then published last: bytes4002..4FFF are
written and verified before the two encoded header-CRC bytes4000..4001. Native
journal [97000,E0000) is cleared only by an explicit
initialize_fmer_journal=True decision; V16 patches/patterns remain recoverable
from the full backup, not converted to FMER projects by this operation.

This is NOT an atomic update. V16 SPL validates this32-byte header, not the full
XIP application, so retaining its old valid header during writes is unsafe.
Invalid header CRC makes SPL request ROM USB and reset; acceptance by ROM and
arbitrary interrupted-NOR behavior require separate physical qualification.
"""
from __future__ import annotations
from dataclasses import dataclass,field
import hashlib
import struct
import fm1_package as package

FLASH_BYTES=0x100000
SECTOR_BYTES=0x1000
APP_BEGIN,APP_END=0x4000,0x93000
JOURNAL_BEGIN,JOURNAL_END=0x97000,0xE0000
BACKUP_SHA256='9365a923a76f47e1668af4146ac4a1b63949dd2ab75fa087c16b2728284c5c72'
PACKAGE_SHA256='bcaff26a5fc109f4db6ad7440870ffe58681878ac163fbb30cf59a63e56a9ab0'
TARGET_FLASH_SHA256='f0f01102126fd58c336c6081bfdb52ca1b484498f2aca5588add9a2514b8dc35'
V16_BOOT_SHA256='8f5228c2d6ea2068838ef4916f946bea877d14b07e6cfca49e41957f4c7b234f'
CFG_TOOL_SHA256='276579954f076886a6a7694f65dc71c034a63a2c204b76749065c0ac7b010d1b'
PROTECTED=((0,APP_BEGIN),(APP_END,JOURNAL_BEGIN),(JOURNAL_END,FLASH_BYTES))
sha=lambda raw:hashlib.sha256(raw).hexdigest()

class MigrationPlanError(ValueError):pass
def require(value,message):
    if not value:raise MigrationPlanError(message)
def _bytes(value,length,label):
    require(type(value) is bytes and len(value)==length,label+' must be immutable bytes with exact extent')
def _name(header):return header[7].split(b'\0',1)[0]
def _decoded(flash):
    result=bytearray(flash[APP_BEGIN:]);package.sfc(result,0,len(result),0,package.KEY);return bytes(result)
def application_header_valid(raw):
    """Validate the exact32-byte root field checked by V16 SPL."""
    _bytes(raw,32,'Encoded app header')
    decoded=bytearray(raw);package.sfc(decoded,0,32,0,package.KEY)
    return package.crc16(decoded[2:])==struct.unpack_from('<H',decoded)[0]
def _cfg_tool(area,expected_offset):
    header=package.jlfs_header(area[64:96]);start,size=header[2],header[3]
    require(_name(header)==b'cfg_tool.bin' and start==expected_offset and size==383,'Unreviewed configuration placement')
    data=area[start:start+size]
    require(len(data)==size and package.crc16(data)==header[1] and sha(data)==CFG_TOOL_SHA256,'Configuration bytes/CRC differ from reviewed source')
    return data

def active_update_records(flash):
    """Conservative 256-byte scan, broader than verified4KiB SPL geometry."""
    _bytes(flash,FLASH_BYTES,'Full flash')
    result=[]
    for at in range(0x1000,0xff000,256):
        record=flash[at:at+80];crc=struct.unpack_from('<H',record)[0]
        if crc and struct.unpack_from('<H',record,6)[0]==0x5441 and crc==package.crc16(record[2:]):result.append(at)
    return tuple(result)

@dataclass(frozen=True)
class Sector:
    address:int
    before:bytes=field(repr=False)
    after:bytes=field(repr=False)
    purpose:str
    @property
    def erase_required(self):
        return self.purpose!='commit_application_header'
    @property
    def programming_ranges(self):
        """Absolute address/length; writer splits at NOR page boundaries.

        Commit requires a complete body readback before the final2-byte range.
        No address-keyed coalescing:4000 deliberately appears twice in a plan.
        """
        if self.after==b'\xff'*SECTOR_BYTES:return ()
        if self.purpose=='commit_application_header':return ((APP_BEGIN+2,SECTOR_BYTES-2),(APP_BEGIN,2))
        return ((self.address,SECTOR_BYTES),)
    def receipt(self):
        return dict(address=self.address,bytes=SECTOR_BYTES,purpose=self.purpose,
                    before_sha256=sha(self.before),after_sha256=sha(self.after),
                    after_crc32=__import__('zlib').crc32(self.after)&0xffffffff,
                    erase_required=self.erase_required,program_required=bool(self.programming_ranges),
                    programming_ranges=[dict(address=a,bytes=n) for a,n in self.programming_ranges],
                    verify_body_before_crc_publish=self.purpose=='commit_application_header')

def _sectors(before,after,initialize):
    """Deterministic differential plan; checks every unchanged protected byte."""
    _bytes(before,FLASH_BYTES,'Before');_bytes(after,FLASH_BYTES,'After')
    require(type(initialize) is bool,'Initialization choice must be explicit bool')
    for lo,hi in PROTECTED:require(before[lo:hi]==after[lo:hi],'Protected flash interval changed')
    if not initialize:require(before[JOURNAL_BEGIN:JOURNAL_END]==after[JOURNAL_BEGIN:JOURNAL_END],'Implicit journal conversion forbidden')
    else:require(after[JOURNAL_BEGIN:JOURNAL_END]==b'\xff'*(JOURNAL_END-JOURNAL_BEGIN),'New journal must be entirely erased')
    require(before[APP_BEGIN:APP_BEGIN+SECTOR_BYTES]!=after[APP_BEGIN:APP_BEGIN+SECTOR_BYTES],'Application header sector must differ')
    erased=b'\xff'*SECTOR_BYTES
    rows=[Sector(APP_BEGIN,before[APP_BEGIN:APP_BEGIN+SECTOR_BYTES],erased,'invalidate_application_header')]
    order=list(range(APP_BEGIN+SECTOR_BYTES,APP_END,SECTOR_BYTES))
    if initialize:order.extend(range(JOURNAL_BEGIN,JOURNAL_END,SECTOR_BYTES))
    order.append(APP_BEGIN)
    for at in order:
        old,new=erased if at==APP_BEGIN else before[at:at+SECTOR_BYTES],after[at:at+SECTOR_BYTES]
        if old!=new:rows.append(Sector(at,old,new,'commit_application_header' if at==APP_BEGIN else 'initialize_native_journal' if at>=JOURNAL_BEGIN else 'application'))
    require(bool(rows) and rows[-1].address==APP_BEGIN,'Application header must differ and be committed last')
    return tuple(rows)

@dataclass(frozen=True)
class MigrationPlan:
    before:bytes=field(repr=False)
    after:bytes=field(repr=False)
    package_bytes:bytes=field(repr=False)
    initialize_fmer_journal:bool
    sectors:tuple[Sector,...]
    journal_nonblank_sectors:tuple[int,...]
    @property
    def ready_for_reviewed_bench(self):
        return self.initialize_fmer_journal or not self.journal_nonblank_sectors
    def manifest(self):
        return dict(schema=2,kind='FMER-V16-ROM-MIGRATION-PLAN',source_identity='FM-1_016',target_identity='FM-1_736',
                    before_sha256=sha(self.before),after_sha256=sha(self.after),package_sha256=sha(self.package_bytes),
                    initialize_fmer_journal=self.initialize_fmer_journal,ready_for_reviewed_bench=self.ready_for_reviewed_bench,
                    public_installable=False,hardware_qualified=False,atomic=False,source_spl_record_alignment_bytes=4096,
                    protected_intervals=[dict(start=a,end=b,sha256=sha(self.before[a:b])) for a,b in PROTECTED],
                    v16_cfg_tool=dict(physical_address=0x960e8,target_physical_address=0x91e3c,bytes=383,sha256=CFG_TOOL_SHA256,byte_equal=True,original_preserved=True),
                    target_configuration='Uses reviewed package public V15 cfg/EQ data at0x91FBB..0x92B34; V16 has no equivalent EQ file. Source0x92000 is application code, not identified unit calibration.',
                    journal_nonblank_sectors=list(self.journal_nonblank_sectors),sectors=[s.receipt() for s in self.sectors],
                    sector_count=len(self.sectors),last_sector_address=self.sectors[-1].address,
                    unique_sector_count=len({s.address for s in self.sectors}),
                    commit_protocol='Erase4000 and verifyFF first; allothersectors next; write/verify4002..4FFF; publish encodedCRC4000..4001 last; verifysector andfullimage.',
                    static_recovery=dict(header_crc_check='1C03248..1C03274',failure_clears_mapping='1C04DAA..1C04DB0',zero_mapping_fallback='1C05002 ->1C05300',rom_request_reset='1C05300..1C0530A ->1C047AE',xip_entry_without_payload_crc='1C05254 ->1C0529E ->1C052F2',physical_rom_fallback_qualified=False),
                    recovery='Full exact-unit V16 backup retained; V16 instruments/projects are not converted. Invalidheader requestsROMUSB; interrupted-NOR/ROM recovery is not physically qualified. Cold restart required after verification to clear retained RAM update requests.',
                    requirements=['Explicit migration/initialization review','Exact physical unit and reviewed ROM writer','Complete fresh preimage check before first erase','No coalescing duplicate4000 steps; honor sequential preimages','Verify erased4000 before anyotherwrite','Verify full4002..4FFF body before final2-byte CRC publication','Read back every sector and full final image before restart','No hidden resume/retry; partial plan requires separate reviewed preimage','Owner cold restart; no invented warm-reset path'])

def plan_migration(first,second,target_package,*,initialize_fmer_journal=False):
    """Validate pinned inputs and return a no-I/O immutable migration plan."""
    _bytes(first,FLASH_BYTES,'First backup');_bytes(second,FLASH_BYTES,'Second backup')
    require(first==second and sha(first)==BACKUP_SHA256,'Exact reviewed Amethyst double backup required')
    require(type(initialize_fmer_journal) is bool,'Initialization choice must be explicit bool')
    require(type(target_package) is bytes and sha(target_package)==PACKAGE_SHA256,'Exact reviewed target package required')
    require(sha(first[:APP_BEGIN])==V16_BOOT_SHA256,'V16 boot differs')
    boot_header=bytearray(first[:32]);package.enc(boot_header,0,32,0xffff)
    require(package.crc16(boot_header[2:])==struct.unpack_from('<H',boot_header)[0] and boot_header[13]==16,'Unreviewed SPL header CRC or record alignment')
    require(not active_update_records(first),'Active SPL update record requires separate review; never clear it speculatively')
    product,_,files=package.decode_package(target_package,compatible_identity=True)
    flash=files['flash.bin']['payload']
    _bytes(flash,APP_END,'Target flash image')
    require(product=='FM-1_736' and sha(flash)==TARGET_FLASH_SHA256,'Target product/image differs')
    old,new=_decoded(first),_decoded(flash)
    require(application_header_valid(first[APP_BEGIN:APP_BEGIN+32]) and application_header_valid(flash[APP_BEGIN:APP_BEGIN+32]),'Invalid source/target SPL app header')
    require(not application_header_valid(b'\xff'*32),'Erased header must not be bootable')
    require(flash[APP_BEGIN:APP_BEGIN+2]!=b'\xff\xff','CRC publication bytes must differ from erasedstate')
    require(_cfg_tool(old,0x920e8)==_cfg_tool(new,0x8de3c),'Source/target configuration differs')
    # Validate target application/header CRCs despite the external exact hash.
    root=package.jlfs_header(new[:32]);app=package.jlfs_header(new[32:64])
    require(_name(root)==b'app_area_head' and root[2]==0x02000120 and root[3]==0x8dfbb,'Unexpected target root')
    require(_name(app)==b'app.bin' and app[2]==0x120 and app[3]==0x8dd1c,'Unexpected target app extent')
    require(package.crc16(new[32:root[3]])==root[1] and package.crc16(new[app[2]:app[2]+app[3]])==app[1],'Target nested application CRC mismatch')
    require(b'eq_cfg_hw.bin' not in old,'Unexpected source EQ file requires a preservation review')
    after=bytearray(first);after[APP_BEGIN:APP_END]=flash[APP_BEGIN:APP_END]
    nonblank=tuple(at for at in range(JOURNAL_BEGIN,JOURNAL_END,SECTOR_BYTES) if first[at:at+SECTOR_BYTES]!=b'\xff'*SECTOR_BYTES)
    if initialize_fmer_journal:after[JOURNAL_BEGIN:JOURNAL_END]=b'\xff'*(JOURNAL_END-JOURNAL_BEGIN)
    after=bytes(after)
    return MigrationPlan(first,after,target_package,initialize_fmer_journal,_sectors(first,after,initialize_fmer_journal),nonblank)

def verify_plan(plan,*,require_ready=True):
    """Writer admission must reconstruct the complete plan, not trust JSON."""
    require(type(plan) is MigrationPlan,'Typed immutable migration plan required')
    expected=plan_migration(plan.before,plan.before,plan.package_bytes,initialize_fmer_journal=plan.initialize_fmer_journal)
    require(plan==expected,'Plan contents/order/preimage differ from re-derived pinned image')
    if require_ready:require(plan.ready_for_reviewed_bench,'Preserved V16 bytes occupy FMER journal; explicitly review initialization before migration')
    return plan.manifest()
