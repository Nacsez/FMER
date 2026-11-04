# SPDX-License-Identifier: GPL-3.0-only
"""Public V16 source/layout attestation; no private-unit whole-ROM pin.

Only the exact reviewed official V16 code/boot prefix is admitted. Saved-data
and final-sector bytes may vary, but every protected byte is bound to this
unit's complete fresh double read and preserved by the resulting plan.
This profile never stages935 inside stockV16 and includes no stock binary.
"""
from dataclasses import dataclass
import hashlib
import struct
import fm1_package as package
import fm1_v16_migration_plan as shape

SOURCE_PREFIX_END=0xA9000
SOURCE_PREFIX_SHA256='078d427cf60f2ff34a7a1f517d4caccd69e22f89b437c7a33c99c15013e261e6'
# Only the final revision2 payload is eligible for the separate release gate.
# Historical E/F bench targets remain in their receipts, not public admission.
# A repository catalog entry alone never widens this writer's targets.
TARGETS={
    'fe4fbc63f3b93f7e349e55e2cc10e0782945a2d982da68c3448a8e8cf23cab79':
    '60a3cbc38915b801383d42f1dc773aaacd328dd3fdff8e5f9026c901c5a52514',
}
require=shape.require
sha=lambda raw:hashlib.sha256(raw).hexdigest()

def attest(first,second):
    shape._bytes(first,shape.FLASH_BYTES,'First backup');shape._bytes(second,shape.FLASH_BYTES,'Second backup')
    require(first==second,'Complete V16 backup copies differ')
    require(sha(first[:SOURCE_PREFIX_END])==SOURCE_PREFIX_SHA256,
            'Stock code/boot layout differs from reviewed Original V16; no installation is allowed')
    require(not shape.active_update_records(first),'Pending updater records require separate recovery review')
    return dict(profile='original-v16-code-layout-1',source_identity='FM-1_016',
                source_code_end=SOURCE_PREFIX_END,source_code_sha256=SOURCE_PREFIX_SHA256,
                full_backup_sha256=sha(first),source_boot_sha256=sha(first[:shape.APP_BEGIN]),
                source_trailer_sha256=sha(first[0xFF000:]),saved_data_variable=True,
                full_double_read=True,old935_staging_allowed=False,
                identity_alone_sufficient=False,source_binary_redistributed=False)

@dataclass(frozen=True)
class GenericMigrationPlan(shape.MigrationPlan):
    def manifest(self):
        result=super().manifest()
        # A pure byte/layout plan does not make a release qualification claim.
        # The Companion worker applies its separate installed-startup gate.
        result.pop('public_installable');result.pop('hardware_qualified')
        result.update(kind='FMER-V16-QUALIFIED-SOURCE-MIGRATION-PLAN',
                      source_profile='original-v16-code-layout-1',private_unit_pin_required=False,
                      source_attestation=attest(self.before,self.before),
                      install_admission='Separate target release gate, explicit review and fresh live preimage required')
        return result

def plan_migration(first,second,target_package,*,initialize_fmer_journal=False):
    attest(first,second)
    require(type(initialize_fmer_journal) is bool,'Explicit initialization choice required')
    require(type(target_package) is bytes and sha(target_package) in TARGETS,
            'This ROM migration requires a reviewed FMER package, not an arbitrary firmware file')
    product,_,files=package.decode_package(target_package,compatible_identity=True)
    flash=files['flash.bin']['payload']
    shape._bytes(flash,shape.APP_END,'Target flash image')
    require(product=='FM-1_736' and sha(flash)==TARGETS[sha(target_package)],'Reviewed target flash bytes differ')
    boot=bytearray(first[:32]);package.enc(boot,0,32,0xFFFF)
    require(package.crc16(boot[2:])==struct.unpack_from('<H',boot)[0] and boot[13]==16,'Unreviewed boot/header alignment')
    old,new=shape._decoded(first),shape._decoded(flash)
    require(shape._cfg_tool(old,0x920E8)==shape._cfg_tool(new,0x8DE3C),'Configuration must remain byte-identical')
    require(shape.application_header_valid(first[shape.APP_BEGIN:shape.APP_BEGIN+32]) and
            shape.application_header_valid(flash[shape.APP_BEGIN:shape.APP_BEGIN+32]),'Source/target header CRC invalid')
    require(not shape.application_header_valid(b'\xff'*32) and flash[shape.APP_BEGIN:shape.APP_BEGIN+2]!=b'\xff\xff',
            'Erased application header must remain unpublished')
    root,app=package.jlfs_header(new[:32]),package.jlfs_header(new[32:64])
    require(shape._name(root)==b'app_area_head' and root[2]==0x02000120 and root[3]==0x8DFBB,'Target application geometry differs')
    require(shape._name(app)==b'app.bin' and app[2]==0x120 and app[3]==0x8DD1C,'Target code geometry differs')
    require(package.crc16(new[32:root[3]])==root[1] and package.crc16(new[app[2]:app[2]+app[3]])==app[1],'Target nested CRC invalid')
    after=bytearray(first);after[shape.APP_BEGIN:shape.APP_END]=flash[shape.APP_BEGIN:shape.APP_END]
    nonblank=tuple(at for at in range(shape.JOURNAL_BEGIN,shape.JOURNAL_END,4096) if first[at:at+4096]!=b'\xff'*4096)
    if initialize_fmer_journal:after[shape.JOURNAL_BEGIN:shape.JOURNAL_END]=b'\xff'*(shape.JOURNAL_END-shape.JOURNAL_BEGIN)
    after=bytes(after)
    return GenericMigrationPlan(first,after,target_package,initialize_fmer_journal,
                                shape._sectors(first,after,initialize_fmer_journal),nonblank)

def verify_plan(plan,*,require_ready=True):
    require(type(plan) is GenericMigrationPlan,'Exact typed qualified-source plan required')
    expected=plan_migration(plan.before,plan.before,plan.package_bytes,initialize_fmer_journal=plan.initialize_fmer_journal)
    require(plan==expected,'Qualified-source plan differs from re-derived source/target bytes')
    if require_ready:require(plan.ready_for_reviewed_bench,'V16 storage must be explicitly initialized after backup/review')
    return plan.manifest()
