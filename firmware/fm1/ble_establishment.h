/* SPDX-License-Identifier: GPL-3.0-only
 * Original FMER scalar connection observations. No policy, retries, allocation,
 * logging, flash or MMIO writes. Full upstream BLE_DIAG stays disabled.
 */
#ifndef FMER_BLE_ESTABLISHMENT_H
#define FMER_BLE_ESTABLISHMENT_H
#include <stdint.h>
enum { FMER_BE_BEGIN,FMER_BE_INIT_HIT,FMER_BE_INIT_STALE,FMER_BE_CIND,
       FMER_BE_ANCHOR,FMER_BE_FIRST_EVENT,FMER_BE_FIRST_RX,FMER_BE_CLOSE,FMER_BE_STOP,
       FMER_BE_ADV_OPEN,FMER_BE_ADV_RX,FMER_BE_ADV_PATH,FMER_BE_PARAMETERS,
       FMER_BE_PERIPHERAL_SETUP,FMER_BE_EVENT_IRQ,FMER_BE_ZERO_EVENT,
       FMER_BE_RX_ENTRY,FMER_BE_HANDOFF,FMER_BE_AUDIO_DONE };
#define FMER_BE_FIELDS(X) \
 X(connection_serial) X(role) X(init_hits) X(init_stale) \
 X(cind_accepted) X(cind_rejected) X(last_cind_reject) \
 X(setup_us) X(anchor_adjust) X(anchor_adjust_max) X(anchor_late) \
 X(first_event) X(first_event_us) X(first_rx_event) X(first_rx_us) \
 X(close_reason) X(close_by) X(close_elapsed_us) \
 X(stop_count) X(stop_path) X(stop_wait_us) X(stop_timeouts) \
 X(interval) X(win_size) X(win_offset) X(peripheral_setup_path) \
 X(peripheral_irq_setup_us) X(peripheral_rx_setup_us) \
 X(event_irq_count) X(zero_event_count) X(first_zero_event_us) \
 X(handoff_begin_us) X(state7_published_us) X(interval_published_us) \
 X(audio_halves_rx) X(audio_halves_begin) X(audio_halves_state7) \
 X(audio_halves_interval) X(audio_halves_done) X(audio_last_us_done)
#define FMER_BE_MEMBER(name) uint32_t name;
static volatile struct { FMER_BE_FIELDS(FMER_BE_MEMBER) } fmer_ble_est;
#undef FMER_BE_MEMBER
/* Last advertising RX IRQ is only a time observation. When the event fallback
 * discovers a packet, it may refer to a preceding packet; path2 says so. */
static uint32_t fmer_be_adv_rx_ticks,fmer_be_adv_rx_seen,fmer_be_adv_path,fmer_be_adv_audio;
/* Pending advertising observations are published only for an accepted incoming
 * connection. DMA can update adjacent CB words between reads; these are raw,
 * non-atomic observations, not a packet-completion or channel decoder. */
static uint32_t fmer_be_rx_pending[10],fmer_be_rx_pending_seen;
static volatile uint32_t fmer_be_rx_last[10],fmer_be_rx_last_seen;
static inline void fmer_ble_rx_clear(void) { fmer_be_rx_pending_seen=0; }
static inline void fmer_ble_rx_record(uint32_t stage,uint32_t elapsed,uint32_t tog_cntl,
                                    uint32_t stat_hdr,uint32_t len_ch,uint32_t adv_ifs)
{
    uint32_t base=stage*5u;
    if(stage>1u)return;
    if(!stage)fmer_be_rx_pending_seen=0;
    fmer_be_rx_pending[base]=elapsed;fmer_be_rx_pending[base+1u]=tog_cntl;
    fmer_be_rx_pending[base+2u]=stat_hdr;fmer_be_rx_pending[base+3u]=len_ch;
    fmer_be_rx_pending[base+4u]=adv_ifs;
    fmer_be_rx_pending_seen|=1u<<stage;
}
#define BLE_EST_RX(stage,elapsed,tog,stat,len,adv) fmer_ble_rx_record((stage),(elapsed),(tog),(stat),(len),(adv))
#define BLE_EST_RX_CLEAR() fmer_ble_rx_clear()
static inline void fmer_ble_est_record(uint32_t kind,uint32_t a,uint32_t b,uint32_t c)
{
    switch(kind){
    case FMER_BE_BEGIN:
        fmer_ble_est.connection_serial++;fmer_ble_est.role=a;
        { uint32_t i;fmer_be_rx_last_seen=a==1u&&(fmer_be_rx_pending_seen&2u)?fmer_be_rx_pending_seen:0u;
          for(i=0;i<5u;i++){
              fmer_be_rx_last[i]=(fmer_be_rx_last_seen&1u)?fmer_be_rx_pending[i]:0u;
              fmer_be_rx_last[i+5u]=(fmer_be_rx_last_seen&2u)?fmer_be_rx_pending[i+5u]:0u;
          }
          fmer_ble_rx_clear(); }
        fmer_ble_est.setup_us=fmer_ble_est.anchor_adjust=0;
        fmer_ble_est.first_event=fmer_ble_est.first_rx_event=65535u;
        fmer_ble_est.first_event_us=fmer_ble_est.first_rx_us=0;
        fmer_ble_est.close_reason=fmer_ble_est.close_by=fmer_ble_est.close_elapsed_us=0;
        fmer_ble_est.interval=fmer_ble_est.win_size=fmer_ble_est.win_offset=0;
        fmer_ble_est.peripheral_setup_path=fmer_ble_est.peripheral_irq_setup_us=0;
        fmer_ble_est.peripheral_rx_setup_us=fmer_ble_est.first_zero_event_us=0xffffffffu;
        fmer_ble_est.event_irq_count=fmer_ble_est.zero_event_count=0;
        fmer_ble_est.handoff_begin_us=fmer_ble_est.state7_published_us=fmer_ble_est.interval_published_us=0xffffffffu;
        fmer_ble_est.audio_halves_rx=fmer_ble_est.audio_halves_begin=fmer_ble_est.audio_halves_state7=0xffffffffu;
        fmer_ble_est.audio_halves_interval=fmer_ble_est.audio_halves_done=fmer_ble_est.audio_last_us_done=0xffffffffu;
        if(a==1u&&fmer_be_adv_path==1u)fmer_ble_est.audio_halves_rx=fmer_be_adv_audio;
        break;
    case FMER_BE_INIT_HIT:fmer_ble_est.init_hits++;break;
    case FMER_BE_INIT_STALE:fmer_ble_est.init_stale++;break;
    case FMER_BE_CIND:
        if(a)fmer_ble_est.cind_rejected++;else fmer_ble_est.cind_accepted++;
        fmer_ble_est.last_cind_reject=a;break;
    case FMER_BE_ANCHOR:
        fmer_ble_est.setup_us=a;fmer_ble_est.anchor_adjust=b;
        if(b>fmer_ble_est.anchor_adjust_max)fmer_ble_est.anchor_adjust_max=b;
        if(c)fmer_ble_est.anchor_late++;
        break;
    case FMER_BE_FIRST_EVENT:fmer_ble_est.first_event=a;fmer_ble_est.first_event_us=b;break;
    case FMER_BE_FIRST_RX:fmer_ble_est.first_rx_event=a;fmer_ble_est.first_rx_us=b;break;
    case FMER_BE_CLOSE:
        fmer_ble_est.close_reason=a;fmer_ble_est.close_by=b;fmer_ble_est.close_elapsed_us=c;break;
    case FMER_BE_STOP:
        fmer_ble_est.stop_count++;fmer_ble_est.stop_path=a;fmer_ble_est.stop_wait_us=b;
        if(b>=c)fmer_ble_est.stop_timeouts++;
        break;
    case FMER_BE_ADV_OPEN:fmer_be_adv_rx_seen=fmer_be_adv_path=0;fmer_be_adv_audio=0xffffffffu;fmer_ble_rx_clear();break;
    case FMER_BE_ADV_RX:fmer_be_adv_rx_ticks=a;fmer_be_adv_rx_seen=1;break;
    case FMER_BE_ADV_PATH:fmer_be_adv_path=a;break;
    case FMER_BE_PARAMETERS:
        fmer_ble_est.interval=a;fmer_ble_est.win_size=b;fmer_ble_est.win_offset=c;break;
    case FMER_BE_PERIPHERAL_SETUP:
        fmer_ble_est.peripheral_setup_path=fmer_be_adv_path;
        fmer_ble_est.peripheral_irq_setup_us=a;
        if(fmer_be_adv_rx_seen&&c)fmer_ble_est.peripheral_rx_setup_us=(b-fmer_be_adv_rx_ticks)/c;
        break;
    case FMER_BE_EVENT_IRQ:fmer_ble_est.event_irq_count++;break;
    case FMER_BE_ZERO_EVENT:
        if(!fmer_ble_est.zero_event_count)fmer_ble_est.first_zero_event_us=a;
        fmer_ble_est.zero_event_count++;break;
    case FMER_BE_RX_ENTRY:fmer_be_adv_audio=a;break;
    case FMER_BE_HANDOFF:
        if(c==0u){fmer_ble_est.handoff_begin_us=a;fmer_ble_est.audio_halves_begin=b;}
        else if(c==1u){fmer_ble_est.state7_published_us=a;fmer_ble_est.audio_halves_state7=b;}
        else if(c==2u){fmer_ble_est.interval_published_us=a;fmer_ble_est.audio_halves_interval=b;}
        break;
    case FMER_BE_AUDIO_DONE:fmer_ble_est.audio_halves_done=a;fmer_ble_est.audio_last_us_done=b;break;
    }
}
#define BLE_EST_RECORD(kind,a,b,c) fmer_ble_est_record((kind),(a),(b),(c))
#define FMER_BLE_ESTABLISHMENT_WORDS 42u
/* Caller holds only radio interrupts for a coherent copy. Reads never clear
 * counters. Role0/serial0 means no connection; first-event/RX65535 means no
 * observation on the latest connection. Times wrap as unsigned32 values.
 * Handoff times are relative to the servicing RX/event ISR entry. The audio
 * half counter counts completed renders, not pending IRQs. Time and counter
 * reads are deliberately independent/preemptible: a boundary-crossing audio
 * IRQ may appear on either adjacent snapshot. No observer locks interrupts.
 * UINT32_MAX means unobserved, including RX-half count for the event fallback.
 * Columns0/14 and all register publication ordering remain unchanged. */
static void fmer_ble_establishment_copy(uint32_t words[FMER_BLE_ESTABLISHMENT_WORDS],uint32_t available)
{
    uint32_t i=2;words[0]=6;words[1]=available?1u:0u;
#define FMER_BE_COPY(name) words[i++]=fmer_ble_est.name;
    FMER_BE_FIELDS(FMER_BE_COPY)
#undef FMER_BE_COPY
    if(!words[2]){words[13]=words[15]=65535u;words[29]=words[32]=0xffffffffu;for(i=33;i<42u;i++)words[i]=0xffffffffu;}
}
#undef FMER_BE_FIELDS
#define FMER_BLE_RX_OBSERVATION_WORDS 16u
static void fmer_ble_rx_observation_copy(uint32_t words[FMER_BLE_RX_OBSERVATION_WORDS],uint32_t available)
{
    uint32_t i;words[0]=1u;words[1]=available?1u:0u;
    words[2]=fmer_ble_est.connection_serial;words[3]=fmer_ble_est.role;words[4]=fmer_be_rx_last_seen;
    for(i=0;i<10u;i++)words[i+5u]=fmer_be_rx_last[i];
    words[15]=0u;
}
#endif
