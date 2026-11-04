#include "effects.hpp"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <limits>
#include <stdexcept>

// Optional before/after optimization probe. Compare complete output files
// using one compiler/arithmetic profile; never infer host/board PCM identity.
int main(int argc,char** argv) {
    if(argc!=2)return 2;
    try {
        std::ofstream out(argv[1],std::ios::binary);
        if(!out)throw std::runtime_error("output unavailable");
        fmer::EffectParameters p;
        std::array<float,257> audio{};
        constexpr unsigned chunks[]{1,17,63,64,65,127,128,257};
        // Exercise the full musical rate range, values adjacent to endpoints,
        // and rates that do not have an exact binary representation.
        const float chorus_rates[]{.1f,.10000001f,.173f,.33333334f,.57f,.99999994f,1.f};
        const float phaser_rates[]{.5f,.50000006f,.731f,1.3333334f,2.791f,5.9999995f,6.f};
        unsigned scenario=0;std::uint64_t frames=0;
        do {
            fmer::Effects fx;
            p.cutoff_hz=1700;p.resonance=.82f;p.filter_mode=static_cast<fmer::FilterMode>(scenario%3);
            p.reverb_model=static_cast<fmer::ReverbModel>(scenario%4);p.reverb_decay=.8f;
            p.delay_model=static_cast<fmer::DelayModel>(scenario%2);p.delay_ms=20;
            p.drive=.4f;p.delay=.7f;p.reverb=.8f;p.chorus=.75f;p.phaser=.65f;
            // Scenario zero retains the constructor defaults before any rate edit.
            if(scenario){p.chorus_rate_hz=chorus_rates[scenario%7];p.phaser_rate_hz=phaser_rates[(scenario/7)%7];}
            if(!fx.set_parameters(p))throw std::runtime_error("invalid fixture");
            std::uint32_t noise=719;unsigned absolute=0;
            for(unsigned block=0;block<128;++block) {
                if(block==37){p.cutoff_hz=8000;p.resonance=.15f;p.delay_ms=47;if(!fx.set_parameters(p))return 3;}
                if(block==71){p.reverb=0;p.chorus=0;if(!fx.set_parameters(p))return 3;}
                if(block==79){p.reverb=.9f;p.chorus=.7f;if(!fx.set_parameters(p))return 3;}
                if(block==13 || block==41 || block==77 || block==100) {
                    p.chorus_rate_hz=chorus_rates[(scenario+block)%7];
                    p.phaser_rate_hz=phaser_rates[(scenario+block/3)%7];
                    if(!fx.set_parameters(p))return 3;
                }
                if(block==19 && !fx.set_parameters(p))return 3; // unchanged accepted settings
                if(block==53) {
                    auto invalid=p;invalid.chorus_rate_hz=std::numeric_limits<float>::quiet_NaN();
                    if(fx.set_parameters(invalid))return 3;
                }
                if(block==87) {
                    auto invalid=p;invalid.phaser_rate_hz=6.01f;
                    if(fx.set_parameters(invalid))return 3;
                }
                if(block==95)fx.reset();
                const auto count=chunks[block%8];
                for(unsigned i=0;i<count;++i) {
                    noise=noise*1664525u+1013904223u;
                    audio[i]=block>111?0.f:(static_cast<float>(noise>>8)/16777216.f-.5f)*.2f;
                    if(absolute++%2003==0)audio[i]+=.4f;
                }
                // Input fault sanitation stays observable, including its counters.
                if(block==105)audio[0]=std::numeric_limits<float>::quiet_NaN();
                fx.process(audio.data(),count);
                for(unsigned i=0;i<count;++i)if(!std::isfinite(audio[i]))return 4;
                out.write(reinterpret_cast<const char*>(audio.data()),count*sizeof(float));
                const auto m=fx.meters();const std::uint64_t stats[]{m.processed_frames,m.rejected_parameters,m.rejected_buffers,m.sanitized_samples,m.clipped_samples,m.limited_samples,m.guarded_samples};
                out.write(reinterpret_cast<const char*>(stats),sizeof(stats));
                const float peaks[]{m.peak_input,m.peak_output};out.write(reinterpret_cast<const char*>(peaks),sizeof(peaks));
                out.write(reinterpret_cast<const char*>(fx.activity().data()),6*sizeof(float));frames+=count;
            }
            ++scenario;
        }while(std::next_permutation(p.order.begin(),p.order.end()));
        // Exhaustive canonical reverb catalog plus nearest representable
        // arbitrary API values. The same probe is compiled with the original
        // source and the optimized source; neither output is its own oracle.
        fmer::Effects catalog;
        unsigned reverb_cases=0;
        for(unsigned model=0;model<4;++model)for(unsigned percent=0;percent<=100;++percent) {
            const float canonical=static_cast<float>(percent)*.01f;
            const float decays[]{canonical,std::nextafter(canonical,0.f),std::nextafter(canonical,1.f)};
            for(float decay:decays) {
                catalog.reset();
                if(percent%11==0 && !catalog.init())return 3;
                fmer::EffectParameters selected;selected.reverb=1;selected.reverb_decay=decay;
                selected.reverb_model=static_cast<fmer::ReverbModel>(model);
                if(!catalog.set_parameters(selected))return 3;
                std::uint32_t noise=719;
                for(unsigned block=0;block<128;++block) {
                    if(block==7) {
                        auto bad=selected;bad.reverb_decay=std::numeric_limits<float>::quiet_NaN();
                        if(catalog.set_parameters(bad) || catalog.init(48000))return 3;
                        bad=selected;bad.reverb_model=static_cast<fmer::ReverbModel>(4);
                        if(catalog.set_parameters(bad))return 3;
                    }
                    // Noncanonical floats must remain fully supported after
                    // a cached selection, including a live model change.
                    if(block==65) {
                        selected.reverb_decay=.1234567f;
                        selected.reverb_model=static_cast<fmer::ReverbModel>((model+1)%4);
                        if(!catalog.set_parameters(selected))return 3;
                    }
                    for(unsigned i=0;i<128;++i) {
                        noise=noise*1664525u+1013904223u;
                        audio[i]=(block<8 || (block>=65 && block<73))?
                            (static_cast<float>(noise>>8)/16777216.f-.5f)*.15f:0.f;
                    }
                    if(block==0)audio[0]+=.3f;
                    catalog.process(audio.data(),128);
                    for(unsigned i=0;i<128;++i)if(!std::isfinite(audio[i]))return 4;
                    out.write(reinterpret_cast<const char*>(audio.data()),128*sizeof(float));
                    const auto m=catalog.meters();
                    const std::uint64_t stats[]{m.processed_frames,m.rejected_parameters,m.rejected_buffers,m.sanitized_samples,m.clipped_samples,m.limited_samples,m.guarded_samples};
                    out.write(reinterpret_cast<const char*>(stats),sizeof(stats));
                    const float peaks[]{m.peak_input,m.peak_output};
                    out.write(reinterpret_cast<const char*>(peaks),sizeof(peaks));
                    out.write(reinterpret_cast<const char*>(catalog.activity().data()),6*sizeof(float));
                    frames+=128;
                }
                ++reverb_cases;
            }
        }
        out.close();if(!out)return 5;
        std::cout<<scenario<<" FX orders; "<<reverb_cases<<" canonical/adjacent reverb cases; "
                 <<frames<<" exact samples plus counters/activity\n";
        return 0;
    }catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
}
