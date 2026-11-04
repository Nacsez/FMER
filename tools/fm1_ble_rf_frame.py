"""Strict read-only opcode38 parser for the isolated full-frame RF probe."""
# SPDX-License-Identifier: GPL-3.0-only
try:
    from . import fm1_native_state_v12 as native
except ImportError:
    import fm1_native_state_v12 as native


def request(page):
    if type(page) is not int or not 0<=page<4:raise ValueError('RF frame page')
    return native.PREFIX+bytes([38,page,247])

def parse_page(frame,expected_page):
    request(expected_page)
    v=native._decimal_fields(frame,38)
    if len(v)!=18 or v[:2]!=[2,expected_page]:raise ValueError('RF frame extent/schema/page')
    for x in v:native._integer(x,0,0xffffffff,'RF frame field')
    return v[2:]

def combine(pages,summary=None):
    if len(pages)!=4 or any(len(p)!=16 for p in pages):raise ValueError('RF frame pages')
    w=sum(pages,[])
    valid=w[0]==0x46525032 and w[1]==0x736f0006
    if summary and valid and (w[2]!=summary['count'] or w[20]!=summary['pc']):
        raise ValueError('RF frame and retained crash refer to different faults')
    regs={('r'+str(i)):w[4+i] for i in range(16)}
    regs.update(zip(('reti','rete','retx','stub_return','psr','icfg','usp','ssp','sp','rets'),w[20:30]))
    rails=lambda offset:dict(p33_06=w[offset],vdc14_field=w[offset]&7,p33_09=w[offset+1],
        sysvdd_field=w[offset+1]&15,clock_10014=w[offset+2],clock_119a8=w[offset+3],clock_119ac=w[offset+4])
    return dict(schema=2,frame_valid=valid,image_tag=w[1],crash_count=w[2],frame_pointer=w[3],registers=regs,
        optional_capture_complete=w[30]==0x44415441,fatal_ram_hash=None,
        canary_pointer=w[32],canary_bad_mask=w[33],canary_pointer_valid=bool(w[59]),
        rails_before=rails(35),rails_fault=rails(40) if w[30]==0x44415441 else None,
        interpreter=dict(pc=w[45],end=w[46],depth=w[47],opcode=w[48],trim_count=w[49],rmw=w[50],last=w[51],record_pointer=w[52]),
        group10_ram_hash=w[53] if w[54]==0x47525010 else None,bounds_failure=w[55],fault_ticks=w[56],p33_timeouts=w[58],
        raw=w)

if __name__=='__main__':
    def frame(page,v):return native.PREFIX+bytes([38])+(' '.join(map(str,[2,page]+v))).encode()+bytes([247])
    words=[0]*64;words[0]=0x46525032;words[1]=0x736f0006;words[2]=3;words[20]=0x1c02012
    words[35]=3;words[36]=11;words[48]=17;words[45]=100
    pages=[parse_page(frame(i,words[16*i:16*i+16]),i) for i in range(4)]
    result=combine(pages,dict(count=3,pc=words[20]));assert result['frame_valid'];assert result['rails_before']['sysvdd_field']==11
    assert not result['optional_capture_complete'];assert result['fatal_ram_hash'] is None
    assert result['interpreter']['opcode']==17
    for bad in (-1,4,True,1.5):
        try:request(bad)
        except ValueError:pass
        else:raise AssertionError('bad page accepted')
    for bad in (frame(0,words[:15]),frame(1,words[:16]),frame(0,[-1]+words[1:16])):
        try:parse_page(bad,0)
        except ValueError:pass
        else:raise AssertionError('bad frame accepted')
    try:combine(pages,dict(count=2,pc=words[20]))
    except ValueError:pass
    else:raise AssertionError('stale fault accepted')
    words[0]=0;assert not combine([words[i:i+16] for i in range(0,64,16)])['frame_valid']
    print('RF full-frame parser: 15 checks passed')
