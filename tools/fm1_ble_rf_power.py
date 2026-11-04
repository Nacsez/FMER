"""Read-only opcode39; no device access. Register meanings pinned in README."""
# SPDX-License-Identifier: GPL-3.0-only
try:
    from . import fm1_native_state_v12 as native
except ImportError:
    import fm1_native_state_v12 as native


def request():return native.PREFIX+bytes([39,247])
def parse(frame):
 v=native._decimal_fields(frame,39)
 if len(v)!=21 or v[0]!=2:raise ValueError('RF stack extent/schema')
 for x in v:native._integer(x,0,0xffffffff,'RF stack field')
 w=v[1:];pre=w[0]==0x53504b31 and w[1]==0x736f0006 and w[8]==0x50524531
 group=pre and w[14]==0x47525010
 return dict(schema=2,pre_rf_valid=pre,group10_valid=group,
  pre_rf=dict(p33_00=w[2],c1_con=w[3],cnum=w[4],sp=w[5],ssp=w[6],usp=w[7]) if pre else None,
  group10=dict(c1_con=w[9],cnum=w[10],sp=w[11],ssp=w[12],usp=w[13],icfg=w[15]) if group else None,
  dc_valid=w[18]>>16==0xdc05,dc_before=dict(p33_00=w[16]&255,p33_07=w[16]>>8&255,p33_08=w[16]>>16&255),
  dc_after=dict(p33_00=w[17]&255,p33_07=w[17]>>8&255,p33_08=w[17]>>16&255),
  dc_stage=w[18]&255,dc_failed=bool(w[18]&256),dc_ready=bool(w[18]&512),dc_timeouts=w[19],raw=w)

if __name__=='__main__':
 def frame(v):return native.PREFIX+bytes([39])+(' '.join(map(str,v))).encode()+bytes([247])
 w=[0]*20;w[0]=0x53504b31;w[1]=0x736f0006;w[8]=0x50524531;w[2]=8;w[3]=2
 r=parse(frame([2]+w));assert r['pre_rf_valid'] and not r['group10_valid'];assert r['pre_rf']['c1_con']==2
 w[14]=0x47525010;w[15]=0x07010080;r=parse(frame([2]+w));assert r['group10_valid'];assert r['group10']['icfg']==0x07010080
 for index in (0,1,8):
  q=w.copy();q[index]=0;r=parse(frame([2]+q));assert not r['pre_rf_valid'] and not r['group10_valid']
 for bad in ([2]+w[:-1],[1]+w,[2,-1]+w[1:],[2,0x100000000]+w[1:]):
  try:parse(frame(bad))
  except ValueError:pass
  else:raise AssertionError('Invalid reply accepted')
 assert request()==native.PREFIX+bytes([39,247])
 w[16]=0x817f77;w[17]=0x96a57b;w[18]=0xdc050206;r=parse(frame([2]+w))
 assert r['dc_valid'] and r['dc_ready'] and not r['dc_failed'] and r['dc_stage']==6
 assert r['dc_after']==dict(p33_00=123,p33_07=165,p33_08=150)
 w[18]=0xdc050103;r=parse(frame([2]+w));assert r['dc_failed'] and not r['dc_ready']
 print('RF stack/DC parser: 15 checks passed')
