/* SPDX-License-Identifier: GPL-3.0-only
 * Original FMER bridge for the separately attributed source-only radio.
 * Include once, after FMER's IRQ/time/guard HAL. Experimental; off by default.
 * No heap, flash writes, audio rendering or logging in a BLE interrupt.
 */
#pragma once
#if defined(FMER_EXPERIMENTAL_BLE) && FMER_EXPERIMENTAL_BLE
#define BLE_DEVICE_NAME "FMER"
/* First qualification is an unencrypted FMER pair. Unsupported security is
 * reported as NEED_PAIR; never pretend an unauthenticated link is bonded. */
#define BLE_CENTRAL 3
#define BLE_DIAG 0
#define BLE_BARRIER() RING_PUBLISH()
#define BLE_BB_EXTERNAL 1
#include "ble_establishment.h"
#include "ble_stack.c"
#undef bb
#define FMER_BLE_BARRIER() RING_PUBLISH()
#include "ble_bridge_queue.h"

struct fmer_ble_storage {
    struct fmer_ble_queue in, out;
    struct ble_scan_tab scan;
    struct ble_bb baseband;
};
static struct fmer_ble_storage *fmer_ble_storage;
static volatile uint32_t fmer_ble_rx_lost, fmer_ble_tx_lost, fmer_ble_session;
static volatile uint8_t fmer_ble_linked, fmer_ble_ready;
/* Set by the radio callback even when READY and loss occur between UI polls. */
static volatile uint8_t fmer_ble_had_ready;
static volatile uint8_t fmer_ble_abort;
static uint8_t fmer_ble_initialized, fmer_ble_failed, fmer_ble_enabled;
static uint32_t fmer_ble_scan_age_ms;

BLE_API int ble_app_midi_peek(uint32_t *packet, uint32_t *ms) {
    struct fmer_ble_event event;
    if(!fmer_ble_storage||!fmer_ble_ready||fmer_ble_abort)return 0;
    if(!fmer_ble_queue_peek(&fmer_ble_storage->out,fmer_ble_session,&event))return 0;
    *packet=event.packet;*ms=event.timestamp_ms;return 1;
}
BLE_API void ble_app_midi_pop(void) {
    if(fmer_ble_storage)fmer_ble_queue_pop(&fmer_ble_storage->out);
}
BLE_API void ble_app_midi_in(uint32_t packet,uint16_t ts,uint16_t last_ts) {
    /* Preserve wire timestamps for diagnostics. Board scheduling owns the
     * local clock mapping; do not reinterpret a peer clock as uptime. */
    (void)last_ts;
    if(!fmer_ble_storage||!fmer_ble_enabled||fmer_ble_abort)return;
    if(!fmer_ble_queue_put(&fmer_ble_storage->in,fmer_ble_session,packet,ts)){
        fmer_ble_rx_lost++;fmer_ble_session++;
    }
}
BLE_API void ble_app_state(void) {
    uint8_t linked=(uint8_t)ble_connected(), ready=(uint8_t)(fmer_ble_enabled&&ble_midi_ready());
    if(ready)fmer_ble_had_ready=1;
    if(fmer_ble_linked!=linked||fmer_ble_ready!=ready){
        /* Audio can preempt this lower-priority callback. Close publication
         * before changing generations, and reopen only when it is complete. */
        fmer_ble_ready=0;RING_PUBLISH();fmer_ble_session++;RING_PUBLISH();
    }
    fmer_ble_linked=linked;fmer_ble_ready=ready;
}

/* Main/boot only, before audio and guard locking. Does not start advertising.
 * Address comes from the board's checked per-boot RNG, not a shared constant
 * or a guessed identity/calibration address. No durable pairing is claimed.
 * The bounded RF calibration touches registers only, never SDK VM flash. */
static int fmer_ble_prepare(const uint8_t address[6],void *(*allocate)(uint32_t)) {
    static const __attribute__((section(".ram_text.rf_probe_data"),aligned(4))) struct ble_rf_trims trims={{0x0B,0x0B},{1,7,4,7,11,1,7},{0},{0}};
    uint32_t f,i,top_locked,any=0,all=0xFFu;
    if(fmer_ble_initialized)return !fmer_ble_failed;
    fmer_ble_initialized=1;
    if(!address){fmer_ble_failed=1;return 0;}
    for(i=0;i<5u;i++){any|=address[i];all&=address[i];}
    any|=address[5]&0x3Fu;all&=(address[5]&0x3Fu)|0xC0u;
    if((address[5]&0xC0u)!=0xC0u||!any||all==0xFFu){fmer_ble_failed=1;return 0;}
    if(!allocate||(fmer_ble_storage=(struct fmer_ble_storage*)allocate(sizeof *fmer_ble_storage))==0 ||
        ((uintptr_t)fmer_ble_storage&3u)){
        fmer_ble_failed=1;return 0;
    }
    ble_zero((uint8_t*)fmer_ble_storage,sizeof *fmer_ble_storage);
    ble_bb_external=&fmer_ble_storage->baseband;
    fm1_ble_crumb_boot();
    ble_init(address,1);
    f=fm1_icfg();fm1_irq_off();top_locked=FM1_C0_WR_LIMIT_EN&4u;
    fm1_guard_unlock_top();ble_hw_wl82_attach();
    /* Boot still has USB/UART/timer/audio vectors to attach. Restore the
     * caller's protection state; do not prematurely close its setup window. */
    if(top_locked)fm1_guard_lock_top();
    fm1_icfg_set(f);if(f&0x200u)fm1_irq_on();
    fm1_rf_cal_on=1;
    ble_hw_wl82_start(&trims);
    fmer_ble_failed=(uint8_t)(fm1_ble_rf_stat.bad_op || fm1_ble_rf_stat.bbp_timeouts ||
        fm1_ble_rf_stat.spi_timeouts || fm1_rfc_scan_rc || fm1_rfc_trim_rc);
    return !fmer_ble_failed;
}
/* Main only. The IRQ pair is held while manipulating link-layer state. */
static int fmer_ble_set_enabled(int enabled) {
    if(!fmer_ble_initialized||fmer_ble_failed)return 0;
    fm1_ble_irqs_hold(1);
    /* A requested disconnect finishes at a radio event. Do not re-open the
     * old MIDI subscription while its termination is pending. */
    if(enabled&&fmer_ble_linked&&!fmer_ble_enabled){fm1_ble_irqs_hold(0);return 0;}
    if(enabled){fmer_ble_abort=0;fmer_ble_enabled=1;ble_enable(1);}
    else {
        /* Release only this input generation immediately, even if no more
         * RF events arrive. USB/TRS owners are handled independently. */
        if(fmer_ble_enabled||fmer_ble_ready){
            fmer_ble_ready=0;RING_PUBLISH();fmer_ble_session++;RING_PUBLISH();
        }
        fmer_ble_enabled=0;
        /* scan_want survives upstream enable(0); cancel before disabling so
         * CONNECTING also becomes IDLE instead of retaining a stale intent. */
        ble_ll_scan(0);ble_central_cancel();ble_enable(0);
    }
    fm1_ble_irqs_hold(0);
    return 1;
}
/* With radio IRQs held and scanning stopped, discard bounded old reports.
 * Otherwise a previous search can repopulate a new table with fresh times. */
static void fmer_ble_clear_scan(void) {
    uint8_t pdu[40];uint16_t rssi;uint32_t limit=BLE_SCAN_RING;
    while(limit-- && ble_ll_scan_take(pdu,&rssi)){}
    ble_scan_clear(&fmer_ble_storage->scan);
}
static int fmer_ble_set_scan(int enabled) {
    if(!fmer_ble_initialized||fmer_ble_failed||!fmer_ble_storage)return 0;
    fm1_ble_irqs_hold(1);
    if(enabled&&(!fmer_ble_enabled||fmer_ble_linked||ble_central_state()!=BLE_CS_IDLE)){
        fm1_ble_irqs_hold(0);return 0;
    }
    if(enabled){ble_ll_scan(0);fmer_ble_clear_scan();}
    ble_ll_scan(enabled);fm1_ble_irqs_hold(0);
    return 1;
}
/* Only explicit new operations clear the readiness history. Reusing the
 * advertising primitive during a bounded retry must retain this latch. */
static void fmer_ble_new_operation(void) {
    fm1_ble_irqs_hold(1);
    fmer_ble_had_ready=fmer_ble_ready?1u:0u;
    fm1_ble_irqs_hold(0);
}
/* Explicit menu actions. No role switch silently drops an established link:
 * Disconnect/Off first, then wait for linked to clear before the next action.
 * The board controller owns search/connect deadlines and musical settings. */
static int fmer_ble_disconnect(void) {return fmer_ble_set_enabled(0);}
static int fmer_ble_discoverable(void) {
    if(!fmer_ble_initialized||fmer_ble_failed||!fmer_ble_storage)return 0;
    fm1_ble_irqs_hold(1);
    if(fmer_ble_linked){fm1_ble_irqs_hold(0);return 0;}
    ble_ll_scan(0);ble_central_cancel();
    fmer_ble_abort=0;fmer_ble_enabled=1;ble_enable(1);
    fm1_ble_irqs_hold(0);return 1;
}
static int fmer_ble_find(void) {
    if(!fmer_ble_initialized||fmer_ble_failed||!fmer_ble_storage)return 0;
    fm1_ble_irqs_hold(1);
    if(fmer_ble_linked){fm1_ble_irqs_hold(0);return 0;}
    ble_ll_scan(0);ble_central_cancel();ble_enable(0);
    fmer_ble_clear_scan();ble_ll_scan(1);
    fmer_ble_abort=0;fmer_ble_enabled=1;ble_enable(1);
    fm1_ble_irqs_hold(0);return 1;
}
static void fmer_ble_service(uint32_t now_ms) {
    uint8_t pdu[40],n;uint16_t rssi;uint32_t limit=BLE_SCAN_RING;
    if(!fmer_ble_initialized||fmer_ble_failed)return;
    /* A lost outgoing note-off must not leave a peer sounding indefinitely.
     * Close the link instead of silently continuing with an incomplete stream.
     * This is main-loop work; the audio callback only raises the request. */
    if(fmer_ble_abort){
        fmer_ble_set_enabled(0);return;
    }
    while(limit-- && (n=ble_ll_scan_take(pdu,&rssi))!=0)
        ble_scan_add(&fmer_ble_storage->scan,pdu,n,rssi,now_ms);
    if(now_ms-fmer_ble_scan_age_ms>=1000u){fmer_ble_scan_age_ms=now_ms;ble_scan_age(&fmer_ble_storage->scan,now_ms);}
}
/* Snapshot a listed peer. Selection must retain its address; row numbers may
 * change when advertisements expire. Explicit address connect avoids that race. */
static int fmer_ble_get_peer(uint32_t row,uint8_t address[6],uint8_t *random,char name[17]) {
    uint8_t idx[BLE_SCAN_N];uint32_t n;
    const struct ble_found *entry;
    if(!fmer_ble_storage)return 0;
    n=ble_scan_list(&fmer_ble_storage->scan,idx);
    if(row>=n)return 0;
    entry=&fmer_ble_storage->scan.e[idx[row]];
    ble_cpy(address,entry->addr,6);*random=entry->addr_rand;
    ble_cpy((uint8_t*)name,(const uint8_t*)entry->name,17);name[16]=0;
    return 1;
}
static int fmer_ble_connect_peer(const uint8_t address[6],uint8_t random) {
    struct ble_peer peer;int result;
    if(!fmer_ble_initialized||fmer_ble_failed||!address||random>1u)return 0;
    ble_zero((uint8_t*)&peer,sizeof peer);ble_cpy(peer.addr,address,6);peer.addr_rand=random;
    fm1_ble_irqs_hold(1);
    if(!fmer_ble_enabled||fmer_ble_linked||ble_central_state()!=BLE_CS_IDLE){fm1_ble_irqs_hold(0);return 0;}
    /* On failure/loss return to discoverable, not an unbounded old search. */
    ble_ll_scan(0);result=ble_central_connect(&peer);fm1_ble_irqs_hold(0);
    return result;
}
/* Audio-owner producer only. No automatic forwarding of incoming MIDI. */
static int fmer_ble_send(uint32_t packet,uint32_t timestamp_ms) {
    if(!fmer_ble_storage||!fmer_ble_enabled||!fmer_ble_ready||fmer_ble_abort)return 0;
    if(!fmer_ble_queue_put(&fmer_ble_storage->out,fmer_ble_session,packet,timestamp_ms)){
        fmer_ble_tx_lost++;fmer_ble_abort=1;return 0;
    }
    return 1;
}
/* Audio owner checks this before draining input and releases source6 notes
 * when nonzero. Queue consumers discard old generations without modifying
 * the other side's index; USB/TRS/keyboard ownership stays untouched. */
static int fmer_ble_poll_session(uint32_t *known) {
    uint32_t current=fmer_ble_session;
    if(*known==current)return 0;
    *known=current;return 1;
}
static int fmer_ble_peek(struct fmer_ble_event *event) {
    return fmer_ble_storage && fmer_ble_queue_peek(&fmer_ble_storage->in,fmer_ble_session,event);
}
static int fmer_ble_receive(struct fmer_ble_event *event) {
    if(!fmer_ble_peek(event))return 0;
    fmer_ble_queue_pop(&fmer_ble_storage->in);return 1;
}
/* Main-loop diagnostic snapshot, never in audio. Values are individually
 * atomic counters, not a lock-held simultaneous RF snapshot. Layout schema1:
 * flags, generation, drops, queue fill, peers, hardware counters, calibration,
 * allocation size, central state/failure/code, interval, last reset breadcrumb. */
#define FMER_BLE_STATUS_WORDS 32u
static void fmer_ble_establishment_status(uint32_t words[FMER_BLE_ESTABLISHMENT_WORDS]) {
    fm1_ble_irqs_hold(1);
    fmer_ble_establishment_copy(words,fmer_ble_initialized&&!fmer_ble_failed);
    fm1_ble_irqs_hold(0);
}
static void fmer_ble_rx_observation_status(uint32_t words[FMER_BLE_RX_OBSERVATION_WORDS]) {
    fm1_ble_irqs_hold(1);
    fmer_ble_rx_observation_copy(words,fmer_ble_initialized&&!fmer_ble_failed);
    fm1_ble_irqs_hold(0);
}
static void fmer_ble_status(uint32_t words[FMER_BLE_STATUS_WORDS]) {
    uint8_t idx[BLE_SCAN_N];
    ble_zero((uint8_t*)words,FMER_BLE_STATUS_WORDS*sizeof *words);
    words[0]=1;
    words[1]=fmer_ble_initialized|(uint32_t)fmer_ble_failed<<1|(uint32_t)fmer_ble_enabled<<2|
        (uint32_t)fmer_ble_linked<<3|(uint32_t)fmer_ble_ready<<4|(uint32_t)fmer_ble_abort<<6;
    /* Calibration/breadcrumbs remain visible when bring-up failed. */
    words[15]=fm1_ble_rf_stat.bad_op;words[16]=fm1_ble_rf_stat.bbp_timeouts;
    words[17]=fm1_ble_rf_stat.spi_timeouts;words[18]=fm1_rfc_scan_rc;words[19]=fm1_rfc_trim_rc;
    words[20]=fmer_ble_storage?sizeof *fmer_ble_storage:0u;words[21]=fm1_ble_rf_stat.ops;
    words[29]=fm1_ble_bc.now;words[30]=fm1_ble_bc.prev;words[31]=fm1_ble_bc.prev_addr;
    if(!fmer_ble_initialized||fmer_ble_failed)return;
    words[1]|=(uint32_t)ble_ll_scanning()<<5;
    words[2]=fmer_ble_session;words[3]=fmer_ble_rx_lost;words[4]=fmer_ble_tx_lost;
    /* Hold only the low-priority radio producers/consumers for these two
     * distances. Audio remains enabled. Without this, a main-loop snapshot
     * could subtract a newer read index from an older write index. */
    fm1_ble_irqs_hold(1);
    words[5]=fmer_ble_storage->in.write-fmer_ble_storage->in.read;
    words[6]=fmer_ble_storage->out.write-fmer_ble_storage->out.read;
    fm1_ble_irqs_hold(0);
    words[7]=ble_scan_list(&fmer_ble_storage->scan,idx);
    words[8]=ble_hw_stat.events;words[9]=ble_hw_stat.rx;words[10]=ble_hw_stat.tx;
    words[11]=ble_hw_stat.acked;words[12]=ble_hw_stat.rx_error;words[13]=ble_hw_stat.isr_max_ticks;
    words[14]=ble_hw_stat.connects;
    words[22]=ble_central_state();words[23]=ble_central_fail();words[24]=ble_central_code();
    words[25]=ble_ll_interval();words[26]=ble_ll_timeout();words[27]=ble_hw_stat.rx_repeat;
    words[28]=ble_hw_stat.late_instant;
}
#endif
