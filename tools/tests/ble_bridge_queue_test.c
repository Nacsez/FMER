/* SPDX-License-Identifier: GPL-3.0-only */
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#ifdef _MSC_VER
#include <intrin.h>
#define FMER_BLE_BARRIER() _ReadWriteBarrier()
#else
#define FMER_BLE_BARRIER() __asm__ volatile("" ::: "memory")
#endif
#include "ble_bridge_queue.h"
#include "ble_connect_guard.h"
static struct fmer_ble_queue queue;
static int failures;
#define CHECK(x) do { if(!(x)){printf("FAIL line %d: %s\n",__LINE__,#x);failures++;} } while(0)
int main(void) {
    struct fmer_ble_event event;
    uint32_t i;
    {uint8_t addr[6]={1,2,3,4,5,198};uint8_t guard[13]={1,0,1,0,2,0,3,0,4,0,5,12,6};
     CHECK(fmer_ble_peer_matches(addr,1,guard));
     CHECK(!fmer_ble_peer_matches(addr,0,guard));
     CHECK(!fmer_ble_peer_matches(addr,1,0));
     for(i=0;i<6u;i++){addr[i]^=1u;CHECK(!fmer_ble_peer_matches(addr,1,guard));addr[i]^=1u;}
     guard[2]=16;CHECK(!fmer_ble_peer_matches(addr,1,guard));
     guard[2]=1;guard[0]=2;CHECK(!fmer_ble_peer_matches(addr,1,guard));}
    CHECK(!fmer_ble_queue_peek(&queue,1,&event));
    for(i=0;i<FMER_BLE_QUEUE;i++)CHECK(fmer_ble_queue_put(&queue,1,0x403c9009u+i,8190u+i));
    CHECK(!fmer_ble_queue_put(&queue,1,0,0));
    for(i=0;i<FMER_BLE_QUEUE;i++){
        CHECK(fmer_ble_queue_peek(&queue,1,&event));
        CHECK(event.packet==0x403c9009u+i&&event.timestamp_ms==8190u+i);
        fmer_ble_queue_pop(&queue);
    }
    CHECK(!fmer_ble_queue_peek(&queue,1,&event));
    /* A producer interrupted by disconnect publishes its old generation after
     * audio has already observed the new one: that note must never be played. */
    CHECK(fmer_ble_queue_put(&queue,2,0x7f3c9009u,7));
    CHECK(!fmer_ble_queue_peek(&queue,3,&event));
    CHECK(fmer_ble_queue_put(&queue,2,0x7f409009u,8));
    CHECK(fmer_ble_queue_put(&queue,3,0x7f439009u,9));
    CHECK(fmer_ble_queue_peek(&queue,3,&event));
    CHECK(event.packet==0x7f439009u&&event.timestamp_ms==9);
    fmer_ble_queue_pop(&queue);
    /* Overflow/session recovery can discard a completely full old queue. */
    for(i=0;i<FMER_BLE_QUEUE;i++)CHECK(fmer_ble_queue_put(&queue,3,i,i));
    CHECK(!fmer_ble_queue_peek(&queue,4,&event));
    CHECK(fmer_ble_queue_put(&queue,4,0x003c8008u,123));
    CHECK(fmer_ble_queue_peek(&queue,4,&event)&&event.packet==0x003c8008u);
    fmer_ble_queue_pop(&queue);
    /* Monotonic indices intentionally wrap; unsigned distance stays bounded. */
    memset(&queue,0,sizeof queue);queue.read=queue.write=0xfffffff0u;
    for(i=0;i<FMER_BLE_QUEUE;i++)CHECK(fmer_ble_queue_put(&queue,5,i,10+i));
    CHECK(!fmer_ble_queue_put(&queue,5,999,999));
    for(i=0;i<FMER_BLE_QUEUE;i++){
        CHECK(fmer_ble_queue_peek(&queue,5,&event)&&event.packet==i&&event.timestamp_ms==10+i);
        fmer_ble_queue_pop(&queue);
    }
    CHECK(!fmer_ble_queue_peek(&queue,5,&event));
    printf("FMER bounded MIDI queues: %s\n",failures?"FAIL":"PASS");
    return failures?1:0;
}
