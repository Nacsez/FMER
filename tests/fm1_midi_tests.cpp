// Actual shared DSP boundary: routing, clock ownership and disconnect safety.
#include "../firmware/fm1/dsp_adapter.h"
#include "../core/performance.hpp"
#include "../core/synth.hpp"
#include <array>
#include <vector>
#include <cstdio>
#include <cstdlib>
#include <algorithm>
#include <utility>
struct Msg {uint8_t s,a,b;};
static std::vector<Msg> messages;
static unsigned checks;
static fmer_native_state_t baseline;
struct Attack {uint32_t frame;uint8_t note,source;};
static std::vector<Attack> attacks;
static void tap(uint32_t frame,uint8_t status,uint8_t note,uint8_t velocity,uint8_t source){
 if((status&0xf0)==0x90 && velocity)attacks.push_back({frame,note,source});
}
static void check(bool v,const char* why){++checks;if(!v){std::fprintf(stderr,"FAIL %u: %s\n",checks,why);std::exit(1);}}
static int output(uint8_t s,uint8_t a,uint8_t b){messages.push_back({s,a,b});return 1;}
static size_t count(uint8_t status){return std::count_if(messages.begin(),messages.end(),[=](Msg m){return m.s==status;});}
static void render(unsigned frames){std::array<int32_t,256> audio{};while(frames){auto n=std::min(frames,128u);fmer_dsp_render(audio.data(),n,1024);frames-=n;}}
static fmer_performance_state_t performance(){fmer_performance_state_t s{};fmer_dsp_performance(&s);return s;}
static void settings(uint8_t route,uint8_t local,uint8_t clock,uint8_t send=0,uint8_t transport=1,uint8_t cc=0){
 fmer_dsp_panic();fmer_midi_settings_t s{{route,2,local,clock,send,transport,cc,0}};
 check(fmer_dsp_set_midi_settings(&s),"valid MIDI settings");messages.clear();
}
static void edit(uint32_t id,uint16_t value){fmer_controls_t c{};fmer_dsp_get_controls(&c);c.value[id]=value;check(fmer_dsp_apply_controls(&c),"live control");}
static void routing(){
 settings(3,1,0);fmer_dsp_midi(0x90,60,100,1);check(messages.empty(),"USB input never echoes");
 fmer_dsp_midi(0x90,64,100,2);check(messages.empty(),"TRS input never echoes");
 fmer_dsp_midi(0x90,67,110,3);check(count(0x92)==1&&messages.back().a==67,"physical output follows TX channel");
 fmer_dsp_midi(0x80,67,0,3);check(count(0x82)==1,"physical release matches output channel");
 settings(3,0,0);fmer_dsp_midi(0x90,60,100,3);check(fmer_dsp_active()==0&&count(0x92)==1,"Local Off sends without local sound");
 fmer_dsp_midi(0x90,64,100,1);check(fmer_dsp_active()==1&&count(0x92)==1,"Local Off retains external sound-module input without echo");
 settings(0,1,0,0,1,1);edit(FMER_CUTOFF,1200);check(count(0xb2)==1&&messages.back().a==74,"panel cutoff emits selected CC");
 messages.clear();fmer_dsp_midi(0xb0,74,80,1);check(messages.empty(),"received CC does not feed back");
 for(auto pair:{std::pair<unsigned,unsigned>{FMER_DELAY,12},{FMER_REVERB,91},{FMER_CHORUS,93},{FMER_PHASER,95}}){
  edit(pair.first,0);messages.clear();edit(pair.first,100);
  check(messages.size()==1 && messages[0].s==0xb2 && messages[0].a==pair.second && messages[0].b==127,"shared effect output reaches canonical full scale on base channel");
  messages.clear();fmer_dsp_midi(0xb0,static_cast<uint8_t>(pair.second),64,1);check(messages.empty(),"shared FX input never echoes");
 }
 edit(FMER_SEQ_MODE,1);edit(FMER_SEQ_TRACK,2);edit(FMER_VA_CUTOFF,1200);messages.clear();edit(FMER_VA_CUTOFF,18000);
 check(messages.size()==1 && messages[0].s==0xb4 && messages[0].a==74 && messages[0].b==127,"part cutoff output uses selected track plus TX base and exact log endpoint");
 edit(FMER_SEQ_MODE,0);

 settings(3,1,0);fmer_dsp_midi(0x90,65,100,3);fmer_dsp_midi(0x90,70,100,1);
 fmer_dsp_midi_disconnected();check(fmer_dsp_active()==1,"USB disconnect retires only USB voices");
 fmer_dsp_panic();edit(FMER_ARP_ENABLE,0);check(fmer_dsp_transport(FMER_TRANSPORT_PLAY),"start local sequencer");render(7000);
 auto before=performance();fmer_dsp_midi_disconnected();render(6000);check(performance().running&&performance().seq_position!=before.seq_position,"USB disconnect preserves standalone playback");
 before=performance();check(fmer_dsp_transport(FMER_TRANSPORT_CLEAR_STEP),"live erase accepted");check(performance().seq_position==before.seq_position&&performance().running,"live erase preserves phase");
}
static void clocking(){
 settings(2,0,0,1);edit(FMER_ARP_ENABLE,0);edit(FMER_TEMPO,120);check(fmer_dsp_transport(FMER_TRANSPORT_PLAY),"internal playback starts");
 render(44100);check(count(0xfa)==1&&count(0xf8)==48,"one second at120 BPM emits exactly48 clocks and one Start");
 check(fmer_dsp_transport(FMER_TRANSPORT_STOP),"stop transport");check(count(0xfc)==1,"Stop sent once");auto n=count(0xf8);render(12000);check(count(0xf8)==n,"no outgoing clock after stop");
 settings(2,0,1,1);fmer_dsp_midi(0xfa,0,0,1);render(5000);check(performance().running&&count(0x92)==0,"external start waits for actual clock");
 for(unsigned i=0;i<24;i++){fmer_dsp_midi(0xf8,0,0,1);render(920);}
 check(performance().seq_position==3,"24 received clocks advance four sixteenths");check(count(0xf8)==0&&count(0xfa)==0,"external clock/transport never echo");
 auto pos=performance().seq_position;fmer_dsp_midi(0xfc,0,0,1);render(5000);check(!performance().running,"external Stop halts");
 fmer_dsp_midi(0xf2,2,0,1);fmer_dsp_midi(0xfb,0,0,1);fmer_dsp_midi(0xf8,0,0,1);render(128);check(performance().seq_position==2,"Song Position then Continue seeks selected pattern");
 render(30000);check(!performance().running,"clock loss stops transport");fmer_midi_metrics_t m{};fmer_dsp_midi_metrics(&m);check(m.clock_timeouts>0,"clock loss observable");
 settings(2,0,1,0,0);check(fmer_dsp_transport(FMER_TRANSPORT_PLAY),"panel play arms clock-only mode");fmer_dsp_midi(0xf8,0,0,1);render(128);check(performance().running,"external clock without transport RX runs from panel");
 fmer_dsp_midi_disconnected();check(!performance().running,"USB clock disconnect stops USB-slaved sequence");
 settings(3,0,1);edit(FMER_ARP_ENABLE,1);edit(FMER_ARP_RATE,16);edit(FMER_ARP_ORDER,0);fmer_dsp_midi(0x90,60,100,3);fmer_dsp_midi(0x90,64,100,3);fmer_dsp_midi(0xfa,0,0,1);messages.clear();
 for(unsigned i=0;i<24;i++){fmer_dsp_midi(0xf8,0,0,1);render(920);}
 check(count(0x92)==4,"clocked arp emits four sixteenths without raw-key doubles");
 const auto notes=count(0x92);render(30000);check(count(0x92)==notes,"absent clocks cannot free-run arp attacks");
}
static void wheel(){
 for(auto engine:{fmer::SynthEngine::fm,fmer::SynthEngine::va}) {
  fmer::Synth dry,wet,chunk;dry.init();wet.init();chunk.init();
  for(auto* s:{&dry,&wet,&chunk}){s->set_engine(engine);s->note_on(0,60,100);}
  wet.control_change(0,1,127);chunk.control_change(0,1,127);
  std::vector<float> a(12000),b(12000),c(12000);dry.render(a.data(),a.size());wet.render(b.data(),b.size());
  for(size_t i=0;i<c.size();i+=17)chunk.render(c.data()+i,std::min<size_t>(17,c.size()-i));
  check(a!=b&&b==c,"live modwheel audible and render-chunk invariant in both engines");
  check(!wet.stats().rejected_events,"modwheel accepted");
 }
}
static void clock_fixture(unsigned mode,unsigned source) {
 fmer_dsp_panic();auto p=baseline;
 p.controls.value[FMER_SEQ_MODE]=mode==2;p.controls.value[FMER_GLIDE_MODE]=mode==1;
 p.controls.value[FMER_VOICE_BUDGET]=mode==2?4:mode==1?1:6;
 p.controls.value[FMER_ARP_ENABLE]=0;p.controls.value[FMER_MIDI_CHANNEL]=0;
 p.controls.value[FMER_ARP_ORDER]=0;p.controls.value[FMER_ARP_RATE]=16;
 p.controls.value[FMER_ARP_OCTAVES]=1;p.controls.value[FMER_ARP_LATCH]=0;
 p.controls.value[FMER_ARP_SWING]=50;p.controls.value[FMER_ARP_TRIPLET]=0;
 p.controls.value[FMER_DELAY_SYNC]=1;p.controls.value[FMER_TEMPO]=120;
 p.controls.value[FMER_SEQ_PATTERN]=0;p.controls.value[FMER_SEQ_STEP]=0;
 p.controls.value[FMER_SEQ_LENGTH]=16;p.controls.value[FMER_SEQ_PITCH]=48;
 p.controls.value[FMER_SEQ_VELOCITY]=100;p.controls.value[FMER_SEQ_GATE]=75;
 p.controls.value[FMER_SEQ_TRACK]=0;p.controls.value[FMER_TRACK_SOUND]=64;
 p.controls.value[FMER_TRACK_LEVEL]=100;p.controls.value[FMER_TRACK_MUTE]=0;
 p.controls.value[FMER_SEQ_CHAIN]=0;p.controls.value[FMER_SEQ_CHAIN_MASK]=1;
 p.song={};
 for(unsigned bank=0;bank<16;++bank) {
  auto* pitches=bank?p.patterns[bank-1].pitch:p.pitch;
  auto* velocities=bank?p.patterns[bank-1].velocity:p.velocity;
  auto* gates=bank?p.patterns[bank-1].gate:p.gate;
  if(bank)p.patterns[bank-1].length=16;else p.length=16;
  for(unsigned i=0;i<64;++i){pitches[i]=static_cast<uint8_t>(48+bank*2+i%4);velocities[i]=100;gates[i]=75;}
 }
 for(unsigned t=0;t<4;++t)p.tracks[t]={0,static_cast<uint8_t>(t),64,100,0,0,0};
 check(fmer_dsp_set_native(&p,fmer_dsp_state_generation()),"clock matrix scene accepted");
 settings(2,1,static_cast<uint8_t>(source==6?3:source),1);
 attacks.clear();messages.clear();
}
static void external_clock_matrix() {
 fmer_dsp_set_event_tap(tap);
 for(unsigned source:{1u,2u,6u})for(unsigned mode:{0u,1u,2u}) {
  clock_fixture(mode,source);const auto errors=performance().performance_errors;
  const auto wrong=source==1?2u:1u;
  fmer_dsp_midi(0xfa,0,0,static_cast<uint8_t>(wrong));
  for(unsigned n=0;n<12;++n){fmer_dsp_midi(0xf8,0,0,static_cast<uint8_t>(wrong));render(1470);}
  check(!performance().running && attacks.empty(),"wrong source cannot launch or clock patterns");
  fmer_dsp_midi(0x90,90,100,static_cast<uint8_t>(wrong));
  check(fmer_dsp_active()>0,"notes are independent of selected timing transport");
  fmer_dsp_midi(0x80,90,0,static_cast<uint8_t>(wrong));
  check(fmer_dsp_transport(FMER_TRANSPORT_PLAY),"panel arms external pattern");
  for(unsigned n=0;n<12;++n){fmer_dsp_midi(0xf8,0,0,static_cast<uint8_t>(source));render(1470);}
  check(attacks.empty(),"transport receive waits for master Start even while clocks arrive");
  fmer_dsp_midi(0xfa,0,0,static_cast<uint8_t>(source));
  for(unsigned n=0;n<24;++n){fmer_dsp_midi(0xf8,0,0,static_cast<uint8_t>(source));render(1470);}
  check(performance().seq_position==3,"USB/TRS clock advances exact step count in1V6V4T");
  check(attacks.size()==(mode==2?16u:4u),"every enabled track emits every clocked step");
  for(unsigned i=(mode==2?4u:1u);i<attacks.size();i+=(mode==2?4u:1u))
   check(attacks[i].frame-attacks[i-(mode==2?4u:1u)].frame==8820,"pattern attack spacing follows75BPM received pulses");
  fmer_pattern_state_t view{};fmer_dsp_get_pattern(&view);
  std::printf("clock matrix source=%u mode=%u delay=%u\n",source,mode,view.delay_ms);
  check(view.delay_ms>=799 && view.delay_ms<=801,"quarter delay follows external75BPM instead of internal120BPM");
  auto before=attacks.size();auto step=performance().seq_position;
  fmer_dsp_midi(0xfc,0,0,static_cast<uint8_t>(wrong));check(performance().running,"wrong-source Stop ignored");
  for(unsigned n=0;n<12;++n){fmer_dsp_midi(0xf8,0,0,static_cast<uint8_t>(source));render(735);}
  check(performance().seq_position==step+2,"tempo change preserves phase and pulse count");
  for(unsigned n=0;n<36;++n){fmer_dsp_midi(0xf8,0,0,static_cast<uint8_t>(source));render(735);}
  fmer_dsp_get_pattern(&view);check(view.delay_ms>=398 && view.delay_ms<=402,"synced delay follows master tempo change to150BPM");
  fmer_dsp_midi(0xfc,0,0,static_cast<uint8_t>(source));before=attacks.size();render(5000);
  check(!performance().running && attacks.size()==before,"selected-source Stop silences pattern advancement");
  fmer_dsp_midi(0xf2,2,0,static_cast<uint8_t>(source));fmer_dsp_midi(0xfb,0,0,static_cast<uint8_t>(source));
  fmer_dsp_midi(0xf8,0,0,static_cast<uint8_t>(source));render(128);
  check(performance().seq_position==2,"Song Position and Continue seek all allocation modes");
  check(count(0xfa)==0 && count(0xf8)==0 && count(0xfc)==0,"received timing never echoes to MIDI output");
  if(source==2) {
   fmer_dsp_midi_disconnected();check(performance().running,"USB removal does not stop independent TRS timing");
  }
  before=attacks.size();render(30000);check(!performance().running && attacks.size()==before,"clock loss stops without free-running new notes");
  check(performance().performance_errors==errors,"matrix produces no scheduling/ownership errors");
 }
 // This entry path starts the legacy single-pattern sequencer directly from
 // incoming Start. Joining ARP previously starved it of clock and render work.
 for(unsigned source:{1u,2u,6u})for(unsigned mono:{0u,1u}) {
  clock_fixture(mono,source);const auto errors=performance().performance_errors;
  fmer_dsp_midi(0xfa,0,0,static_cast<uint8_t>(source));
  for(unsigned n=0;n<12;++n){fmer_dsp_midi(0xf8,0,0,static_cast<uint8_t>(source));render(1470);}
  edit(FMER_ARP_ENABLE,1);fmer_dsp_midi(0x90,84,100,3);messages.clear();attacks.clear();
  for(unsigned n=0;n<24;++n){fmer_dsp_midi(0xf8,0,0,static_cast<uint8_t>(source));render(1470);}
  unsigned seq=0,arp=0;for(auto m:messages)if((m.s&0xf0)==0x90&&m.b){if(m.a==84)++arp;else++seq;}
  check(seq==4 && arp==4,"single-instrument arp and pattern receive the same external clock concurrently");
  fmer_dsp_midi(0xfc,0,0,static_cast<uint8_t>(source));render(1000);messages.clear();
  fmer_dsp_midi(0xfb,0,0,static_cast<uint8_t>(source));
  for(unsigned n=0;n<24;++n){fmer_dsp_midi(0xf8,0,0,static_cast<uint8_t>(source));render(1470);}
  seq=arp=0;for(auto m:messages)if((m.s&0xf0)==0x90&&m.b){if(m.a==84)++arp;else++seq;}
  check(seq==4 && arp==4,"Continue resumes both generators without dropping pattern intent");
  check(performance().performance_errors==errors,"concurrent external schedulers stay chronologically ordered");
 }
 fmer_dsp_panic();fmer_dsp_set_event_tap(nullptr);
}
static void sensing_isolation() {
 clock_fixture(0,0);check(fmer_dsp_transport(FMER_TRANSPORT_PLAY),"internal transport for sensing check");
 fmer_dsp_midi(0x90,90,100,1);fmer_dsp_midi(0x90,94,100,2);fmer_dsp_midi(0x90,97,100,3);
 fmer_dsp_midi(0xfe,0,0,2);render(14000);
 fmer_activity_state_t state{};fmer_dsp_get_activity(&state);
 auto held=[&](unsigned pitch){return bool(state.gated_notes[pitch/32]&(1u<<(pitch%32)));};
 check(performance().running && held(90) && held(97) && !held(94),"TRS sensing loss retires only TRS input while USB keys/panel/internal pattern survive");
 fmer_dsp_midi(0xfe,0,0,1);render(14000);fmer_dsp_get_activity(&state);
 check(performance().running && !held(90) && held(97),"USB sensing loss preserves independent panel/internal music");
 fmer_dsp_midi(0x90,93,100,6);fmer_dsp_midi(0xfe,0,0,6);render(14000);fmer_dsp_get_activity(&state);
 check(performance().running && !held(93) && held(97),"BLE sensing loss preserves panel and sequencer ownership");
 fmer_dsp_panic();
}
static void ble_ownership_boundary() {
 clock_fixture(0,0);check(fmer_dsp_transport(FMER_TRANSPORT_PLAY),"standalone sequence for BLE disconnect");render(128);
 fmer_dsp_midi(0x90,90,100,6);fmer_dsp_midi(0x90,94,100,1);fmer_dsp_midi(0x90,97,100,3);
 const auto before=messages.size();fmer_dsp_midi(0xb0,74,70,6);
 check(messages.size()==before,"BLE input CC is not echoed through common output");
 fmer_dsp_input_disconnected(6);fmer_activity_state_t state{};fmer_dsp_get_activity(&state);
 auto held=[&](unsigned pitch){return bool(state.gated_notes[pitch/32]&(1u<<(pitch%32)));};
 check(performance().running && !held(90) && held(94) && held(97),"BLE disconnect releases BLE notes, preserves USB/panel/sequence");
 fmer_dsp_input_disconnected(4);check(performance().running,"sequencer source ID is never admitted as a transport-disconnect input");
 fmer_dsp_panic();std::array<uint8_t,FMER_NATIVE_BYTES> wire{};
 check(fmer_dsp_original_default(8,wire.data()),"BLE bank cache fixture");fmer_dsp_cache_sound(5,wire.data());
 fmer_dsp_midi(0xb0,0,1,6);fmer_dsp_midi(0xc0,5,0,6);
 fmer_controls_t c{};fmer_dsp_get_controls(&c);check(c.value[FMER_TRACK_SOUND]==5,"BLE bank1 selects its user slot");
 fmer_dsp_midi(0xb0,0,0,1);fmer_dsp_midi(0xc0,6,0,1);fmer_dsp_get_controls(&c);
 check(c.value[FMER_TRACK_SOUND]==70,"USB bank is independent of BLE bank");
 fmer_dsp_midi(0xc0,5,0,6);fmer_dsp_get_controls(&c);check(c.value[FMER_TRACK_SOUND]==5,"USB program changes do not overwrite BLE bank selection");
 fmer_dsp_input_disconnected(6);fmer_dsp_midi(0xc0,5,0,6);fmer_dsp_get_controls(&c);
 check(c.value[FMER_TRACK_SOUND]==69,"new BLE session starts with default bank selection");
 fmer_dsp_cache_sound(5,nullptr);
 clock_fixture(0,6);fmer_dsp_midi(0xfa,0,0,6);fmer_dsp_midi(0xf8,0,0,6);render(128);
 fmer_dsp_input_disconnected(1);check(performance().running,"USB disconnect cannot stop BLE-clocked pattern");
 fmer_dsp_input_disconnected(6);check(!performance().running,"BLE disconnect stops its own clock followers immediately");
}
int main(){check(fmer_dsp_init(),"DSP init");fmer_dsp_get_native(&baseline);fmer_dsp_set_midi_output(output);routing();clocking();wheel();external_clock_matrix();sensing_isolation();ble_ownership_boundary();std::printf("PASS %u MIDI integration checks\n",checks);}
