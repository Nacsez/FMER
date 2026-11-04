# SPDX-License-Identifier: GPL-3.0-only
"""Pure journal-bound diagnosis of an interrupted migration. Never writes.

This validates exactly what could have changed after a durable mutation intent.
It does not authorize resume or manufacture a new plan from an arbitrary dump.
The caller must validate the durable report/journal hash and exact unit binding.
"""
import hashlib
import fm1_package as package
import fm1_rom_source_write as writer
import fm1_v16_migration_plan as planner

def _fail(message):raise planner.MigrationPlanError(message)

def assess(plan,current,events):
    manifest=writer.verify_execution_plan(plan)
    if type(current) is not bytes or len(current)!=planner.FLASH_BYTES:_fail('Complete immutable current ROM required')
    if not isinstance(events,list):_fail('Reviewed journal event list required')
    reviews=[e for e in events if e.get('event')=='migration_plan_reviewed']
    if len(reviews)!=1 or reviews[0].get('manifest')!=manifest:_fail('Journal does not identify this exact reviewed plan')
    expected=bytearray(plan.before)
    operations=writer.mutations(plan)
    completed=0;pending=None
    for row in events:
        event=row.get('event')
        if event=='migration_mutation_intent':
            if pending is not None or completed>=len(operations):_fail('Overlapping or surplus mutation intent')
            operation=operations[completed]
            digest=hashlib.sha256(operation.payload).hexdigest() if operation.payload is not None else None
            if (row.get('index'),row.get('operation'),row.get('address'),row.get('bytes'),row.get('payload_sha256'))!=(completed,operation.operation,operation.address,len(operation.payload) if operation.payload is not None else 4096,digest):
                _fail('Mutation intent differs from exact ordered plan')
            pending=operation
        elif event=='migration_mutation_complete':
            if pending is None or (row.get('index'),row.get('operation'),row.get('address'))!=(completed,pending.operation,pending.address):_fail('Completion lacks matching intent')
            at=pending.address;data=b'\xff'*4096 if pending.payload is None else pending.payload
            expected[at:at+len(data)]=data
            pending=None;completed+=1
    for lo,hi in planner.PROTECTED:
        if current[lo:hi]!=plan.before[lo:hi]:_fail('Protected bytes differ; cannot infer a safe recovery')
    if pending is None:
        if current!=bytes(expected):_fail('Current flash differs outside acknowledged mutations')
    else:
        at=pending.address;n=4096 if pending.payload is None else len(pending.payload)
        if current[:at]!=bytes(expected[:at]) or current[at+n:]!=bytes(expected[at+n:]):_fail('Flash changed outside the sole unacknowledged mutation')
        previous=bytes(expected[at:at+n]);observed=current[at:at+n]
        if pending.payload is None:
            valid=all((a|b)==b for a,b in zip(previous,observed))
        else:
            valid=all((a&b)==b and (b|c)==b for a,b,c in zip(previous,observed,pending.payload))
        if not valid:_fail('Observed bits cannot result from the pending NOR operation')
    header=bytearray(current[planner.APP_BEGIN:planner.APP_BEGIN+32])
    package.sfc(header,0,len(header),0,package.KEY)
    valid_header=package.crc16(header[2:])==int.from_bytes(header[:2],'little')
    complete=current==plan.after
    pristine=current==plan.before
    return dict(schema=1,status='already_written_verify_startup' if complete else 'not_started' if pristine else 'interrupted_plan_recognized',
                before_sha256=hashlib.sha256(plan.before).hexdigest(),current_sha256=hashlib.sha256(current).hexdigest(),
                target_sha256=hashlib.sha256(plan.after).hexdigest(),completed_mutations=completed,
                pending_mutation=bool(pending),protected_intervals_unchanged=True,
                header_crc_valid=valid_header,automatic_resume=False,write_authorized=False,
                required_next_step='Cold restart and verify FMER' if complete else 'Review a new exact-preimage recovery plan; do not replay the failed command')
