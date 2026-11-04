/* SPDX-License-Identifier: GPL-3.0-only
 * FMER bounded early-boot clock normalization, 2026.
 * The PLL/mux sequence is adapted from MIT-licensed m-bootloader platform.c,
 * Copyright (c) 2026 Julius Vitkauskas, commit
 * 64b74d009e6d21fe85ca60754b7c01d438214804, hal_clock_a(). Its license and
 * unchanged source are retained under third_party/m_bootloader/.
 *
 * NOT a runtime frequency control. Call through a volatile far pointer with
 * interrupts OFF, RAM copied, existing supply checks complete, and before any
 * LCD, DSP, USB, audio or RF initialization. Unknown input states are untouched.
 * Every instruction/constant on a mutation/failure path must remain in RAM.
 * After a mutation fails, never return through possibly unsafe XIP: record the
 * failure and wait for the already-armed watchdog. The caller passes the
 * retained fmer_boot.failed counter, which makes the next startup use rescue.
 * Register readback is not an electrical PLL-lock/frequency measurement.
 */
#pragma once
#include <stdint.h>

#ifndef FMER_CLOCK_READ32
#define FMER_CLOCK_READ32(a) (*(volatile uint32_t *)(uintptr_t)(a))
#define FMER_CLOCK_WRITE32(a,v) (*(volatile uint32_t *)(uintptr_t)(a)=(v))
#define FMER_CLOCK_SYNC() __asm__ volatile("csync" ::: "memory")
#define FMER_CLOCK_FATAL_WAIT() do { for (;;) __asm__ volatile("nop" ::: "memory"); } while (0)
#define FMER_CLOCK_RAM __attribute__((section(".ram_text.clock_boot"),noinline,used))
#else
#define FMER_CLOCK_RAM
#endif

#define FMER_CLOCK_MAGIC 0x434c4b31u
enum {
    FMER_CLOCK_UNCHECKED=0, FMER_CLOCK_ALREADY_360=1, FMER_CLOCK_NORMALIZED_360=2,
    FMER_CLOCK_REFUSED=3, FMER_CLOCK_FAILED=4
};
enum {
    FMER_CLOCK_ERROR_NONE=0, FMER_CLOCK_ERROR_PROFILE=1, FMER_CLOCK_ERROR_TIMER=2,
    FMER_CLOCK_ERROR_CACHE=3, FMER_CLOCK_ERROR_READBACK=4, FMER_CLOCK_ERROR_PRESERVATION=5
};
typedef struct {
    uint32_t div,gate,source,pll0,pll0_fraction,pll1,pll1_fraction;
    uint32_t sfc,spi,iomap,cache,timer;
} fmer_clock_snapshot_t;
typedef struct {
    uint32_t magic,schema,status,error,stage,writes,elapsed_ticks;
    uint32_t input_system_hz,output_system_hz;
    fmer_clock_snapshot_t before,after;
} fmer_clock_boot_t;

static FMER_CLOCK_RAM void fmer_clock_capture(fmer_clock_snapshot_t *s) {
    s->div=FMER_CLOCK_READ32(0x10008u);s->gate=FMER_CLOCK_READ32(0x1000cu);
    s->source=FMER_CLOCK_READ32(0x10014u);s->pll0=FMER_CLOCK_READ32(0x119a0u);
    s->pll0_fraction=FMER_CLOCK_READ32(0x119a4u);s->pll1=FMER_CLOCK_READ32(0x119a8u);
    s->pll1_fraction=FMER_CLOCK_READ32(0x119acu);s->sfc=FMER_CLOCK_READ32(0x40200u);
    s->spi=FMER_CLOCK_READ32(0x11c00u);s->iomap=FMER_CLOCK_READ32(0x5101cu);
    s->cache=FMER_CLOCK_READ32(0x1eee008u);s->timer=FMER_CLOCK_READ32(0x10800u);
}

/* TIMER4 is oscillator-derived, unlike the system-derived TIMER0 in the
 * source helper. Independent count bound also handles a stopped TIMER4. */
static FMER_CLOCK_RAM int fmer_clock_wait(uint32_t us) {
    uint32_t start=FMER_CLOCK_READ32(0x10804u),left=150000u;
    while((uint32_t)(FMER_CLOCK_READ32(0x10804u)-start)<us*24u)
        if(!--left)return 0;
    return 1;
}

static FMER_CLOCK_RAM int fmer_clock_rmw(fmer_clock_boot_t *s,uint32_t address,uint32_t mask,uint32_t bits) {
    uint32_t expected=(FMER_CLOCK_READ32(address)&~mask)|(bits&mask);
    s->stage++;FMER_CLOCK_WRITE32(address,expected);s->writes++;FMER_CLOCK_SYNC();
    if(FMER_CLOCK_READ32(address)!=expected){s->error=FMER_CLOCK_ERROR_READBACK;return 0;}
    return 1;
}

static FMER_CLOCK_RAM int fmer_clock_boot_prepare(fmer_clock_boot_t *s,volatile uint32_t *early_failures) {
    uint32_t start=FMER_CLOCK_READ32(0x10804u),left,saved_failures;
    s->magic=FMER_CLOCK_MAGIC;s->schema=1;s->status=FMER_CLOCK_UNCHECKED;
    s->error=0;s->stage=0;s->writes=0;s->elapsed_ticks=0;s->input_system_hz=0;s->output_system_hz=0;
    fmer_clock_capture(&s->before);
    /* Both reviewed stock configurations request24MHz OSC, HSB_DIV1/LSB_DIV2.
     * PLL0's fixed480MHz reference is common. Reserved/other clock fields are
     * retained. Source and auxiliary PLL fields identify the two exact modes. */
    if((s->before.div&0x30700u)!=0x10200u || !(s->before.gate&0x100u) ||
       s->before.pll0!=0x45400203u || s->before.pll0_fraction!=0x3f503026u ||
       (s->before.timer&0x0fu)!=9u)goto refused;
    if((s->before.source&255u)==6u && s->before.pll1==0x0940022bu && s->before.pll1_fraction==0x0750310cu){
        s->input_system_hz=s->output_system_hz=360000000u;s->status=FMER_CLOCK_ALREADY_360;
        fmer_clock_capture(&s->after);s->elapsed_ticks=FMER_CLOCK_READ32(0x10804u)-start;return 1;
    }
    if((s->before.source&255u)!=2u || s->before.pll1 || s->before.pll1_fraction)goto refused;
    s->input_system_hz=320000000u;
    if(!fmer_clock_wait(2u)){s->error=FMER_CLOCK_ERROR_TIMER;goto refused;}
    left=150000u;
    while(!(FMER_CLOCK_READ32(0x1eee008u)&0x4000u) || (FMER_CLOCK_READ32(0x40200u)&0x80000000u))
        if(!--left){s->error=FMER_CLOCK_ERROR_CACHE;goto refused;}
    /* Arm rescue BEFORE the first clock write. Even a core/bus fault before
     * software can record failure must not automatically repeat this change. */
    saved_failures=*early_failures;*early_failures=2u;FMER_CLOCK_SYNC();
    /* Same order/masks/constants as pinned hal_clock_a. Delays use the unchanged
     * oscillator and are bounded. No SFC/SPI, oscillator, rail or flash writes. */
#define FMER_CLOCK_SET(a,m,b) do {if(!fmer_clock_rmw(s,(a),(m),(b)))goto failed;}while(0)
#define FMER_CLOCK_PAUSE(us) do {if(!fmer_clock_wait(us)){s->error=FMER_CLOCK_ERROR_TIMER;goto failed;}}while(0)
    FMER_CLOCK_SET(0x1000cu,2u,0u);FMER_CLOCK_PAUSE(20u);
    FMER_CLOCK_SET(0x1000cu,0x100u,0u);FMER_CLOCK_PAUSE(20u);
    FMER_CLOCK_SET(0x10014u,255u,6u);
    FMER_CLOCK_SET(0x119a0u,0xffffffffu,0x45400200u);
    FMER_CLOCK_SET(0x119a4u,0xffffffffu,0x3f503026u);
    FMER_CLOCK_SET(0x119a0u,1u,1u);FMER_CLOCK_PAUSE(100u);
    FMER_CLOCK_SET(0x119a0u,2u,2u);
    FMER_CLOCK_SET(0x119a8u,3u,0u);
    FMER_CLOCK_SET(0x119a8u,(31u<<2)|(1u<<7)|(3u<<8)|(1u<<10)|(3u<<22)|(3u<<24)|(3u<<26),
                   (10u<<2)|(2u<<8)|(1u<<22)|(1u<<24)|(2u<<26));
    FMER_CLOCK_SET(0x119acu,0xfffu|(7u<<12)|(15u<<15)|(3u<<20)|(3u<<22)|(7u<<24),
                   268u|(3u<<12)|(1u<<20)|(1u<<22)|(7u<<24));
    FMER_CLOCK_SET(0x119a8u,1u,1u);FMER_CLOCK_PAUSE(100u);
    FMER_CLOCK_SET(0x119a8u,2u,2u);FMER_CLOCK_PAUSE(900u);
    FMER_CLOCK_SET(0x1000cu,0xc0u,0xc0u);
    FMER_CLOCK_SET(0x10008u,0x30700u,0x10200u);
    FMER_CLOCK_SET(0x1000cu,0x100u,0x100u);
#undef FMER_CLOCK_SET
#undef FMER_CLOCK_PAUSE
    FMER_CLOCK_SYNC();fmer_clock_capture(&s->after);
    if((s->after.div&0x30700u)!=0x10200u || !(s->after.gate&0x100u) ||
       (s->after.source&255u)!=6u || s->after.pll0!=0x45400203u || s->after.pll0_fraction!=0x3f503026u ||
       s->after.pll1!=0x0940022bu || s->after.pll1_fraction!=0x0750310cu){s->error=FMER_CLOCK_ERROR_READBACK;goto failed;}
    if(((s->after.sfc^s->before.sfc)&0x7fffffffu) || s->after.spi!=s->before.spi || s->after.iomap!=s->before.iomap ||
       s->after.timer!=s->before.timer){s->error=FMER_CLOCK_ERROR_PRESERVATION;goto failed;}
    s->status=FMER_CLOCK_NORMALIZED_360;s->output_system_hz=360000000u;
    s->elapsed_ticks=FMER_CLOCK_READ32(0x10804u)-start;*early_failures=saved_failures;FMER_CLOCK_SYNC();return 1;
refused:
    if(!s->error)s->error=FMER_CLOCK_ERROR_PROFILE;
    s->status=FMER_CLOCK_REFUSED;fmer_clock_capture(&s->after);
    s->elapsed_ticks=FMER_CLOCK_READ32(0x10804u)-start;return 0;
failed:
    s->status=FMER_CLOCK_FAILED;s->output_system_hz=0;
    fmer_clock_capture(&s->after);s->elapsed_ticks=FMER_CLOCK_READ32(0x10804u)-start;
    *early_failures=2u;FMER_CLOCK_SYNC();
    /* Retained fmer_boot.pending is already1. The next fm1_cstart increments
     * failed to3 and chooses rescue before main_loop: it skips this operation,
     * RF and DSP, keeping the existing MIDI/OTA/ROM recovery interface alive. */
    FMER_CLOCK_FATAL_WAIT();return 0;
}
