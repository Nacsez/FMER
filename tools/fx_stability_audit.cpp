// SPDX-License-Identifier: GPL-3.0-only
// Offline stability audit, not a target CPU or perceptual-audio qualification.
// Every permutation receives a four-part, broadband phrase, live edits, then
// silence without a reset. CSV preserves actual tail levels rather than hiding
// intentional long ambience behind a hard gate. Panic/reset is checked last.
#include "../core/effects.hpp"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <vector>

namespace {
constexpr unsigned rate=44100, excitation_seconds=3;
constexpr float pi=3.14159265358979323846f;
std::vector<float> phrase() {
    std::vector<float> signal(rate*excitation_seconds);
    std::uint32_t random=0x736u;
    for(unsigned frame=0;frame<signal.size();++frame) {
        const float time=float(frame)/rate;
        const float beat=std::fmod(time,.25f), half=std::fmod(time,.5f);
        random^=random<<13;random^=random>>17;random^=random<<5;
        const float noise=float(random&65535u)/32767.5f-1.f;
        const float kick=.42f*std::exp(-beat*35)*std::sin(2*pi*(48*beat+8*(1-std::exp(-beat*40))));
        const float snare=half>.25f?.18f*noise*std::exp(-(half-.25f)*25):0.f;
        const float bass=.13f*std::sin(2*pi*float(55+((frame/(rate/4))%4)*11)*time);
        const float lead=.14f*std::sin(2*pi*440*time+3*std::sin(2*pi*663*time));
        signal[frame]=kick+snare+bass+lead;
    }
    return signal;
}

struct Result { float last_peak{},tail_begin_peak{},early_peak{},peak{},state{};double early_energy{},late_energy{};std::uint64_t sanitized{},limited{};bool passed{true}; };

Result run(fmer::Effects& effect,const std::vector<float>& input,
           const std::array<fmer::EffectKind,6>& order,unsigned index,bool long_delay) {
    fmer::EffectParameters target;
    target.order=order;target.drive=target.delay=target.reverb=target.chorus=target.phaser=1;
    target.feedback=.85f;target.reverb_decay=target.resonance=target.chorus_depth=target.phaser_depth=1;
    target.chorus_rate_hz=1;target.phaser_rate_hz=6;
    target.delay_ms=long_delay?1000.f:20.f;
    target.reverb_model=static_cast<fmer::ReverbModel>(index%4);
    target.delay_model=static_cast<fmer::DelayModel>((index/4)%2);
    target.filter_mode=static_cast<fmer::FilterMode>((index/8)%3);
    constexpr float cutoffs[]={20,80,1300,7000,20000};
    target.cutoff_hz=cutoffs[(index/24)%5];
    effect.reset();Result result;
    result.passed=effect.set_parameters(target);
    std::array<float,128> block{};
    const unsigned seconds=long_delay?95:35, total=seconds*rate;
    unsigned edit=0;
    for(unsigned frame=0;frame<total;) {
        // All orders finish with their declared target. Before the input ends,
        // disturb the coefficient/ring/order state through 12 rapid edits.
        if(frame<rate && frame>=edit*rate/12) {
            auto p=target;
            p.reverb_model=static_cast<fmer::ReverbModel>(edit%4);
            p.delay_model=static_cast<fmer::DelayModel>(edit%2);
            p.filter_mode=static_cast<fmer::FilterMode>(edit%3);
            p.cutoff_hz=cutoffs[edit%5];p.delay_ms=20.f+float(edit%4)*210.f;
            std::rotate(p.order.begin(),p.order.begin()+edit%6,p.order.end());
            result.passed&=effect.set_parameters(p);++edit;
        } else if(frame>=rate && edit==12) {
            result.passed&=effect.set_parameters(target);++edit;
        }
        const unsigned count=std::min<unsigned>(block.size(),total-frame);
        for(unsigned i=0;i<count;++i)block[i]=frame+i<input.size()?input[frame+i]:0.f;
        effect.process(block.data(),count);
        for(unsigned i=0;i<count;++i) {
            const float value=block[i],level=std::abs(value);const unsigned at=frame+i;
            result.passed&=std::isfinite(value)&&level<=fmer::Effects::output_ceiling;
            result.peak=std::max(result.peak,level);
            if(at>=3*rate&&at<4*rate)result.tail_begin_peak=std::max(result.tail_begin_peak,level);
            if(at>=(seconds-16)*rate&&at<(seconds-8)*rate){result.early_energy+=double(value)*value;result.early_peak=std::max(result.early_peak,level);}
            if(at>=(seconds-8)*rate)result.late_energy+=double(value)*value;
            if(at>=(seconds-1)*rate)result.last_peak=std::max(result.last_peak,level);
        }
        frame+=count;
    }
    const auto stats=effect.stats();result.state=stats.tail_peak;result.sanitized=stats.sanitized_samples;result.limited=stats.limited_samples;
    // Maximum 1 s/.85 feedback can legitimately take over 50 s to lose 60 dB.
    // Give those cases 92 s of free decay. A bounded but non-decaying oscillator
    // must still fail even when the output limiter keeps it below full scale.
    result.passed&=!result.sanitized&&!stats.rejected_parameters&&!stats.rejected_buffers;
    result.passed&=result.last_peak<.0001f;
    // Compare energy only above -120 dBFS RMS. Float/compact-delay residuals
    // below that floor need not satisfy an arbitrary per-window slope; the
    // independent -80 dBFS peak gate still applies to every case.
    result.passed&=result.late_energy/(8*rate)<1e-12||result.late_energy<result.early_energy*.25;
    effect.reset();block.fill(0);effect.process(block.data(),block.size());
    result.passed&=std::all_of(block.begin(),block.end(),[](float v){return v==0;});
    return result;
}
}

int main() {
    const auto input=phrase();fmer::Effects effect;
    std::array<fmer::EffectKind,6> order{{fmer::EffectKind::filter,fmer::EffectKind::reverb,fmer::EffectKind::delay,fmer::EffectKind::drive,fmer::EffectKind::chorus,fmer::EffectKind::phaser}};
    unsigned index=0,failures=0;float worst=0;double seconds=0;
    std::cout<<std::setprecision(9)<<"case,order,long_delay,reverb_model,delay_model,filter_mode,cutoff_hz,output_peak,first_tail_peak,final_second_peak,earlier_8s_energy,final_8s_energy,state_peak,sanitized,limited,pass\n";
    do {
        for(unsigned extended=0;extended<(index%30==0?2u:1u);++extended) {
            const auto result=run(effect,input,order,index,extended!=0);
            seconds+=extended?95:35;worst=std::max(worst,result.last_peak);if(!result.passed)++failures;
            std::cout<<index<<',';for(auto kind:order)std::cout<<unsigned(kind);
            constexpr unsigned cutoffs[]={20,80,1300,7000,20000};
            std::cout<<','<<extended<<','<<index%4<<','<<(index/4)%2<<','<<(index/8)%3<<','<<cutoffs[(index/24)%5]
              <<','<<result.peak<<','<<result.tail_begin_peak<<','<<result.last_peak<<','<<result.early_energy<<','<<result.late_energy<<','<<result.state<<','<<result.sanitized<<','<<result.limited<<','<<result.passed<<'\n';
        }
        if(++index%30==0)std::cerr<<"FX audit "<<index<<"/720 orders; failures="<<failures<<'\n';
    } while(std::next_permutation(order.begin(),order.end()));
    std::cerr<<"FX audit complete: "<<index<<" orders, "<<seconds<<" rendered seconds, worst final peak="<<worst<<", failures="<<failures<<'\n';
    return failures?1:0;
}
