// Byte-interrupted NOR, old-owner mount and bounded startup policy. No hardware.
#include "../firmware/fm1/startup_store.h"
#include "../firmware/fm1/dsp_adapter.h"
#define main legacy_journal_main
#include "fm1_preset_store_tests.cpp"
#undef main
// Compile the same journal with auxiliary support absent, as older firmware.
#undef FMER_PRESET_STORE_H
#undef FMER_BANK_STORE_H
#undef FMER_STORE_AUXILIARY
#define FMER_STORE_AUXILIARY 0
namespace historical {
#include "../firmware/fm1/preset_store.h"
#include "../firmware/fm1/bank_store.h"
}
#undef FMER_STORE_AUXILIARY
#define FMER_STORE_AUXILIARY 1
using Wire=std::array<uint8_t,FMER_NATIVE_BYTES>;
static Wire original(unsigned i){Wire w{};check(fmer_dsp_original_default(i,w.data()),"default fixture");return w;}
static void remount(Nor& n,fmer_store_t& s,fmer_bank_t& b){auto r=mount(s,n);check(r==0||r==6,"new journal mount");check(!fmer_bank_mount(&b,&s),"new bank mount");}
static void old_mount(Nor& n,historical::fmer_store_t& s,historical::fmer_bank_t& b){historical::fmer_store_io_t io{&n,Nor::read,Nor::erase,Nor::program};auto r=historical::fmer_store_mount(&s,&io);check(r==0||r==6,"historical scanner quarantines auxiliary only");check(!historical::fmer_bank_mount(&b,&s),"historical bank remains readable");}
static Wire recall(fmer_bank_t& b,fmer_store_t& s,fmer_midi_settings_t& m){Wire out{};check(!fmer_startup_load(&b,&s,out.data(),&m),"startup recall valid");return out;}
static void preservation_and_rotation(){
 Nor n;fmer_store_t s{};fmer_bank_t b{};remount(n,s,b);auto w=original(9);fmer_midi_settings_t m{{2,4,1,2,1,1,1,0}},outm{};
 for(unsigned i=0;i<128;i++)check(!fmer_bank_save(&b,&s,i,w.data()),"fill both banks");
 for(unsigned i=0;i<16;i++)check(!fmer_bank_project_save(&b,&s,i,w.data()),"fill all projects");
 for(unsigned pass=0;pass<220;pass++){
  auto current=original(pass%64);auto result=fmer_startup_save(&b,&s,current.data(),&m);if(result)std::printf("startup result=%u pass=%u layout=%u aux=%u\n",result,pass,b.layout,s.auxiliary_cells);check(!result,"bounded startup rotation");
  remount(n,s,b);check(recall(b,s,outm)==current&&!memcmp(&m,&outm,8),"exact working snapshot and MIDI");
  check(s.auxiliary_cells<=2,"at most two auxiliary cells");
  historical::fmer_store_t os{};historical::fmer_bank_t ob{};old_mount(n,os,ob);
  check(os.foreign_cells<=2&&os.valid_slots==33,"downgrade quarantines only two cells and keeps catalog");
  Wire out{};
  for(unsigned i=0;i<128;i++){check(!historical::fmer_bank_load(&ob,&os,i,out.data(),fmer_dsp_original_default),"all historical sound slots accessible");check(fmer_bank_sound_equal(out.data(),w.data()),"no sound changed");}
  for(unsigned i=0;i<16;i++){check(!historical::fmer_bank_project_load(&ob,&os,i,out.data())&&out==w,"all historical projects exact");}
  if(pass%9==0){check(!historical::fmer_bank_project_save(&ob,&os,3,w.data()),"old firmware can still save around aux cells");remount(n,s,b);check(fmer_startup_load(&b,&s,out.data(),&outm)==FMER_STORE_EMPTY,"newer regular save supersedes old startup");}
 }
 protected_unchanged(n);
}
static void interruptions_and_ceiling(){
 Nor seed;fmer_store_t s{};fmer_bank_t b{};remount(seed,s,b);auto a=original(4),z=original(23);fmer_midi_settings_t m;fmer_midi_defaults(&m);check(!fmer_bank_project_save(&b,&s,7,a.data()),"fault project baseline");
 for(unsigned phase=0;phase<3;phase++){
  if(phase){remount(seed,s,b);check(!fmer_startup_save(&b,&s,a.data(),&m),"seed old startup");}
  Nor probe=seed;remount(probe,s,b);probe.mutations=0;check(!fmer_startup_save(&b,&s,z.data(),&m),"measure exact write length");
  for(unsigned cut=0;cut<=probe.mutations;cut++){
   Nor n=seed;remount(n,s,b);n.remaining=cut;auto result=fmer_startup_save(&b,&s,z.data(),&m);n.remaining=-1;remount(n,s,b);Wire out{};fmer_midi_settings_t got{};
   auto read=fmer_startup_load(&b,&s,out.data(),&got);check((read==FMER_STORE_EMPTY&&!phase)||(!read&&(out==a||out==z)),"interrupted startup is exact old/new or initially absent");
   if(!result)check(!read&&out==z,"acknowledged startup exact and durable");
   check(!fmer_bank_project_load(&b,&s,7,out.data())&&out==a,"every byte interruption preserves named project");
   check(s.auxiliary_cells<=2,"interruption respects two-cell ceiling");++interruptions;
  }
 }
 // Successive partial first-owner programs cannot consume unlimited cells.
 Nor n=seed;for(unsigned attempt=0;attempt<12;attempt++){
  remount(n,s,b);n.remaining=1;n.partial_bits=3;auto r=fmer_startup_save(&b,&s,z.data(),&m);n.remaining=-1;n.partial_bits=-1;remount(n,s,b);
  check(r==FMER_STORE_IO||r==FMER_STORE_FULL,"torn creation refuses safely");check(s.auxiliary_cells<=2,"repeated partial owner writes capped");
 }
 check(s.foreign_cells<=2,"no runaway foreign-cell consumption");Wire out{};check(!fmer_bank_project_load(&b,&s,7,out.data())&&out==a,"torn autosave cannot destroy project");
 // A partially erased obsolete auxiliary owner remains quarantined and counted.
 remount(seed,s,b);check(!fmer_startup_save(&b,&s,a.data(),&m),"make two aux cells");
 for(unsigned cut:{1u,7u,31u,32u,64u,255u,256u,1000u,4095u}){
  Nor t=seed;remount(t,s,b);t.remaining=cut;t.partial_bits=2;fmer_startup_save(&b,&s,z.data(),&m);t.remaining=-1;t.partial_bits=-1;
  for(unsigned repeat=0;repeat<6;repeat++){remount(t,s,b);check(s.auxiliary_cells<=2,"torn erase counts against capacity");auto r=fmer_startup_save(&b,&s,z.data(),&m);check(r==0||r==FMER_STORE_FULL,"torn aux loss never broadens erases");}
  check(!fmer_bank_project_load(&b,&s,7,out.data())&&out==a,"repeated recovery preserves project");protected_unchanged(t);
 }
}
static void reset_and_policy(){
 Nor n;fmer_store_t s{};fmer_bank_t b{};remount(n,s,b);auto a=original(3);Wire out{};fmer_midi_settings_t m;fmer_midi_defaults(&m);
 for(unsigned action:{3u,4u,5u,6u,10u,11u}){
  check(!fmer_startup_save(&b,&s,a.data(),&m),"reset seed");auto r=action==6?fmer_bank_save_midi(&b,&s,&m):action==10?fmer_bank_reset_projects(&b,&s):action==11?fmer_bank_save_fx_default(&b,&s,3):fmer_bank_reset(&b,&s,action);check(!r,"reset scope succeeds");
  check(fmer_startup_load(&b,&s,out.data(),&m)==FMER_STORE_EMPTY,"metadata reset invalidates startup without erase");
 }
 auto c=fmer_startup_fingerprint(a.data(),&m);auto copy=a;fmer_native_wr32(copy.data()+16,98765);fmer_native_wr32(copy.data()+28,fmer_native_crc(copy.data()));check(c==fmer_startup_fingerprint(copy.data(),&m),"generation-only change does not cause write");m.value[0]^=1;check(c!=fmer_startup_fingerprint(copy.data(),&m),"MIDI change belongs in checkpoint");
 fmer_startup_policy_t p;fmer_startup_policy_init(&p,100);fmer_startup_observe(&p,1,1,100);check(!fmer_startup_due(&p,20000,1),"boot does not write unchanged defaults");
 fmer_startup_observe(&p,2,1,20000);check(!fmer_startup_due(&p,29999,1)&&fmer_startup_due(&p,30000,1),"stable ten-second debounce");check(!fmer_startup_due(&p,40000,0),"unsafe state blocks checkpoint");
 fmer_startup_completed(&p,c,0,30000);fmer_startup_observe(&p,3,1,31000);check(!fmer_startup_due(&p,89999,1)&&fmer_startup_due(&p,90000,1),"at most one attempt per minute");
 fmer_startup_completed(&p,c,FMER_STORE_FULL,90000);check(!fmer_startup_due(&p,200000,1)&&p.dirty,"failure stays visible and does not loop");fmer_startup_observe(&p,4,1,200000);check(fmer_startup_due(&p,210000,1),"new deliberate edit permits later retry");
 fmer_startup_policy_init(&p,0xfffffff0u);fmer_startup_observe(&p,1,1,0xfffffff0u);fmer_startup_observe(&p,2,1,0xfffffff1u);check(fmer_startup_due(&p,10000,1),"millisecond wrap remains bounded");
}
int main(){preservation_and_rotation();interruptions_and_ceiling();reset_and_policy();std::printf("PASS startup store: %u checks, %u interrupted writes\n",checks,interruptions);}
