"""Read-only diagnostic for this isolated ELF only. No hardware access."""
# SPDX-License-Identifier: GPL-3.0-only
try:
    from . import fm1_native_state_v12 as native
except ImportError:
    import fm1_native_state_v12 as native


FIELDS=('magic','stage','start_ticks','end_ticks','before_marker','after_marker',
        'ram_hash_before','ram_hash_after','stack_canary_failures','rf_sections',
        'rf_operations','icfg_before_restore')

def request():
    return native.PREFIX+bytes([37,247])

def parse(frame):
    values=native._decimal_fields(frame,37)
    if len(values)!=12:raise ValueError('RF probe extent')
    for value in values:native._integer(value,0,0xffffffff,'RF probe field')
    if values[0]!=0x52465031 or values[1] not in (1,2,3,4):raise ValueError('RF probe schema')
    result=dict(zip(FIELDS,values))
    result['startup_integrity_passed']=(values[1]==4 and values[4]==0xC71A52E9 and
        values[5]==0x36E5AD16 and values[6]==values[7] and values[8]==0 and bool(values[9]&(1<<15)))
    result['elapsed_us']=((values[3]-values[2])&0xffffffff)//24 if values[1]==4 else None
    return result

if __name__=='__main__':
    def frame(v):return native.PREFIX+bytes([37])+(' '.join(map(str,v))).encode()+bytes([247])
    good=[0x52465031,4,100,124,0xC71A52E9,0x36E5AD16,999,999,0,1<<15,6500,0]
    assert parse(frame(good))['startup_integrity_passed']
    assert parse(frame(good))['elapsed_us']==1
    for i,v in ((1,2),(5,0),(7,998),(8,1),(9,0)):
        changed=good.copy();changed[i]=v
        assert not parse(frame(changed))['startup_integrity_passed']
    for bad in (good[:-1],[0]+good[1:]):
        try:parse(frame(bad))
        except ValueError:pass
        else:raise AssertionError('malformed diagnostic accepted')
    print('RF probe parser: 9 checks passed')
