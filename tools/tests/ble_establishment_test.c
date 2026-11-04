/* SPDX-License-Identifier: GPL-3.0-only
 * Actual source stack/driver under the existing fake baseband. No hardware.
 * Full diagnostic rings OFF: these observations must survive production flags.
 */
#include "ble_establishment.h"
static uint32_t fake_audio_halves,fake_audio_us,inject_handoff_stage;
static uint32_t inject_rx_completion;
static void handoff_observation(uint32_t kind,uint32_t a,uint32_t b,uint32_t c);
static void rx_observation(uint32_t stage,uint32_t elapsed,uint32_t tog,uint32_t stat,uint32_t len,uint32_t adv);
#define FMER_BLE_AUDIO_HALVES() fake_audio_halves
#define FMER_BLE_AUDIO_LAST_US() fake_audio_us
#undef BLE_EST_RECORD
#define BLE_EST_RECORD(kind,a,b,c) handoff_observation((kind),(a),(b),(c))
#undef BLE_EST_RX
#define BLE_EST_RX(stage,elapsed,tog,stat,len,adv) rx_observation((stage),(elapsed),(tog),(stat),(len),(adv))
#define main upstream_central_driver_main
#include "tests/bt/ble_central_driver_test.c"
#undef main

/* Model an audio preemption between actual driver publication stages. This
 * validates observation boundaries, not the physical radio's scheduling. */
static void handoff_observation(uint32_t kind,uint32_t a,uint32_t b,uint32_t c)
{
    fmer_ble_est_record(kind,a,b,c);
    if(kind==FMER_BE_HANDOFF&&inject_handoff_stage==c+1u){
        fake_audio_halves++;fake_audio_us=1000u;fk.ticks+=1000u*FM1_TICKS_PER_US;
        inject_handoff_stage=0;
    }
}
static void rx_observation(uint32_t stage,uint32_t elapsed,uint32_t tog,uint32_t stat,uint32_t len,uint32_t adv)
{
    fmer_ble_rx_record(stage,elapsed,tog,stat,len,adv);
    /* A simulated DMA status update between observations. This validates the
     * raw snapshot distinction, not a physical CRC/completion time. */
    if(!stage&&inject_rx_completion){CB->rxstat[(tog>>24)&1u]=0x9401u;inject_rx_completion=0;}
}

static void incoming_irq(const uint8_t pdu[36],int late)
{
    uint32_t b=CB->rxtog&1u;
    memcpy(bb.rx[b].buf+HW_SWHDR,pdu+2,34);
    CB->rxahdr[b]=pdu[0];CB->rxdhdr[b]=34u<<8;CB->rxstat[b]=1;
    CB->rxbufcntl[b]|=1u;CB->rxtog^=1u;
    if(late)ble_wl82_event_irq();else ble_wl82_rx_irq();
}

int main(void)
{
    uint32_t words[FMER_BLE_ESTABLISHMENT_WORDS],again[FMER_BLE_ESTABLISHMENT_WORDS],old_stops;
    uint8_t incoming[36];struct ble_hw_conn connection;
    upstream_central_driver_main();
    fmer_ble_establishment_copy(words,1);
    check("scalar diagnostics survive BLE_DIAG0: real target hits/stale reports and master connections",
          !BLE_DIAG && words[0]==6 && words[1]==1 && words[2]>4 && words[3]==2 && words[4]>4 && words[5]>0);
    check("central connections do not invent peripheral handoff or audio observations",
          FMER_BLE_ESTABLISHMENT_WORDS==42u&&words[33]==0xffffffffu&&words[41]==0xffffffffu);
    check("actual central setup records its interval, transmit window and offset",
          words[24]==llc.c.interval&&words[25]==llc.c.win_size&&words[26]==llc.c.win_offset&&words[27]==0);
    check("late first anchors and 0x3E retain establishment reason and no invented good reception",
          words[11]>=7 && words[12]>0 && words[13]!=65535 && words[15]==65535 &&
          words[17]==BLE_ERR_CONN_FAILED && words[18]==BDC_ESTABLISH && words[19]>60000);
    fmer_ble_establishment_copy(again,1);
    check("read-only copies retain all counters",!memcmp(words,again,sizeof words));
    old_stops=words[20];fkb.busy_us=200;hw_stop(BDS_CONN,100);
    fmer_ble_establishment_copy(words,1);
    check("bounded stop timeout records path/duration and increments only once",
          words[20]==old_stops+1 && words[21]==BDS_CONN && words[22]==100 && words[23]==1);

    /* Build a valid incoming CONNECT_IND from the actual central encoder, with
     * the peer as initiator and this instrument as advertiser. */
    memcpy(incoming,llc.cind,sizeof incoming);memcpy(incoming+2,PEER,6);memcpy(incoming+8,OWN,6);
    ble_enable(0);ble_enable(1);
    check("malformed incoming request rejected by actual LL",!ble_ll_hw_connect_ind(incoming,2));
    incoming[8]^=1;
    check("other advertiser request rejected by actual LL",!ble_ll_hw_connect_ind(incoming,sizeof incoming));
    fmer_ble_establishment_copy(words,1);
    check("incoming rejection counts and last reason distinguish peer-side admission",
          words[6]==0 && words[7]==2 && words[8]==BDR_ADVA);
    incoming[8]^=1;
    check("reviewed incoming request accepted",ble_ll_hw_connect_ind(incoming,sizeof incoming));
    fmer_ble_establishment_copy(words,1);
    check("peripheral start resets only per-connection observations, retains cumulative history",
          words[3]==1 && words[6]==1 && words[7]==2 && words[8]==0 && words[9]==0 &&
          words[10]==0 && words[11]>=7 && words[13]==65535 && words[15]==65535 && words[17]==0);

    CB->rxbufcntl[0]=1;CB->rxdhdr[0]=1;CB->rxstat[0]=2;CB->rxtog=1;CB->evtcount=3;
    hw_rx_service();fmer_ble_establishment_copy(words,1);
    check("CRC-bad packet is never reported as first valid reception",words[15]==65535);
    CB->rxbufcntl[1]=1;CB->rxdhdr[1]=1;CB->rxstat[1]=1;CB->rxtog=0;CB->evtcount=4;
    hw_rx_service();fk.col3=5;ble_wl82_event_irq();fmer_ble_establishment_copy(words,1);
    check("first valid RX and event retain their actual counters and timestamps",
          words[13]==4 && words[14]>0 && words[15]==4 && words[16]>0);
    CB->rxbufcntl[0]=1;CB->rxdhdr[0]=9;CB->rxstat[0]=1;CB->rxtog=1;CB->evtcount=5;
    hw_rx_service();fk.col3=6;ble_wl82_event_irq();fmer_ble_establishment_copy(again,1);
    check("later packets do not overwrite first observations",words[13]==again[13] && words[14]==again[14] &&
          words[15]==again[15] && words[16]==again[16]);
    ll_close_by(BLE_ERR_REMOTE_USER,BDC_PEER);fmer_ble_establishment_copy(words,1);
    check("peer termination remains distinguishable from establishment failure",
          words[17]==BLE_ERR_REMOTE_USER && words[18]==BDC_PEER && words[19]>0);

    connection=llc.c;ble_hw_conn_start(&connection);fk.ticks=0xfffffff0u;hwd.conn_t0=0xffffff00u;
    fk.col3=2;ble_wl82_event_irq();fmer_ble_establishment_copy(words,0);
    check("unavailable flag remains explicit and unsigned first-event timing is bounded across wrap",
          words[1]==0 && words[13]==1 && words[14]<1000);

    ble_enable(0);ble_enable(1);fk.col3=0;incoming_irq(incoming,0);
    fmer_ble_establishment_copy(words,1);
    check("actual advertising RX IRQ records adopted parameters and both setup latencies",
          words[3]==1&&words[24]==llc.c.interval&&words[25]==llc.c.win_size&&words[26]==llc.c.win_offset&&
          words[27]==1&&words[28]>0&&words[28]<2000&&words[29]==words[28]);
    check("a new connection resets per-connection event observations",words[30]==0&&words[31]==0&&words[32]==0xffffffffu);
    check("actual peripheral stages retain monotonic elapsed times and unchanged audio count",
          words[33]<=words[34]&&words[34]<=words[35]&&words[35]<=words[28]&&
          words[36]==fake_audio_halves&&words[37]==words[36]&&words[38]==words[36]&&
          words[39]==words[36]&&words[40]==words[36]&&words[41]==fake_audio_us);
    fk.ticks+=100u*FM1_TICKS_PER_US;ble_wl82_event_irq();fmer_ble_establishment_copy(words,1);
    fk.ticks+=100u*FM1_TICKS_PER_US;ble_wl82_event_irq();fmer_ble_establishment_copy(again,1);
    check("zero-column3 interrupts are counted independently of the first opened connection event",
          words[30]==1&&words[31]==1&&words[32]>0&&words[32]<1000&&words[13]==65535&&
          again[30]==2&&again[31]==2&&again[32]==words[32]);
    fk.col3=1;ble_wl82_event_irq();fmer_ble_establishment_copy(words,1);
    check("the first opened event follows earlier zero-column3 IRQs without rewriting them",
          words[30]==3&&words[31]==2&&words[13]==0&&words[14]>words[32]);

    ll_close_by(BLE_ERR_REMOTE_USER,BDC_PEER);
    ble_enable(0);ble_enable(1);fk.col3=0;
    check("event fallback fixture starts a fresh advertising session",bll.state==LL_ADV&&drv.state==HW_ADV);
    incoming_irq(incoming,1);
    fmer_ble_establishment_copy(words,1);
    check("event fallback is explicit; no invented RX-IRQ latency without a preceding advertising RX IRQ",
          words[3]==1&&words[27]==2&&words[28]>0&&words[29]==0xffffffffu&&words[30]==1&&words[31]==1&&words[36]==0xffffffffu);
    BLE_EST_RECORD(FMER_BE_ADV_RX,0xfffffff0u,0,0);
    BLE_EST_RECORD(FMER_BE_PERIPHERAL_SETUP,7u,0x00000020u,24u);
    fmer_ble_establishment_copy(words,1);
    check("RX-to-setup tick subtraction is unsigned across the timer wrap",words[29]==2u);
    {
        uint32_t stage,start_log,j;
        for(stage=1;stage<=3;stage++){
            ll_close_by(BLE_ERR_REMOTE_USER,BDC_PEER);ble_enable(0);ble_enable(1);fk.col3=0;
            fake_audio_halves=0xffffffffu;fake_audio_us=0;inject_handoff_stage=stage;
            start_log=fk.log_n;
            incoming_irq(incoming,0);fmer_ble_establishment_copy(words,1);
            check("completed audio preemption is localized, including counter wrap",
                  words[36]==0xffffffffu&&words[37]==0xffffffffu&&words[40]==0&&words[41]==1000&&
                  words[38]==(stage==1?0u:0xffffffffu)&&words[39]==(stage<=2?0u:0xffffffffu));
            check("injected preemption contributes elapsed time only after its actual stage",
                  words[28]>=words[33]+1000u&&
                  (stage!=1u||words[34]>=words[33]+1000u)&&
                  (stage!=2u||words[35]>=words[34]+1000u));
            for(j=start_log;j<fk.log_n;j++)check("peripheral handoff never resets anchor columns0 or14",
                 (fk.log[j&63u]>>16)!=0u&&(fk.log[j&63u]>>16)!=14u);
            check("column publication values retain accepted state and interval",
                 fk.col[2]==(7u<<12)&&fk.col[1]==2u*llc.c.interval&&fk.col[15]==0x8000u);
        }
    }
    {
        uint32_t rx[16],saved[16],b,k,serial,startlog;
        /* Predicate admission is read-only and narrower than the legacy parser. */
        {
            uint8_t generation;uint16_t toggle,status,header,length;uint32_t tick,log;
            uint8_t *payload;
            ll_close_by(BLE_ERR_REMOTE_USER,BDC_PEER);ble_enable(0);ble_enable(1);
            b=CB->rxtog&1u;payload=bb.rx[b].buf+HW_SWHDR;
            memcpy(payload,incoming+2,34);CB->rxahdr[b]=incoming[0];
            CB->rxdhdr[b]=34u<<8;CB->rxstat[b]=0x9401u;CB->rxbufcntl[b]=0;CB->rxtog^=1u;
            generation=drv.gen;toggle=CB->rxtog;status=CB->rxstat[b];header=CB->rxahdr[b];length=CB->rxdhdr[b];
            tick=fk.ticks;log=fk.log_n;
            check("completed real direct-CB packet admits shortcut",hw_adv_complete_cind(b,BDF_TOG_PREV,generation));
            check("predicate has no timer/MMIO writes",fk.ticks==tick&&fk.log_n==log);
            check("wrong generation and buffer cannot shortcut",!hw_adv_complete_cind(b,BDF_TOG_PREV,(uint8_t)(generation+1u))&&
                !hw_adv_complete_cind(2u,BDF_TOG_PREV,generation)&&!hw_adv_complete_cind(b^1u,BDF_TOG_PREV,generation));
            for(k=0;k<5u;k++)if(k!=BDF_TOG_PREV)check("other find rules retain fallback",!hw_adv_complete_cind(b,(uint8_t)k,generation));
            drv.state=HW_OFF;check("stopped advertising cannot shortcut",!hw_adv_complete_cind(b,BDF_TOG_PREV,generation));drv.state=HW_ADV;
            CB->rxtog^=1u;check("moved DMA buffer cannot shortcut",!hw_adv_complete_cind(b,BDF_TOG_PREV,generation));CB->rxtog=toggle;
            for(k=0;k<16u;k++)if(k!=1u){CB->rxstat[b]=(uint16_t)(0x9400u|k);check("unknown/bad status retains fallback",!hw_adv_complete_cind(b,BDF_TOG_PREV,generation));}CB->rxstat[b]=status;
            CB->rxahdr[b]=0;check("synthetic header cannot shortcut",!hw_adv_complete_cind(b,BDF_TOG_PREV,generation));
            CB->rxahdr[b]=3;check("SCAN_REQ cannot shortcut",!hw_adv_complete_cind(b,BDF_TOG_PREV,generation));CB->rxahdr[b]=header;
            for(k=0;k<36u;k++)if(k!=34u){CB->rxdhdr[b]=(uint16_t)(k<<8);check("noncanonical length retains fallback",!hw_adv_complete_cind(b,BDF_TOG_PREV,generation));}CB->rxdhdr[b]=length;
            payload[6]^=1;check("other advertiser cannot shortcut",!hw_adv_complete_cind(b,BDF_TOG_PREV,generation));payload[6]^=1;
            memset(payload,0,6);check("empty initiator cannot shortcut",!hw_adv_complete_cind(b,BDF_TOG_PREV,generation));memcpy(payload,incoming+2,34);
            memcpy(payload,incoming,36);check("buffer-header layout cannot shortcut",!hw_adv_complete_cind(b,BDF_TOG_PREV,generation));
            hw_rx_wipe(b);check("rearmed stale buffer cannot shortcut",!hw_adv_complete_cind(b,BDF_TOG_PREV,generation));
        }
        for(k=0;k<3u;k++){
            ll_close_by(BLE_ERR_REMOTE_USER,BDC_PEER);
            ble_enable(0);ble_enable(1);fk.col3=0;b=CB->rxtog&1u;
            memcpy(bb.rx[b].buf+HW_SWHDR,incoming+2,34);
            CB->rxahdr[b]=incoming[0];CB->rxdhdr[b]=34u<<8;
            CB->rxstat[b]=k?0u:0x9401u;CB->rxbufcntl[b]=0;CB->rxtog^=1u;
            CB->lastchmap=0x4327u;CB->advidx=0xc4e2u;CB->ifscnt=0x8295u;
            inject_rx_completion=k==1u;startlog=fk.log_n;
            ble_wl82_rx_irq();fmer_ble_rx_observation_copy(rx,1);
            check("real driver skips wait only after known-good direct-CB completion",
                  rx[0]==1&&rx[1]==1&&rx[2]==fmer_ble_est.connection_serial&&rx[3]==1&&rx[4]==3&&
                  rx[5]<400u&&(k==2u?rx[10]>=400u:rx[10]<400u)&&rx[15]==0);
            check("raw buffer rule, header, length and undocumented channel-related CB values preserved",
                  ((rx[6]>>16)&255u)==0&&((rx[6]>>24)&1u)==b&&(rx[6]>>25)==BDF_TOG_PREV&&
                  (rx[7]>>16)==incoming[0]&&rx[8]==(0x4327u<<16|0x2200u)&&rx[9]==0x8295c4e2u&&
                  rx[12]==((uint32_t)incoming[0]<<16|(k==2u?0u:0x9401u)));
            check("status0 first-find remains visible separately from later hardware-good status",
                  (rx[7]&65535u)==(k?0u:0x9401u)&&(rx[12]&65535u)==(k==2u?0u:0x9401u));
            for(serial=startlog;serial<fk.log_n;serial++)check("observer never adds peripheral anchor writes",
                  (fk.log[serial&63u]>>16)!=0u&&(fk.log[serial&63u]>>16)!=14u);
            memcpy(saved,rx,sizeof rx);fmer_ble_rx_observation_copy(rx,1);
            check("RX observation reads do not clear retained data",!memcmp(saved,rx,sizeof rx));
        }
        serial=fmer_ble_est.connection_serial;
        ll_close_by(BLE_ERR_REMOTE_USER,BDC_PEER);
        ble_enable(0);ble_enable(1);b=CB->rxtog&1u;
        memcpy(bb.rx[b].buf+HW_SWHDR,incoming+2,34);
        CB->rxahdr[b]=incoming[0];CB->rxdhdr[b]=34u<<8;CB->rxstat[b]=2;CB->rxtog^=1u;
        ble_wl82_rx_irq();
        check("bad-status packet clears pending snapshots without inventing accepted connection",
              fmer_ble_est.connection_serial==serial&&fmer_be_rx_pending_seen==0);
        b=CB->rxtog&1u;memcpy(bb.rx[b].buf+HW_SWHDR,incoming+2,34);
        bb.rx[b].buf[HW_SWHDR+33]=0; /* invalid hop: HW sees a CIND, LL rejects it */
        CB->rxahdr[b]=incoming[0];CB->rxdhdr[b]=34u<<8;CB->rxstat[b]=1;CB->rxtog^=1u;
        ble_wl82_rx_irq();
        check("LL-rejected request clears both staged observations and preserves accepted serial",
              fmer_ble_est.connection_serial==serial&&fmer_be_rx_pending_seen==0);
        b=CB->rxtog&1u;memcpy(bb.rx[b].buf+HW_SWHDR,incoming+2,12);
        CB->rxahdr[b]=(incoming[0]&0xf0u)|3u;CB->rxdhdr[b]=12u<<8;CB->rxstat[b]=1;CB->rxtog^=1u;
        ble_wl82_rx_irq();
        check("SCAN_REQ observations cannot leak into a later connection",
              fmer_ble_est.connection_serial==serial&&fmer_be_rx_pending_seen==0);
        check("direct LL acceptance fixture remains valid",ble_ll_hw_connect_ind(incoming,36));
        fmer_ble_rx_observation_copy(rx,1);
        check("a later acceptance without CB capture cannot reuse rejected packet snapshots",rx[4]==0);
        for(k=5;k<16;k++)check("unobserved RX words remain zero",rx[k]==0);
        ll_close_by(BLE_ERR_REMOTE_USER,BDC_PEER);
        ble_enable(0);ble_enable(1);incoming_irq(incoming,1);fmer_ble_rx_observation_copy(rx,1);
        check("event fallback has its own two observations",rx[3]==1&&rx[4]==3&&rx[10]>=rx[5]);
        BLE_EST_RECORD(FMER_BE_BEGIN,2,0,0);fmer_ble_rx_observation_copy(rx,1);
        check("central connection cannot retain previous peripheral CB snapshots",rx[3]==2&&rx[4]==0);
        for(k=5;k<16;k++)check("central raw RX words remain zero",rx[k]==0);
        fmer_ble_rx_observation_copy(rx,0);check("unavailable stays explicit",rx[1]==0);
    }
    printf("%s\n",fails?"FMER establishment diagnostics: FAILED":"FMER establishment diagnostics: all passed");
    return fails!=0;
}
