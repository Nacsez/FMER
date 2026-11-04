// SPDX-License-Identifier: GPL-3.0-only
// Production ring functions, one whole128-frame publication at render END.
// Host scheduling model; does not qualify USB hardware or target CPU time.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <iostream>
#define HALF_FRAMES 128u
#define RING_PUBLISH() ((void)0)
#define FELUCCA_UAC_TONE 0
static std::uint32_t irq_save(){return 0;}
static void irq_restore(std::uint32_t){}
static struct {unsigned config;} usb{1};
#if defined(FMER_UAC_BASELINE)
#include "original_uac.inc"
static void uac_pause() {}
#else
#include "current_uac.inc"
#endif

struct Result {unsigned under{},over{},minimum{},maximum{};};
static Result run(unsigned style,unsigned seed,bool pause,bool managed_pause) {
    std::memset(&uac,0,sizeof uac);ua_r=ua_w=0;uac_stream(1);uac.flowing=1;
    const std::uint64_t half=2901333,total=30000000000ull,never=~std::uint64_t{};
    std::uint64_t now=0,next_render=seed%1000000,publication=never,next_packet=1000000;
    std::uint64_t pause_at=10000000000ull;
    std::int32_t samples[256];std::uint32_t packet[46];
    std::fill_n(samples,256,12000);unsigned block_index=0;
    auto random=[&](){seed=seed*1664525u+1013904223u;return seed;};
    while(now<total) {
        now=std::min({next_render,publication,next_packet,total});
        if(now==total)break;
        // Model a native import replacing one DMA callback; DMA restarts only
        // after the measured2.777ms quiet apply, then a complete half elapses.
        if(now==next_render) {
            if(pause&&now>=pause_at) {
                if(managed_pause)uac_pause();
                publication=never;next_render=now+2777000+half;pause_at=never;
            } else {
                uac_render_start();
                const unsigned duration=style==0?200000:style==1?2144000:
                    style==2?((block_index/32)%2?2144000:200000):200000+random()%1977001;
                publication=now+duration;next_render=now+half;++block_index;
            }
        } else if(now==publication) {
            uac_tap(samples,128);publication=never;
        } else {
            uac_packet(packet);
            next_packet=(now/1000000+1)*1000000+random()%500000;
        }
        if(ua_w-ua_r>UA_N)return {~0u,~0u,0,0};
    }
    return {uac.underruns,uac.overruns,uac.fill_lo,uac.fill_hi};
}

int main() {
    unsigned failures=0,total_under=0;
    for(unsigned style=0;style<4;++style)for(unsigned seed=1;seed<=16;++seed) {
        const auto r=run(style,seed*54821,false,false);total_under+=r.under;
        if(r.under||r.over)++failures;
    }
    const auto unmarked=run(3,73,true,false),marked=run(3,73,true,true);
    std::cout<<"64 whole-block schedules: underruns="<<total_under<<" failures="<<failures
             <<"; unmarked restore="<<unmarked.under<<"; managed restore="<<marked.under<<'\n';
#if defined(FMER_UAC_BASELINE)
    // This negative control must reproduce the old whole-block starvation.
    return total_under&&unmarked.under?0:1;
#else
    if(!unmarked.under||marked.under||marked.over)++failures;
    // Explicit pause fades the last already-queued frame, never repeats it
    // forever, never charges the intentional mute to starvation counters.
    std::memset(&uac,0,sizeof uac);uac_stream(1);uac.flowing=uac.go=uac.feed=1;
    uac.last=static_cast<std::uint16_t>(12000)|(std::uint32_t(static_cast<std::uint16_t>(-12000))<<16);
    uac_pause();std::uint32_t packet[46];int previous=12000;unsigned seen=0;
    for(unsigned block=0;block<4;++block){unsigned n=uac_packet(packet);for(unsigned i=0;i<n;++i){
        const auto left=static_cast<std::int16_t>(packet[i]),right=static_cast<std::int16_t>(packet[i]>>16);
        if(left<0||left>previous||left!=-right)++failures;previous=left;++seen;
        if(seen>=64&&left)++failures;
    }}
    if(previous||uac.underruns||uac.pauses!=1||uac.pause_packets!=4)++failures;
    uac_render_start();
    if(uac.pause_active||!uac.go||ua_w-ua_r!=UA_PRIME)++failures;
    uac_packet(packet);
    if(uac.pause_packets!=4)++failures;
    std::cout<<"pause fade and finite ring: "<<(failures?"FAIL":"PASS")<<'\n';
    return failures?1:0;
#endif
}
