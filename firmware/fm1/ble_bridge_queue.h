/* SPDX-License-Identifier: GPL-3.0-only
 * FMER's bounded one-producer/one-consumer MIDI bridge. Interrupt priorities
 * may preempt publication, so each record carries the link generation.
 * Define FMER_BLE_BARRIER to the target's memory/publication barrier.
 */
#pragma once
#include <stdint.h>
#ifndef FMER_BLE_BARRIER
#error "FMER_BLE_BARRIER must preserve slot/index publication ordering"
#endif
#define FMER_BLE_QUEUE 64u
struct fmer_ble_event { uint32_t packet, timestamp_ms; };
struct fmer_ble_record { struct fmer_ble_event event; uint32_t session; };
struct fmer_ble_queue {
    struct fmer_ble_record entries[FMER_BLE_QUEUE];
    volatile uint32_t write, read;
};
static int fmer_ble_queue_put(struct fmer_ble_queue *q, uint32_t session,
                              uint32_t packet, uint32_t timestamp_ms) {
    uint32_t w=q->write;
    if(w-q->read>=FMER_BLE_QUEUE)return 0;
    q->entries[w&(FMER_BLE_QUEUE-1u)].event.packet=packet;
    q->entries[w&(FMER_BLE_QUEUE-1u)].event.timestamp_ms=timestamp_ms;
    q->entries[w&(FMER_BLE_QUEUE-1u)].session=session;
    FMER_BLE_BARRIER();q->write=w+1u;return 1;
}
/* Only the queue consumer discards records. A producer interrupted during an
 * old session may still publish: its tag makes that record harmless. Bounded
 * by queue capacity even if the producer continues to publish concurrently. */
static int fmer_ble_queue_peek(struct fmer_ble_queue *q, uint32_t session,
                               struct fmer_ble_event *event) {
    uint32_t budget=FMER_BLE_QUEUE;
    while(budget--){
        uint32_t r=q->read;
        if(r==q->write)return 0;
        FMER_BLE_BARRIER();
        if(q->entries[r&(FMER_BLE_QUEUE-1u)].session==session){
            *event=q->entries[r&(FMER_BLE_QUEUE-1u)].event;return 1;
        }
        FMER_BLE_BARRIER();q->read=r+1u;
    }
    return 0;
}
static void fmer_ble_queue_pop(struct fmer_ble_queue *q) {
    if(q->read!=q->write){FMER_BLE_BARRIER();q->read++;}
}
