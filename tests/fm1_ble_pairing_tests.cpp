// SPDX-License-Identifier: GPL-3.0-only
// Exercise the production main-loop controller with deterministic radio state.
// The shim records requested operations; it does not emulate RF or qualify a peer.
#include "../firmware/fm1/panel_model.h"
#include <array>
#include <cstdio>
#include <cstdlib>
#include <cstring>

static void require(bool pass,const char *why) {
    if(!pass){std::fprintf(stderr,"FAIL: %s\n",why);std::exit(1);}
}
static fmer_panel_t panel_state;
static uint32_t fm1_ms,storage_busy,native_import_ready,updating;
static struct {uint32_t ready,safe_mode;} diag;
static uint8_t ble_address[6]={0x34,0x12,3,4,5,0xc6};
static uint8_t fmer_ble_initialized,fmer_ble_failed,fmer_ble_enabled,fmer_ble_linked,fmer_ble_ready,fmer_ble_had_ready;
enum { BLE_SCAN_N=8,BLE_CS_IDLE=0,BLE_CF_LOST=1 };
struct test_scan {};
static struct {test_scan scan;} radio_storage;
static decltype(radio_storage) *fmer_ble_storage=&radio_storage;
struct peer {std::array<uint8_t,6> address;uint8_t random;const char *name;};
static peer peers[8];
static uint32_t peer_count,scan_running,central_phase,central_failure,central_code;
static uint32_t off_calls,discover_calls,find_calls,connect_calls;
static uint32_t reject_begin,reject_connect;
static std::array<uint8_t,6> connected_address;
static uint8_t connected_random;
static void fmer_ble_new_operation(){fmer_ble_had_ready=fmer_ble_ready?1u:0u;}
static int fmer_ble_disconnect(){++off_calls;fmer_ble_enabled=fmer_ble_ready=0;scan_running=0;central_phase=BLE_CS_IDLE;return 1;}
static int fmer_ble_discoverable(){++discover_calls;if(reject_begin||fmer_ble_linked)return 0;fmer_ble_enabled=1;scan_running=0;return 1;}
static int fmer_ble_find(){++find_calls;if(reject_begin||fmer_ble_linked)return 0;fmer_ble_enabled=1;scan_running=1;peer_count=0;return 1;}
static uint32_t ble_central_state(){return central_phase;}
static uint32_t ble_central_fail(){return central_failure;}
static uint32_t ble_central_code(){return central_code;}
static int ble_ll_scanning(){return static_cast<int>(scan_running);}
static uint32_t ble_scan_list(test_scan*,uint8_t idx[8]){for(uint32_t i=0;i<peer_count;i++)idx[i]=static_cast<uint8_t>(i);return peer_count;}
static int fmer_ble_get_peer(uint32_t row,uint8_t address[6],uint8_t *random,char name[17]){
    if(row>=peer_count)return 0;std::memcpy(address,peers[row].address.data(),6);*random=peers[row].random;
    std::strncpy(name,peers[row].name,16);name[16]=0;return 1;
}
static int fmer_ble_connect_peer(const uint8_t address[6],uint8_t random){
    ++connect_calls;if(reject_connect)return 0;
    std::memcpy(connected_address.data(),address,6);connected_random=random;
    scan_running=0;central_phase=1;central_failure=central_code=0;return 1;
}
#define FMER_EXPERIMENTAL_BLE 1
#include "../firmware/fm1/ble_pairing_control.h"

static void reset(){
    fmer_panel_init(&panel_state);panel_state.family=FMER_PANEL_GLO;panel_state.page[FMER_PANEL_GLO]=FMER_GLO_BLUETOOTH;
    diag={1,0};fm1_ms=100;storage_busy=native_import_ready=updating=0;
    fmer_ble_initialized=1;fmer_ble_failed=fmer_ble_enabled=fmer_ble_linked=fmer_ble_ready=fmer_ble_had_ready=0;
    peer_count=scan_running=central_phase=central_failure=central_code=0;
    off_calls=discover_calls=find_calls=connect_calls=reject_begin=reject_connect=0;
    ble_ui_tick=ble_ui_since=ble_ui_phase=ble_ui_next_mode=ble_ui_was_ready=ble_ui_managed=0;
    ble_ui_attempts=ble_ui_connect_since=ble_ui_retry_since=0;
    connected_address.fill(0);connected_random=0;
    peers[0]={{{0x11,0x22,0x33,0x44,0x55,0xc6}},1,"FMER"};
    peers[1]={{{0x12,0x22,0x33,0x44,0x55,0xc6}},1,"FMER"};
    bluetooth_panel_service();
}
static void request(uint32_t action){panel_state.bluetooth.request=action;bluetooth_panel_service();}
static void tick(uint32_t elapsed=25){fm1_ms+=elapsed;bluetooth_panel_service();}
static void found(){request(FMER_BT_REQUEST_FIND);peer_count=2;tick();require(panel_state.bluetooth.peer_valid,"fresh scan captures the displayed first peer");}
static void central_ready(){found();request(FMER_BT_REQUEST_CONNECT);fmer_ble_linked=fmer_ble_ready=1;tick();require(panel_state.bluetooth.state==FMER_BT_STATE_READY,"subscribed link becomes MIDI ready");}
static void establishment_failed(){central_phase=BLE_CS_IDLE;central_failure=BLE_CF_LOST;central_code=0x3e;fmer_ble_linked=fmer_ble_ready=0;tick();}

int main(){
    reset();require(panel_state.bluetooth.available && panel_state.bluetooth.own_suffix==0x1234 && !fmer_ble_enabled,"startup exposes local suffix without enabling RF");
    panel_state.midi.value[FMER_MIDI_CLOCK_SOURCE]=2;panel_state.midi.value[FMER_MIDI_ROUTE]=3;
    const auto musical_routing=panel_state.midi;
    request(FMER_BT_REQUEST_DISCOVERABLE);
    require(discover_calls==1 && panel_state.bluetooth.state==FMER_BT_STATE_DISCOVERABLE && fmer_ble_enabled,"discoverability is an explicit operation");
    fmer_ble_linked=1;tick();require(panel_state.bluetooth.state==FMER_BT_STATE_CONNECTING,"link-layer connection is not mistaken for MIDI readiness");
    central_failure=4;central_phase=BLE_CS_IDLE;tick();
    require(panel_state.bluetooth.state==FMER_BT_STATE_CONNECTING && !off_calls,"stale central failure cannot cancel peripheral subscription");
    fmer_ble_ready=1;tick();require(panel_state.bluetooth.state==FMER_BT_STATE_READY,"peripheral becomes ready only after MIDI subscription");
    request(FMER_BT_REQUEST_OFF);require(!fmer_ble_enabled && !fmer_ble_ready && panel_state.bluetooth.state==FMER_BT_STATE_DISCONNECTING,"Off immediately closes publication while physical close remains visible");
    require(!std::memcmp(&musical_routing,&panel_state.midi,sizeof musical_routing),"connect and Off preserve MIDI channel/clock/note policy");
    fmer_ble_linked=0;tick();require(panel_state.bluetooth.state==FMER_BT_STATE_OFF && !panel_state.bluetooth.peer_valid,"completed close clears live peer display");

    reset();request(FMER_BT_REQUEST_FIND);require(find_calls==1 && scan_running && panel_state.bluetooth.select_pending,"Find explicitly starts one bounded scan");
    tick(19999);require(panel_state.bluetooth.state==FMER_BT_STATE_SEARCHING,"scan remains active before its deadline");
    tick(25);require(!fmer_ble_enabled && panel_state.bluetooth.error==FMER_BT_ERROR_NO_UNITS && panel_state.bluetooth.state==FMER_BT_STATE_FAILED,"empty scan ends visibly without hidden retry");
    tick(60000);require(find_calls==1 && !fmer_ble_enabled,"scan failure never silently retries");

    reset();found();tick(FMER_BT_SCAN_MS);
    require(panel_state.bluetooth.error==FMER_BT_ERROR_TIMEOUT && !fmer_ble_enabled,"unselected real results time out rather than claiming no unit was found");
    reset();found();peers[0]=peers[1];request(FMER_BT_REQUEST_CONNECT);
    require(!connect_calls && !panel_state.bluetooth.peer_valid && panel_state.bluetooth.error==FMER_BT_ERROR_LIST_CHANGED,"same-name row replacement fails exact identity check at intent time");
    fmer_panel_ble_select(&panel_state,1);tick();request(FMER_BT_REQUEST_CONNECT);
    require(connect_calls==1 && connected_address==peers[1].address && connected_random==peers[1].random,"explicit reselection connects exactly the reviewed address/kind");
    require(panel_state.bluetooth.state==FMER_BT_STATE_CONNECTING && !fmer_ble_ready,"accepted connect still waits for service readiness");
    tick(FMER_BT_CONNECT_MS);require(!fmer_ble_enabled && panel_state.bluetooth.error==FMER_BT_ERROR_TIMEOUT,"MIDI service connection has a bounded deadline");
    reset();found();peers[0].random=0;request(FMER_BT_REQUEST_CONNECT);
    require(!connect_calls && panel_state.bluetooth.error==FMER_BT_ERROR_LIST_CHANGED,"same address with changed address kind cannot substitute a peer");
    reset();found();peer_count=0;request(FMER_BT_REQUEST_CONNECT);
    require(!connect_calls && panel_state.bluetooth.error==FMER_BT_ERROR_LIST_CHANGED,"vanished selected row cannot be connected");
    reset();found();reject_connect=1;request(FMER_BT_REQUEST_CONNECT);
    require(panel_state.bluetooth.error==FMER_BT_ERROR_BUSY && !fmer_ble_ready,"controller rejection is visible and cannot invent success");

    reset();found();request(FMER_BT_REQUEST_CONNECT);central_phase=BLE_CS_IDLE;central_failure=2;tick();
    require(panel_state.bluetooth.error==FMER_BT_ERROR_SERVICE && !fmer_ble_enabled,"central service failure ends the attempt with a plain failure state");
    reset();request(FMER_BT_REQUEST_DISCOVERABLE);fmer_ble_linked=1;tick();tick(FMER_BT_CONNECT_MS);
    require(panel_state.bluetooth.error==FMER_BT_ERROR_TIMEOUT && !fmer_ble_enabled,"unsubscribed incoming peripheral link also times out");
    reset();request(FMER_BT_REQUEST_DISCOVERABLE);fmer_ble_linked=1;tick();fmer_ble_linked=0;tick();
    require(panel_state.bluetooth.state==FMER_BT_STATE_DISCOVERABLE && fmer_ble_enabled,"failed initial incoming handshake preserves Discoverable intent");
    for(unsigned attempt=2;attempt<=3;attempt++){
        fmer_ble_linked=1;tick();fmer_ble_linked=0;tick();
        require(attempt<3?fmer_ble_enabled:!fmer_ble_enabled,"incoming handshake attempts remain bounded at three");
    }
    require(panel_state.bluetooth.error==FMER_BT_ERROR_LINK_LOST && panel_state.bluetooth.state==FMER_BT_STATE_DISCONNECTED,"third incoming failure remains visible");

    reset();found();request(FMER_BT_REQUEST_CONNECT);const auto intended=connected_address;
    establishment_failed();require(connect_calls==1&&!fmer_ble_enabled&&ble_ui_phase==FMER_BT_PHASE_RETRY,"first LL establishment failure waits with radio Off");
    peers[0]=peers[1];tick(249);require(connect_calls==1,"retry cannot run before its bounded backoff");
    tick();require(connect_calls==2&&connected_address==intended&&connected_random==1,"retry keeps original full address despite same-name row replacement");
    establishment_failed();tick(FMER_BT_RETRY_MS);require(connect_calls==3,"one final initial handshake attempt is allowed");
    establishment_failed();tick(60000);require(connect_calls==3&&!fmer_ble_enabled&&panel_state.bluetooth.error==FMER_BT_ERROR_SERVICE,"third failure stops with no hidden retry loop");
    for(unsigned cancel=0;cancel<4;cancel++){
        reset();found();request(FMER_BT_REQUEST_CONNECT);establishment_failed();
        if(cancel==0)request(FMER_BT_REQUEST_OFF);
        else if(cancel==1)bluetooth_panel_storage_pause();
        else if(cancel==2)request(FMER_BT_REQUEST_FIND);
        else storage_busy=1;
        tick(FMER_BT_RETRY_MS);require(connect_calls==1,"Off, Save, new Find and busy state cancel pending retries");
    }
    reset();found();request(FMER_BT_REQUEST_CONNECT);fm1_ms=ble_ui_connect_since+FMER_BT_CONNECT_MS-100;establishment_failed();
    tick(FMER_BT_RETRY_MS);require(connect_calls==1&&panel_state.bluetooth.error==FMER_BT_ERROR_TIMEOUT,"retry does not extend the original connection deadline");
    reset();fm1_ms=0xffffff00u;found();request(FMER_BT_REQUEST_CONNECT);establishment_failed();tick(FMER_BT_RETRY_MS);
    require(connect_calls==2,"retry backoff survives millisecond wrap");fmer_ble_linked=fmer_ble_ready=1;tick();
    fmer_ble_linked=fmer_ble_ready=0;tick();tick(60000);
    require(connect_calls==2&&!fmer_ble_enabled&&panel_state.bluetooth.state==FMER_BT_STATE_DISCONNECTED,"a formerly ready connection never automatically retries");
    for(unsigned reason: {0x08u,0x13u,0x3du}){
        reset();found();request(FMER_BT_REQUEST_CONNECT);central_phase=BLE_CS_IDLE;central_failure=BLE_CF_LOST;central_code=reason;tick();tick(60000);
        require(connect_calls==1&&!fmer_ble_enabled,"non-establishment loss/security failures do not retry");
    }

    // Model the actual radio callback publishing READY and loss before one25ms UI poll.
    for(unsigned peripheral=0;peripheral<2;peripheral++){
        reset();if(peripheral)request(FMER_BT_REQUEST_DISCOVERABLE);
        else {found();request(FMER_BT_REQUEST_CONNECT);}
        fmer_ble_linked=1;tick();
        fmer_ble_had_ready=1;fmer_ble_linked=fmer_ble_ready=0;
        central_phase=BLE_CS_IDLE;central_failure=BLE_CF_LOST;central_code=0x3e;
        tick();tick(FMER_BT_RETRY_MS);
        require(!fmer_ble_enabled&&panel_state.bluetooth.state==FMER_BT_STATE_DISCONNECTED&&
                connect_calls==(peripheral?0u:1u),"brief ready/lost between polls never retries either role");
        request(FMER_BT_REQUEST_DISCOVERABLE);
        require(fmer_ble_enabled&&!fmer_ble_had_ready,"only an explicit new operation clears prior READY history");
    }
    reset();request(FMER_BT_REQUEST_DISCOVERABLE);fmer_ble_had_ready=1;tick();
    require(!fmer_ble_enabled&&panel_state.bluetooth.state==FMER_BT_STATE_DISCONNECTED,
            "even an entire brief ready/lost handshake between polls closes discoverability");
    reset();request(FMER_BT_REQUEST_DISCOVERABLE);tick(60000);
    require(fmer_ble_enabled,"initial discoverability may wait before first handshake");
    fmer_ble_linked=1;tick();const auto first_handshake=ble_ui_connect_since;
    fmer_ble_linked=0;tick();tick(10000);fmer_ble_linked=1;tick();
    require(ble_ui_connect_since==first_handshake,"incoming retry retains original deadline");
    fm1_ms=first_handshake+FMER_BT_CONNECT_MS;bluetooth_panel_service();
    require(!fmer_ble_enabled&&panel_state.bluetooth.error==FMER_BT_ERROR_TIMEOUT,
            "peripheral retries cannot extend total12s handshake window");
    reset();request(FMER_BT_REQUEST_DISCOVERABLE);fmer_ble_linked=1;tick();
    fmer_ble_linked=0;tick();tick(FMER_BT_CONNECT_MS);
    require(!fmer_ble_enabled&&panel_state.bluetooth.error==FMER_BT_ERROR_TIMEOUT,
            "peripheral idle gap after failed handshake retains the same12s bound");

    reset();central_ready();request(FMER_BT_REQUEST_DISCOVERABLE);
    require(panel_state.bluetooth.state==FMER_BT_STATE_DISCONNECTING && !discover_calls && !fmer_ble_enabled,"role switch closes the old link before starting advertising");
    fmer_ble_linked=0;tick();
    require(discover_calls==1 && panel_state.bluetooth.state==FMER_BT_STATE_DISCOVERABLE && fmer_ble_enabled,"one deliberate role switch continues only once after close");
    tick();require(discover_calls==1,"service polling cannot reapply the completed role switch");
    reset();central_ready();request(FMER_BT_REQUEST_DISCOVERABLE);tick(FMER_BT_CLOSE_MS);
    require(!discover_calls && !fmer_ble_enabled && panel_state.bluetooth.error==FMER_BT_ERROR_TIMEOUT,"unclosed old link prevents role switch and reports deadline");
    reset();central_ready();fmer_ble_linked=fmer_ble_ready=0;tick();
    require(panel_state.bluetooth.error==FMER_BT_ERROR_LINK_LOST && panel_state.bluetooth.state==FMER_BT_STATE_DISCONNECTED && !panel_state.bluetooth.peer_valid,"lost link clears ready indication and frozen peer without autoreconnect");
    tick(60000);require(find_calls==1,"lost link does not restart discovery silently");

    reset();central_ready();bluetooth_panel_storage_pause();
    require(!fmer_ble_enabled && panel_state.bluetooth.error==FMER_BT_ERROR_STORAGE && panel_state.bluetooth.mode==FMER_BT_OFF,"save pauses radio explicitly and reports Off after Save");
    fmer_ble_linked=0;tick();require(panel_state.bluetooth.error==FMER_BT_ERROR_STORAGE && !fmer_ble_enabled,"storage completion does not auto reconnect");
    for(unsigned blocked=0;blocked<5;blocked++){
        reset();if(blocked==0)diag.ready=0;else if(blocked==1)diag.safe_mode=1;else if(blocked==2)storage_busy=1;else if(blocked==3)native_import_ready=1;else updating=1;
        request(FMER_BT_REQUEST_FIND);require(!find_calls && !fmer_ble_enabled && panel_state.bluetooth.error==FMER_BT_ERROR_BUSY,"guarded audio/storage/update state refuses new RF work");
        fmer_ble_enabled=1;request(FMER_BT_REQUEST_OFF);require(!fmer_ble_enabled && off_calls==1,"Off remains possible during guarded busy states");
    }
    reset();reject_begin=1;request(FMER_BT_REQUEST_FIND);require(panel_state.bluetooth.state==FMER_BT_STATE_FAILED && panel_state.bluetooth.error==FMER_BT_ERROR_BUSY,"failed scan initialization is an error without imaginary scanning");
    reset();fmer_ble_failed=1;request(FMER_BT_REQUEST_FIND);require(!panel_state.bluetooth.available && !find_calls && panel_state.bluetooth.error==FMER_BT_ERROR_STARTUP,"failed boot qualification cannot start radio from the menu");
    reset();fm1_ms=0xfffffff0u;request(FMER_BT_REQUEST_FIND);tick(FMER_BT_SCAN_MS);
    require(panel_state.bluetooth.error==FMER_BT_ERROR_NO_UNITS,"bounded scan expiry survives millisecond wraparound");
    reset();fmer_ble_discoverable();bluetooth_panel_external();tick();
    require(panel_state.bluetooth.mode==FMER_BT_DISCOVERABLE && panel_state.bluetooth.active_mode==FMER_BT_DISCOVERABLE && panel_state.bluetooth.state==FMER_BT_STATE_DISCOVERABLE,"diagnostic radio activation is truthfully observed by the menu");
    fmer_ble_disconnect();bluetooth_panel_external();tick();
    require(panel_state.bluetooth.mode==FMER_BT_OFF && panel_state.bluetooth.active_mode==FMER_BT_OFF && panel_state.bluetooth.state==FMER_BT_STATE_OFF,"diagnostic Off cannot leave a stale discoverable screen");
    reset();fmer_ble_find();bluetooth_panel_external();tick();panel_state.bluetooth.mode=FMER_BT_OFF;tick();
    require(panel_state.bluetooth.mode==FMER_BT_OFF && panel_state.bluetooth.active_mode==FMER_BT_FIND,"unmanaged observer preserves an explicit pending K1 selection during scan");
    std::puts("FMER Bluetooth menu controller PASS: actual actions, guarded peer intent, service readiness, bounded timers, storage and musical-policy isolation");
}
