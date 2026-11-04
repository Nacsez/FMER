// SPDX-License-Identifier: GPL-3.0-only
#include <cstdint>
#include <cstdio>
#include "../firmware/fm1/audio_observation.h"
static unsigned failures;
static void check(bool value,const char *name){if(!value){std::printf("FAIL: %s\n",name);++failures;}}
int main(){
    volatile fmer_audio_observation_t r{};
    fmer_audio_observation_record(&r,1000,10600,51400,53800,123,127u|(4u<<8)|(1u<<16),7,7);
    check(r.total==52800&&r.event==9600&&r.dsp==40800&&r.post==2400,"one block partitions exactly");
    check(r.event+r.dsp+r.post==r.total,"raw ticks preserve sub-microsecond precision");
    check(r.half==123&&r.requested==7&&r.applied==7&&r.flags==(127u|(4u<<8)|(1u<<16)),"same-half context retained");
    fmer_audio_observation_record(&r,0xfffffff0u,0x10u,0x30u,0x50u,0,FMER_AUDIO_OBS_DSP,8,7);
    check(r.total==96&&r.event==32&&r.dsp==32&&r.post==32,"timer wrap uses unsigned phase differences");
    check(r.requested==8&&r.applied==7&&r.half==0,"counter wrap and unadopted generation remain visible");
    fmer_audio_observation_record(&r,100,100,100,340,7,FMER_AUDIO_OBS_USB_TAP,2,2);
    check(r.total==240&&r.event==0&&r.dsp==0&&r.post==240,"safe branch assigns unrendered work to post");
    check(!(r.flags&FMER_AUDIO_OBS_DSP),"safe branch never claims DSP rendering");
    check(sizeof(fmer_audio_observation_t)==32,"fixed32-byte record");
    std::printf("Audio block observation: %s\n",failures?"FAILED":"all passed");
    return failures?1:0;
}
