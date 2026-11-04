/* SPDX-License-Identifier: GPL-3.0-only
 * Match a reviewed peer before an unstable scan-row selection can connect.
 * The wire guard is address-kind followed by six little-endian address bytes,
 * each encoded as high then low nibble so every SysEx payload byte is 7-bit.
 */
#ifndef FMER_BLE_CONNECT_GUARD_H
#define FMER_BLE_CONNECT_GUARD_H
#include <stdint.h>
static int fmer_ble_peer_matches(const uint8_t address[6],uint8_t random,const uint8_t guard[13]) {
    uint32_t i;
    if(!address||!guard||random>1u||guard[0]!=random)return 0;
    for(i=0;i<6u;i++)if(guard[1u+i*2u]>15u||guard[2u+i*2u]>15u||
        address[i]!=(uint8_t)((guard[1u+i*2u]<<4)|guard[2u+i*2u]))return 0;
    return 1;
}
#endif
