// SPDX-License-Identifier: GPL-3.0-only
// Production early-boot driver against observable MMIO and watchdog handoff.
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <vector>
struct Write {uint32_t address,value,ticks,rescue_counter;};
static std::map<uint32_t,uint32_t> registers;
static std::vector<Write> writes;
static uint32_t ticks,reads,corrupt_write,stall_after_write,late_corrupt_address;
static volatile uint32_t *failure_counter;
static bool stopped_timer,fatal;
static uint32_t read32(uint32_t address) {
    ++reads;
    if(address==0x10804u){if(!stopped_timer && (!stall_after_write || writes.size()<stall_after_write))ticks+=24;return ticks;}
    return registers[address];
}
static void write32(uint32_t address,uint32_t value) {
    writes.push_back({address,value,ticks,*failure_counter});registers[address]=value;
    if(corrupt_write==writes.size())registers[address]^=1u;
    if(writes.size()==15 && late_corrupt_address)registers[late_corrupt_address]^=1u;
}
#define FMER_CLOCK_READ32(a) read32(a)
#define FMER_CLOCK_WRITE32(a,v) write32(a,v)
#define FMER_CLOCK_SYNC() do {}while(0)
#define FMER_CLOCK_FATAL_WAIT() do {fatal=true;}while(0)
#include "../firmware/fm1/clock_boot.h"

static void require(bool pass,const char *why){if(!pass){std::fprintf(stderr,"FAIL: %s\n",why);std::exit(1);}}
static void reset(bool original360=false) {
    registers={{0x10008,0xa0010208u},{0x1000c,0xc00101c2u},{0x10014,0xabc00002u},
      {0x119a0,0x45400203},{0x119a4,0x3f503026},{0x119a8,0},{0x119ac,0},
      {0x40200,0x00100420},{0x11c00,0x8481},{0x5101c,0x052a2620},
      {0x1eee008,0x4000},{0x10800,0x4009}};
    if(original360){registers[0x10014]=0xabc00006;registers[0x119a8]=0x0940022b;registers[0x119ac]=0x0750310c;}
    writes.clear();ticks=reads=corrupt_write=stall_after_write=late_corrupt_address=0;stopped_timer=fatal=false;
}
static void no_change(const std::map<uint32_t,uint32_t>& before,const char *why) {
    require(writes.empty() && !fatal && registers==before,why);
}
int main() {
    fmer_clock_boot_t s{};volatile uint32_t failures=0;failure_counter=&failures;
    reset(true);auto before=registers;
    require(fmer_clock_boot_prepare(&s,&failures)==1 && s.status==FMER_CLOCK_ALREADY_360,"360 MHz existing profile accepted");
    require(s.input_system_hz==360000000 && s.output_system_hz==360000000,"already qualified clock meaning");
    no_change(before,"360 MHz is idempotent with zero MMIO writes");
    reset();before=registers;
    require(fmer_clock_boot_prepare(&s,&failures)==1 && s.status==FMER_CLOCK_NORMALIZED_360,"320-to360 sequence completed");
    require(s.input_system_hz==320000000 && s.output_system_hz==360000000,"explicit clock change reported");
    require(writes.size()==15 && s.writes==15 && !fatal && failures==0,"bounded exact write count and no reset");
    const uint32_t addresses[]={0x1000c,0x1000c,0x10014,0x119a0,0x119a4,0x119a0,0x119a0,0x119a8,
      0x119a8,0x119ac,0x119a8,0x119a8,0x1000c,0x10008,0x1000c};
    for(unsigned i=0;i<15;i++){
        require(writes[i].address==addresses[i],"licensed clock-write order");
        require(writes[i].rescue_counter==2,"watchdog rescue armed before every clock mutation");
    }
    require(writes[1].ticks-writes[0].ticks>=20*24 && writes[2].ticks-writes[1].ticks>=20*24 &&
            writes[6].ticks-writes[5].ticks>=100*24 && writes[11].ticks-writes[10].ticks>=100*24 &&
            writes[12].ticks-writes[11].ticks>=900*24,"PLL settling stages use bounded oscillator-time minimums");
    require(registers[0x10014]==0xabc00006 && registers[0x119a8]==0x0940022b && registers[0x119ac]==0x0750310c,"final PLL/mux fields");
    require(registers[0x10008]==before[0x10008] && registers[0x1000c]==(before[0x1000c]&~2u),"dividers and unrelated system/core fields preserved");
    for(auto address:{0x40200u,0x11c00u,0x5101cu,0x10800u,0x1eee008u})require(registers[address]==before[address],"SPI/SFC/IOMAP/cache/timer configuration preserved");
    auto target=registers;writes.clear();require(fmer_clock_boot_prepare(&s,&failures)==1,"second invocation accepted");
    no_change(target,"normalized360 second invocation has no writes");
    reset();ticks=0xfffffff0u;failures=1;
    require(fmer_clock_boot_prepare(&s,&failures)==1 && !fatal && failures==1 && s.elapsed_ticks>=1142*24,"TIMER4 wrap and preexisting failure count preserved after success");
    failures=0;
    for(auto address:{0x10008u,0x1000cu,0x10014u,0x119a0u,0x119a4u,0x119a8u,0x119acu,0x10800u}){
        reset();registers[address]^=(address==0x1000c?0x100u:address==0x10008?0x10000u:1u);before=registers;
        require(fmer_clock_boot_prepare(&s,&failures)==0 && s.status==FMER_CLOCK_REFUSED,"unknown profile refused");
        no_change(before,"unknown clock state untouched");
    }
    reset();for(auto &entry:registers)entry.second=0;before=registers;
    require(fmer_clock_boot_prepare(&s,&failures)==0 && s.output_system_hz==0,"zero emulator registers not falsely qualified");
    no_change(before,"emulator clock state untouched");
    reset();stopped_timer=true;before=registers;
    require(fmer_clock_boot_prepare(&s,&failures)==0 && s.error==FMER_CLOCK_ERROR_TIMER && reads<160000,"stopped preflight timer bounded");
    no_change(before,"stopped timer refuses before writes");
    reset();registers[0x1eee008]=0;before=registers;
    require(fmer_clock_boot_prepare(&s,&failures)==0 && s.error==FMER_CLOCK_ERROR_CACHE && reads<160000,"busy cache preflight bounded");
    no_change(before,"busy cache refuses before writes");
    reset();registers[0x40200]|=0x80000000u;before=registers;
    require(fmer_clock_boot_prepare(&s,&failures)==0 && s.error==FMER_CLOCK_ERROR_CACHE && reads<310000,"busy SFC preflight bounded");
    no_change(before,"busy SFC refuses before writes");
    for(uint32_t step=1;step<=15;step++) {
        reset();corrupt_write=step;failures=0;
        require(!fmer_clock_boot_prepare(&s,&failures),"write/readback fault stops");
        require(fatal && failures==2 && s.status==FMER_CLOCK_FAILED && s.error==FMER_CLOCK_ERROR_READBACK,"fault hands off to watchdog rescue");
        require(writes.size()==step && s.stage==step && s.output_system_hz==0,"no writes or qualified result after fault");
        // fm1_cstart's actual retained-counter contract: pending already1;
        // next startup increments failed before selecting rescue>=2.
        uint32_t next_failure_count=failures+1;require(next_failure_count>=2,"next startup selects existing rescue path");
    }
    for(uint32_t step:{1u,2u,6u,11u,12u}) {
        reset();stall_after_write=step;failures=0;
        require(!fmer_clock_boot_prepare(&s,&failures) && fatal && failures==2,"post-mutation timer stall fails closed");
        require(s.error==FMER_CLOCK_ERROR_TIMER && writes.size()==step && reads<180000,"timer stall has bounded mutation prefix");
    }
    for(auto address:{0x40200u,0x11c00u,0x5101cu,0x10800u}){
        reset();late_corrupt_address=address;failures=0;
        require(!fmer_clock_boot_prepare(&s,&failures) && fatal && failures==2,"late unrelated configuration corruption prevents XIP return");
        require(s.error==FMER_CLOCK_ERROR_PRESERVATION && writes.size()==15 && s.output_system_hz==0,"late corruption not hidden as qualified output");
    }
    std::puts("PASS: clock admission/idempotence, oscillator waits/wrap, preserved buses,15 readback faults,5 timer stalls,4 late corruptions and prearmed watchdog rescue");
}
