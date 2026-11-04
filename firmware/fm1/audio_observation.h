/* SPDX-License-Identifier: GPL-3.0-only
 * Bounded same-block timing record. Caller owns IRQ exclusion for main reads.
 * Existing timestamps only; no hardware, allocation or musical-state changes.
 */
#ifndef FMER_AUDIO_OBSERVATION_H
#define FMER_AUDIO_OBSERVATION_H
#include <stdint.h>
enum { FMER_AUDIO_OBS_DSP=1u, FMER_AUDIO_OBS_CONTROLS=2u,
       FMER_AUDIO_OBS_PATTERN=4u, FMER_AUDIO_OBS_NATIVE=8u,
       FMER_AUDIO_OBS_SCOPE=16u, FMER_AUDIO_OBS_USB_TAP=32u,
       FMER_AUDIO_OBS_USB_ACTIVE=64u };
typedef struct { uint32_t total,event,dsp,post,half,flags,requested,applied; } fmer_audio_observation_t;
static inline void fmer_audio_observation_record(volatile fmer_audio_observation_t *out,
    uint32_t start,uint32_t render,uint32_t dsp,uint32_t end,uint32_t half,
    uint32_t flags,uint32_t requested,uint32_t applied)
{
    out->total=end-start;out->event=render-start;out->dsp=dsp-render;out->post=end-dsp;
    out->half=half;out->flags=flags;out->requested=requested;out->applied=applied;
}
#endif
