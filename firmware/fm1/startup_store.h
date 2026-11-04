/* SPDX-License-Identifier: GPL-3.0-only
 * Optional last-working-state checkpoint. Independent of named sounds/projects;
 * no HAL calls, playback state, radio identity or physical volume is persisted.
 */
#ifndef FMER_STARTUP_STORE_H
#define FMER_STARTUP_STORE_H
#include "bank_store.h"
enum { FMER_STARTUP_SLOT=32, FMER_STARTUP_HEADER=64,
       FMER_STARTUP_BYTES=FMER_STARTUP_HEADER+FMER_BANK_COMPACT,
       FMER_STARTUP_SETTLE_MS=10000u, FMER_STARTUP_INTERVAL_MS=60000u };
typedef struct {
 uint32_t seen_generation,seen_midi,stable_ms,last_attempt,saved_crc,saved_count;
 uint32_t dirty,last_result,loaded,load_result,seen,have_crc,failed;
} fmer_startup_policy_t;
static uint32_t fmer_startup_fingerprint(const uint8_t *wire,const fmer_midi_settings_t *midi)
{
 uint32_t crc=fmer_store_crc_update(0xffffffffu,wire,16);
 /* Native source generation and outer CRC describe a transfer, not music. */
 crc=fmer_store_crc_update(crc,wire+20,8);
 crc=fmer_store_crc_update(crc,wire+32,FMER_NATIVE_BYTES-32u);
 return fmer_store_crc_update(crc,midi->value,8)^0xffffffffu;
}
static void fmer_startup_policy_init(fmer_startup_policy_t *p,uint32_t now)
{memset(p,0,sizeof *p);p->last_attempt=now-FMER_STARTUP_INTERVAL_MS;}
static void fmer_startup_observe(fmer_startup_policy_t *p,uint32_t generation,uint32_t midi,uint32_t now)
{
 if(!p->seen){p->seen=1;p->seen_generation=generation;p->seen_midi=midi;p->stable_ms=now;return;}
 if(p->seen_generation!=generation || p->seen_midi!=midi){
  p->seen_generation=generation;p->seen_midi=midi;p->stable_ms=now;p->dirty=1;p->failed=0;
 }
}
static int fmer_startup_due(const fmer_startup_policy_t *p,uint32_t now,uint32_t safe)
{return safe && p->dirty && !p->failed && (uint32_t)(now-p->stable_ms)>=FMER_STARTUP_SETTLE_MS && (uint32_t)(now-p->last_attempt)>=FMER_STARTUP_INTERVAL_MS;}
static void fmer_startup_completed(fmer_startup_policy_t *p,uint32_t crc,uint32_t result,uint32_t now)
{
 p->last_attempt=now;p->last_result=result;p->failed=result!=0;
 if(!result){p->saved_crc=crc;p->have_crc=1;p->dirty=0;p->saved_count++;}
}
/* Old firmware does not count auxiliary generations. Pin the entire normal
 * directory, not merely 'greater than', so an old save with a numerically lower
 * generation still invalidates the checkpoint after a downgrade/re-upgrade. */
static uint32_t fmer_startup_catalog_crc(const fmer_store_t *s)
{
 uint32_t crc=0xffffffffu,i;uint8_t entry[16];
 for(i=0;i<32u;i++){
  memset(entry,0,sizeof entry);entry[0]=(uint8_t)i;
  if(s->slot[i].cell!=FMER_STORE_NO_CELL){fmer_store_wr64(entry+2,s->slot[i].generation);fmer_store_wr32(entry+10,s->slot[i].crc);fmer_store_wr16(entry+14,s->slot[i].length);}
  crc=fmer_store_crc_update(crc,entry,sizeof entry);
 }
 return crc^0xffffffffu;
}
static uint32_t fmer_startup_load(fmer_bank_t *b,fmer_store_t *s,uint8_t *wire,fmer_midi_settings_t *midi)
{
 uint32_t n,result,i;const uint8_t *p;
 if(b->layout!=3u || !s->auxiliary_slot)return FMER_STORE_EMPTY;
 result=fmer_store_load(s,FMER_STARTUP_SLOT,s->scratch,sizeof s->scratch,&n);if(result)return result;p=s->scratch;
 if(n!=FMER_STARTUP_BYTES || memcmp(p,"FMERBST1",8) || fmer_store_rd32(p+8)!=1u || fmer_store_rd32(p+12)!=FMER_STARTUP_BYTES)return FMER_STORE_VERIFY;
 if(fmer_store_rd32(p+16)!=b->epoch[0] || fmer_store_rd32(p+20)!=b->epoch[1] || fmer_store_rd32(p+24)!=b->project_epoch ||
    fmer_store_rd64(p+28)!=b->layout_generation || fmer_store_rd16(p+44)!=b->fx_default || fmer_store_rd64(p+48)!=b->meta_generation)return FMER_STORE_EMPTY;
 if(fmer_store_rd32(p+56)!=fmer_startup_catalog_crc(s))return FMER_STORE_EMPTY;
 if(p[46]||p[47])return FMER_STORE_VERIFY;for(i=60;i<64;i++)if(p[i])return FMER_STORE_VERIFY;
 memcpy(midi->value,p+36,8);if(!fmer_midi_settings_valid(midi))return FMER_STORE_VERIFY;
 return fmer_bank_unpack(p+FMER_STARTUP_HEADER,wire)?FMER_STORE_OK:FMER_STORE_VERIFY;
}
static uint32_t fmer_startup_save(fmer_bank_t *b,fmer_store_t *s,const uint8_t *wire,const fmer_midi_settings_t *midi)
{
 uint32_t result;uint8_t *p;
 if(b->layout!=3u)return FMER_STORE_NOT_READY;
 if(!fmer_midi_settings_valid(midi)||fmer_native_validate(wire,FMER_NATIVE_BYTES)!=FMER_NATIVE_OK)return FMER_STORE_ARGUMENT;
 if(!b->meta_generation){result=fmer_bank_initialize(b,s);if(result)return result;}
 p=s->scratch;memset(p,0,FMER_STARTUP_HEADER);memcpy(p,"FMERBST1",8);
 fmer_store_wr32(p+8,1u);fmer_store_wr32(p+12,FMER_STARTUP_BYTES);
 fmer_store_wr32(p+16,b->epoch[0]);fmer_store_wr32(p+20,b->epoch[1]);fmer_store_wr32(p+24,b->project_epoch);
 fmer_store_wr64(p+28,b->layout_generation);memcpy(p+36,midi->value,8);fmer_store_wr16(p+44,b->fx_default);fmer_store_wr64(p+48,b->meta_generation);
 fmer_store_wr32(p+56,fmer_startup_catalog_crc(s));
 fmer_bank_pack(wire,p+FMER_STARTUP_HEADER);
 return fmer_store_save_owned(s,FMER_STARTUP_SLOT,p,FMER_STARTUP_BYTES,1u);
}
#endif
