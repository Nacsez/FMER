/* SPDX-License-Identifier: GPL-3.0-only
 * Main-loop Bluetooth menu orchestration. Radio/session state is volatile;
 * connecting never changes musical routing, timing authority or saved data.
 * Include after the board, panel model and source radio bridge definitions.
 */
#ifndef FMER_BLE_PAIRING_CONTROL_H
#define FMER_BLE_PAIRING_CONTROL_H
#if defined(FMER_EXPERIMENTAL_BLE) && FMER_EXPERIMENTAL_BLE
enum { FMER_BT_PHASE_IDLE, FMER_BT_PHASE_SCAN, FMER_BT_PHASE_CONNECT,
       FMER_BT_PHASE_CLOSE, FMER_BT_PHASE_RETRY };
enum { FMER_BT_SCAN_MS=20000u, FMER_BT_CONNECT_MS=12000u, FMER_BT_CLOSE_MS=2500u };
static uint32_t ble_ui_tick,ble_ui_since,ble_ui_phase,ble_ui_next_mode;
static uint32_t ble_ui_was_ready,ble_ui_managed;
enum { FMER_BT_MAX_ATTEMPTS=3u, FMER_BT_RETRY_MS=250u };
static uint32_t ble_ui_attempts,ble_ui_connect_since,ble_ui_retry_since;
static void bluetooth_panel_external(void)
{
    ble_ui_managed=0;ble_ui_phase=FMER_BT_PHASE_IDLE;ble_ui_was_ready=0;
    ble_ui_attempts=0;fmer_ble_new_operation();
    panel_state.bluetooth.error=FMER_BT_ERROR_NONE;
}

static void bluetooth_panel_closed(uint32_t error,uint32_t state)
{
    fmer_panel_ble_t *b=&panel_state.bluetooth;
    fmer_ble_disconnect();ble_ui_phase=FMER_BT_PHASE_IDLE;ble_ui_next_mode=FMER_BT_OFF;
    ble_ui_was_ready=0;b->active_mode=FMER_BT_OFF;b->state=state;b->error=error;
    ble_ui_attempts=0;
    b->peer_valid=0;b->select_pending=0;b->count=0;
}
static int bluetooth_panel_begin(uint32_t mode,uint32_t now)
{
    fmer_panel_ble_t *b=&panel_state.bluetooth;
    int ok;fmer_ble_new_operation();
    ok=mode==FMER_BT_DISCOVERABLE?fmer_ble_discoverable():fmer_ble_find();
    if(!ok)return 0;
    b->active_mode=mode;b->error=FMER_BT_ERROR_NONE;b->peer_valid=0;b->count=0;b->row=0;
    b->state=mode==FMER_BT_FIND?FMER_BT_STATE_SEARCHING:FMER_BT_STATE_DISCOVERABLE;
    b->select_pending=mode==FMER_BT_FIND;ble_ui_since=now;
    ble_ui_phase=mode==FMER_BT_FIND?FMER_BT_PHASE_SCAN:FMER_BT_PHASE_IDLE;
    ble_ui_was_ready=0;ble_ui_attempts=0;return 1;
}
static void bluetooth_panel_service(void)
{
    fmer_panel_ble_t *b=&panel_state.bluetooth;uint32_t now=fm1_ms,request=b->request;
    uint8_t address[6],random=0,idx[BLE_SCAN_N];char name[17];uint32_t count;
    b->available=fmer_ble_initialized&&!fmer_ble_failed;
    b->own_suffix=((uint32_t)ble_address[1]<<8)|ble_address[0];
    if(!b->available){
        b->request=0;b->active_mode=FMER_BT_OFF;b->peer_valid=0;b->count=0;
        b->state=FMER_BT_STATE_FAILED;b->error=FMER_BT_ERROR_STARTUP;return;
    }
    if(!request && (uint32_t)(now-ble_ui_tick)<25u)return;
    ble_ui_tick=now;b->request=FMER_BT_REQUEST_NONE;
    if(request){
        ble_ui_managed=1;
        if(request!=FMER_BT_REQUEST_OFF && request!=FMER_BT_REQUEST_DISCONNECT &&
           (!diag.ready||diag.safe_mode||storage_busy||native_import_ready||updating)){
            b->error=FMER_BT_ERROR_BUSY;return;
        }
        if(request==FMER_BT_REQUEST_OFF || request==FMER_BT_REQUEST_DISCONNECT){
            bluetooth_panel_closed(FMER_BT_ERROR_NONE,FMER_BT_STATE_OFF);
            b->mode=FMER_BT_OFF;
            if(fmer_ble_linked){ble_ui_since=now;ble_ui_phase=FMER_BT_PHASE_CLOSE;b->state=FMER_BT_STATE_DISCONNECTING;}
        }else if(request==FMER_BT_REQUEST_DISCOVERABLE || request==FMER_BT_REQUEST_FIND){
            uint32_t mode=request==FMER_BT_REQUEST_FIND?FMER_BT_FIND:FMER_BT_DISCOVERABLE;
            b->mode=mode;
            if(fmer_ble_linked){
                bluetooth_panel_closed(FMER_BT_ERROR_NONE,FMER_BT_STATE_DISCONNECTING);
                ble_ui_next_mode=mode;ble_ui_since=now;ble_ui_phase=FMER_BT_PHASE_CLOSE;
            }else if(!bluetooth_panel_begin(mode,now)){
                bluetooth_panel_closed(FMER_BT_ERROR_BUSY,FMER_BT_STATE_FAILED);
            }
        }else if(request==FMER_BT_REQUEST_CONNECT){
            /* Re-read the row at the moment of intent; names and ordinals are
             * never sufficient identity, even when the display was fresh. */
            if(!b->peer_valid||b->row!=b->peer_row||
               !fmer_ble_get_peer(b->row,address,&random,name)||
               random!=b->peer_random||memcmp(address,b->peer_address,6)){
                b->peer_valid=0;b->select_pending=0;b->error=FMER_BT_ERROR_LIST_CHANGED;
            }else{
                fmer_ble_new_operation();
                if(!fmer_ble_connect_peer(address,random)){
                    b->error=FMER_BT_ERROR_BUSY;
                }else{
                    b->state=FMER_BT_STATE_CONNECTING;b->error=FMER_BT_ERROR_NONE;
                    b->active_mode=FMER_BT_FIND;ble_ui_since=now;ble_ui_phase=FMER_BT_PHASE_CONNECT;
                    ble_ui_attempts=1;ble_ui_connect_since=now;
                }
            }
        }
    }
    if(ble_ui_phase==FMER_BT_PHASE_CLOSE){
        if(!fmer_ble_linked){
            uint32_t next=ble_ui_next_mode;ble_ui_phase=FMER_BT_PHASE_IDLE;ble_ui_next_mode=FMER_BT_OFF;
            if(next!=FMER_BT_OFF){
                if(!bluetooth_panel_begin(next,now))bluetooth_panel_closed(FMER_BT_ERROR_BUSY,FMER_BT_STATE_FAILED);
            }else b->state=FMER_BT_STATE_OFF;
        }else if((uint32_t)(now-ble_ui_since)>=FMER_BT_CLOSE_MS){
            bluetooth_panel_closed(FMER_BT_ERROR_TIMEOUT,FMER_BT_STATE_FAILED);
        }
        return;
    }
    if(!ble_ui_managed){
        uint32_t previous=b->active_mode;
        b->active_mode=!fmer_ble_enabled?FMER_BT_OFF:
            (ble_ll_scanning()||ble_central_state()!=BLE_CS_IDLE)?FMER_BT_FIND:FMER_BT_DISCOVERABLE;
        if(b->mode==previous)b->mode=b->active_mode;
    }
    /* Callback history is sticky: a brief MIDI READY->lost transition must
     * not become an initial-establishment retry merely because main missed it. */
    if(fmer_ble_had_ready && fmer_ble_enabled && !fmer_ble_ready){
        bluetooth_panel_closed(FMER_BT_ERROR_LINK_LOST,FMER_BT_STATE_DISCONNECTED);return;
    }
    /* Discoverable may wait indefinitely before its first incoming handshake.
     * Once one is observed, later handshakes share its original12s deadline. */
    if(b->active_mode==FMER_BT_DISCOVERABLE && ble_ui_attempts &&
       (uint32_t)(now-ble_ui_connect_since)>=FMER_BT_CONNECT_MS && !fmer_ble_ready){
        bluetooth_panel_closed(FMER_BT_ERROR_TIMEOUT,FMER_BT_STATE_FAILED);return;
    }
    /* Only a failed initial LL establishment may retry. The selected full
     * address/kind remains the original intent; never rediscover/substitute a
     * same-name row. Radio stays Off during backoff; MIDI is never replayed.
     * A connection that reached MIDI READY never automatically retries. */
    if(ble_ui_phase==FMER_BT_PHASE_RETRY){
        if(!diag.ready||diag.safe_mode||storage_busy||native_import_ready||updating||
           fmer_ble_linked||fmer_ble_ready||!b->peer_valid){
            bluetooth_panel_closed(FMER_BT_ERROR_BUSY,FMER_BT_STATE_FAILED);
        }else if((uint32_t)(now-ble_ui_connect_since)>=FMER_BT_CONNECT_MS){
            bluetooth_panel_closed(FMER_BT_ERROR_TIMEOUT,FMER_BT_STATE_FAILED);
        }else if((uint32_t)(now-ble_ui_retry_since)>=FMER_BT_RETRY_MS){
            if(!fmer_ble_discoverable()||!fmer_ble_connect_peer(b->peer_address,b->peer_random)){
                bluetooth_panel_closed(FMER_BT_ERROR_SERVICE,FMER_BT_STATE_FAILED);
            }else{
                ble_ui_attempts++;ble_ui_phase=FMER_BT_PHASE_CONNECT;
                b->state=FMER_BT_STATE_CONNECTING;b->error=FMER_BT_ERROR_NONE;
            }
        }
        return;
    }
    if(fmer_ble_ready && fmer_ble_enabled){
        b->state=FMER_BT_STATE_READY;b->error=FMER_BT_ERROR_NONE;
        ble_ui_was_ready=1;ble_ui_phase=FMER_BT_PHASE_IDLE;return;
    }
    if(ble_ui_was_ready){
        bluetooth_panel_closed(FMER_BT_ERROR_LINK_LOST,FMER_BT_STATE_DISCONNECTED);return;
    }
    if(ble_ui_phase==FMER_BT_PHASE_CONNECT){
        if(b->active_mode==FMER_BT_DISCOVERABLE && !fmer_ble_linked){
            /* The peripheral stack already returns to advertising in ll_idle.
             * Preserve that explicit Discoverable intent for at most three
             * unsuccessful handshakes; never reopen after MIDI was ready. */
            if(fmer_ble_enabled&&ble_ui_attempts<FMER_BT_MAX_ATTEMPTS){
                ble_ui_phase=FMER_BT_PHASE_IDLE;b->state=FMER_BT_STATE_DISCOVERABLE;
            }else bluetooth_panel_closed(FMER_BT_ERROR_LINK_LOST,FMER_BT_STATE_DISCONNECTED);
        }else if((uint32_t)(now-ble_ui_connect_since)>=FMER_BT_CONNECT_MS){
            bluetooth_panel_closed(FMER_BT_ERROR_TIMEOUT,FMER_BT_STATE_FAILED);
        }else if(!fmer_ble_enabled || (b->active_mode==FMER_BT_FIND && ble_central_state()==BLE_CS_IDLE && ble_central_fail())){
            if(fmer_ble_enabled&&!fmer_ble_linked&&b->active_mode==FMER_BT_FIND&&
               ble_central_fail()==BLE_CF_LOST&&ble_central_code()==0x3eu&&
               ble_ui_attempts<FMER_BT_MAX_ATTEMPTS){
                fmer_ble_disconnect();ble_ui_retry_since=now;ble_ui_phase=FMER_BT_PHASE_RETRY;
                b->state=FMER_BT_STATE_CONNECTING;
            }else bluetooth_panel_closed(FMER_BT_ERROR_SERVICE,FMER_BT_STATE_FAILED);
        }
        return;
    }
    if(!fmer_ble_enabled){
        if(!ble_ui_managed || b->active_mode!=FMER_BT_OFF){
            b->active_mode=FMER_BT_OFF;b->state=FMER_BT_STATE_OFF;
            b->peer_valid=0;b->count=0;ble_ui_phase=FMER_BT_PHASE_IDLE;
        }
        return;
    }
    if(fmer_ble_linked){
        /* Peripheral setup is also bounded; link-layer connection alone does
         * not prove that its peer subscribed to the MIDI characteristic. */
        b->state=FMER_BT_STATE_CONNECTING;ble_ui_since=now;ble_ui_phase=FMER_BT_PHASE_CONNECT;
        if(!ble_ui_attempts)ble_ui_connect_since=now;
        ble_ui_attempts++;return;
    }
    if(ble_ll_scanning()){
        count=ble_scan_list(&fmer_ble_storage->scan,idx);
        if(fmer_ble_get_peer(b->row,address,&random,name))
            fmer_panel_ble_peer_update(&panel_state,b->row,count,address,random,name);
        else fmer_panel_ble_peer_update(&panel_state,b->row,count,0,0,0);
        b->state=b->peer_valid?FMER_BT_STATE_FOUND:FMER_BT_STATE_SEARCHING;
        if(ble_ui_phase==FMER_BT_PHASE_SCAN && (uint32_t)(now-ble_ui_since)>=FMER_BT_SCAN_MS){
            bluetooth_panel_closed(count?FMER_BT_ERROR_TIMEOUT:FMER_BT_ERROR_NO_UNITS,FMER_BT_STATE_FAILED);
        }
    }else if(b->active_mode!=FMER_BT_OFF){
        b->state=FMER_BT_STATE_DISCOVERABLE;
    }
}
static void bluetooth_panel_storage_pause(void)
{
    if(fmer_ble_enabled||ble_ui_phase==FMER_BT_PHASE_RETRY){
        bluetooth_panel_closed(FMER_BT_ERROR_STORAGE,FMER_BT_STATE_OFF);
        panel_state.bluetooth.mode=FMER_BT_OFF;
    }
}
#else
static void bluetooth_panel_external(void) {}
static void bluetooth_panel_service(void)
{
    panel_state.bluetooth.available=0;panel_state.bluetooth.request=0;
    panel_state.bluetooth.state=FMER_BT_STATE_OFF;
}
#endif
#endif
