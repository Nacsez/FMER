/* FMER736 adaptation: see NOTICE and PROVENANCE.json for RAM placement,
 * retained diagnostics and RX qualification changes; original license retained. */
/* SPDX-License-Identifier: GPL-3.0-only OR MPL-2.0 */
/* The one radio, BLE's and BR/EDR's (Bluetooth MIDI and Bluetooth audio at the same time; docs/BT-CLASSIC.md §9.1).
 * Both stacks start it the first time they need it; whichever comes first runs the start-up, the other finds it up:
 *   rfs_rf_up(trims)   the radio's start-up (hal/fm1_ble.h fm1_ble_rf_init), once per boot -> 1 run now, 0 up already.
 *                      BLE (ble_hw_wl82.c ble_hw_wl82_start) and BR/EDR (bt/bt_inq.c bti_radio_up) both call it: a
 *                      second start-up under a live link would retune the radio under it
 *   rfs_le_ble(b, n)   BLE's baseband window (fm1_ble_bb_init with the driver's RAM): always, it is the LE block's owner;
 *                      after BR/EDR's stand-in window it takes the block over (that window carries no link)
 *   rfs_le_br(b, n)    BR/EDR's LE enable (stock V15 enables the LE block beside BR/EDR, BR §14): only while BLE has
 *                      not set its own window -> 1 done now. Over a live BLE it would move the window to a dummy and
 *                      clear BLE's interrupt enables (fm1_ble_bb_init's end), so it is skipped: the block is on already
 * Included by ble/ble_hw_wl82.c and bt/bt_inq.c after fm1_ble.h (the host tests: tests/bt_coex_test.c with counting
 * stand-ins). One byte of RAM. */
#ifndef FELUCCA_RF_SHARE_H
#define FELUCCA_RF_SHARE_H
enum { RFS_RF = 1u, RFS_LE_BLE = 2u, RFS_LE_BR = 4u };
static uint8_t rfs;                                     /* RFS_*: what has run this boot */

#if defined(FMER_EXPERIMENTAL_BLE) && FMER_EXPERIMENTAL_BLE
/* Isolated pre-audio qualification wrapper. No dependency on flash while RF
 * may change the memory path. Retain stage/hash/stack-canary evidence on reset. */
extern uint32_t _rt_start[], _rt_end[];
static __attribute__((section(".ram_text.rf_probe"),noinline)) uint32_t rf_probe_hash(void) {
    const volatile uint8_t *p=(const volatile uint8_t*)_rt_start;uint32_t h=2166136261u;
    while(p<(const volatile uint8_t*)_rt_end){h^=*p++;h*=16777619u;}
    /* The interpreted RF script remains RAM data, now in the ordinary startup
     * copy rather than executable RAM. Retain its complete integrity coverage. */
    p=(const volatile uint8_t*)ble_rf_prog;
    for(uint32_t i=0;i<sizeof ble_rf_prog;i++){h^=*p++;h*=16777619u;}return h;
}
/* Same read transaction as fm1_p33_read: no PMU configuration write. Bounded
 * separately here to keep the complete fatal diagnostic in startup-copied RAM. */
static __attribute__((section(".ram_text.rf_probe"),noinline)) uint32_t rf_probe_p33(uint32_t address) {
    uint32_t i,n,v=0;
    FM1_P33_CON=(FM1_P33_CON&~(1u<<8))|1u;
    for(i=0;i<3u;i++) {
        FM1_P33_DAT=i==0u?0x80u:i==1u?address:0x5eu;
        FM1_P33_CON|=1u<<4;(void)FM1_P33_CON;
        __asm__ volatile("csync" ::: "memory");n=100000u;
        while((FM1_P33_CON&(1u<<1)) && --n) {}
        if(!n)fm1_ble_bc.frame_probe[58]++;
        v=FM1_P33_DAT&255u;
    }
    FM1_P33_CON&=~((1u<<0)|(1u<<8));return v;
}
static __attribute__((section(".ram_text.rf_probe"),noinline)) void rf_probe_rails(uint32_t offset) {
    fm1_ble_bc.frame_probe[offset]=rf_probe_p33(6u);
    fm1_ble_bc.frame_probe[offset+1u]=rf_probe_p33(9u);
    fm1_ble_bc.frame_probe[offset+2u]=*(volatile uint32_t*)0x10014u;
    fm1_ble_bc.frame_probe[offset+3u]=*(volatile uint32_t*)0x119a8u;
    fm1_ble_bc.frame_probe[offset+4u]=*(volatile uint32_t*)0x119acu;
}
/* Capture the original exception before any optional diagnostic work. Never
 * dereference saved register values: effective bus addresses are derived offline. */
__attribute__((section(".ram_text.rf_probe"),noinline)) void fmer_rf_probe_fault_capture(const uint32_t *f,uint32_t count) {
    uint32_t i,bad=0,a=fm1_ble_bc.frame_probe[32];
    fm1_ble_bc.frame_probe[0]=0;fm1_ble_bc.frame_probe[30]=0;
    fm1_ble_bc.frame_probe[1]=0x736f0006u;fm1_ble_bc.frame_probe[2]=count;
    fm1_ble_bc.frame_probe[3]=(uint32_t)(uintptr_t)f;
    for(i=0;i<26u;i++)fm1_ble_bc.frame_probe[4u+i]=f[i];
    fm1_ble_bc.frame_probe[56]=fm1_ticks();
    __asm__ volatile("csync" ::: "memory");fm1_ble_bc.frame_probe[0]=0x46525032u;
    __asm__ volatile("csync" ::: "memory");
    /* The guard is our saved eight-word local array, only readable inside the
     * unchanged reviewed user-stack interval. Do not guess other stack data. */
    if(a>=0x1c74100u && a<=0x1c79000u-32u && !(a&3u)) {
        for(i=0;i<8u;i++)if(((volatile uint32_t*)a)[i]!=(0xA53C91E7u^(i*0x01010101u)))bad|=1u<<i;
        fm1_ble_bc.frame_probe[33]=bad;fm1_ble_bc.frame_probe[59]=1;
    }
    /* The optional RAM hash is deliberately absent in this observer-isolation probe. */
    rf_probe_rails(40u);
    __asm__ volatile("csync" ::: "memory");fm1_ble_bc.frame_probe[30]=0x44415441u;
    __asm__ volatile("csync" ::: "memory");
}
static __attribute__((section(".ram_text.rf_probe"),noinline)) void rf_probe_run(
    const uint8_t *a,const uint8_t *b,const uint8_t *c,const uint8_t *d) {
    volatile uint32_t guard[8];uint32_t i,bad=0;
    for(i=0;i<8u;i++)guard[i]=0xA53C91E7u^(i*0x01010101u);
    for(i=0;i<64u;i++)fm1_ble_bc.frame_probe[i]=0;
    for(i=0;i<4u;i++)fm1_ble_bc.frame_probe[60u+i]=rf_power_probe_values[i];
    fm1_ble_bc.frame_probe[34]=rf_power_probe_ready|(rf_power_probe_failed<<1);fm1_ble_bc.frame_probe[57]=rf_power_probe_timeouts;
    fm1_ble_bc.frame_probe[1]=0x736f0006u;fm1_ble_bc.frame_probe[32]=(uint32_t)(uintptr_t)guard;
    rf_probe_rails(35u);
    for(i=0;i<16u;i++)fm1_ble_bc.stack_probe[i]=0;
    fm1_ble_bc.stack_probe[1]=0x736f0006u;
    fm1_ble_bc.stack_probe[2]=rf_probe_p33(0u);
    {
        uint32_t cn,spv,sspv,uspv;
        __asm__ volatile("%0 = cnum" : "=r"(cn));
        __asm__ volatile("%0 = sp" : "=r"(spv));
        __asm__ volatile("%0 = ssp" : "=r"(sspv));
        __asm__ volatile("%0 = usp" : "=r"(uspv));
        fm1_ble_bc.stack_probe[3]=*(volatile uint32_t*)0x1eee004u;
        fm1_ble_bc.stack_probe[4]=cn;fm1_ble_bc.stack_probe[5]=spv;
        fm1_ble_bc.stack_probe[6]=sspv;fm1_ble_bc.stack_probe[7]=uspv;
        fm1_ble_bc.stack_probe[8]=0x50524531u;
        __asm__ volatile("csync" ::: "memory");fm1_ble_bc.stack_probe[0]=0x53504b31u;
    }
    fm1_ble_bc.probe[0]=0x52465031u;fm1_ble_bc.probe[1]=1;
    fm1_ble_bc.probe[2]=fm1_ticks();fm1_ble_bc.probe[3]=0;fm1_ble_bc.probe[7]=0;
    fm1_ble_bc.probe[4]=0xC71A52E9u;fm1_ble_bc.probe[5]=0;
    fm1_ble_bc.probe[8]=0;fm1_ble_bc.probe[9]=0;fm1_ble_bc.probe[10]=0;fm1_ble_bc.probe[11]=0;
    fm1_ble_bc.probe[6]=rf_probe_hash();fm1_ble_bc.probe[1]=2;
    fm1_ble_rf_init(a,b,c,d);
    fm1_ble_bc.probe[1]=3;fm1_ble_bc.probe[7]=rf_probe_hash();
    for(i=0;i<8u;i++)if(guard[i]!=(0xA53C91E7u^(i*0x01010101u)))bad|=1u<<i;
    fm1_ble_bc.probe[8]=bad;fm1_ble_bc.probe[9]=fm1_ble_rf_stat.sections;
    fm1_ble_bc.probe[10]=fm1_ble_rf_stat.ops;fm1_ble_bc.probe[11]=fm1_icfg();
    fm1_ble_bc.probe[5]=0x36E5AD16u;fm1_ble_bc.probe[3]=fm1_ticks();fm1_ble_bc.probe[1]=4;
}

#endif

static int rfs_rf_up(const uint8_t *x106, const uint8_t *x107, const uint8_t *x108, const uint8_t *x187)
{
    if (rfs & RFS_RF)
        return 0;
#if defined(FMER_EXPERIMENTAL_BLE) && FMER_EXPERIMENTAL_BLE
    void (*volatile run)(const uint8_t*,const uint8_t*,const uint8_t*,const uint8_t*)=rf_probe_run;
    uint32_t saved=fm1_icfg();fm1_irq_off();
    run(x106,x107,x108,x187);
    fm1_icfg_set(saved);if(saved&0x200u)fm1_irq_on();
#else
    fm1_ble_rf_init(x106,x107,x108,x187);
#endif
    rfs |= RFS_RF;
    return 1;
}
static int rfs_is_up(void) { return (rfs & RFS_RF) != 0u; }
static void rfs_le_ble(uint32_t base, uint32_t size)
{
    fm1_ble_bb_init(base, size);
    rfs |= RFS_LE_BLE;
}
static int rfs_le_br(uint32_t base, uint32_t size)
{
    if (rfs & (RFS_LE_BLE | RFS_LE_BR))
        return 0;
    fm1_ble_bb_init(base, size);
    rfs |= RFS_LE_BR;
    return 1;
}
#endif
