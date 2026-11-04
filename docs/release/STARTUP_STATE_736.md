# Startup recall - 736 revision 2

3 November 2026. Source/host verification record; target qualification is recorded separately by the release owner.

## User behavior

The instrument recalls the latest verified working setup after power-on: playing mode (6V, four mono tracks, or mono glide), selected/edited instrument, shared effects, modulation, the current sixteen-pattern project and song arrangement, and MIDI settings. This is a separate checkpoint; named instruments and projects remain independent.

Power-on always leaves playback stopped, held notes cleared, Bluetooth Off, and USB in PC/normal mode. Physical master volume follows its knob. Connection sessions, transient key states and the current menu page are not recalled.

Changes become eligible after ten seconds without another state edit. Automatic writing also requires at least one second of **exact digital silence**, no active voices, stopped playback/recording, no held keys/buttons, no pending control/MIDI/import work, no USB audio stream or USB-host session, and Bluetooth fully Off. There is at most one automatic attempt per minute. Automatic recall never disconnects Bluetooth or interrupts a stream to make room for a write. Therefore continuous performance, a sustained effect tail, a radio session, or abrupt power-off can postpone the latest unsaved setup. Use explicit Save/Profile when a durable checkpoint is needed immediately; these use the existing visible quiet-save handoff and close Bluetooth as before.

GLO > INFO adds one status row: `STARTUP NONE`, `SAVED`, `PENDING`, `WAIT`, or `FAILED`. A canceled attempt caused by an incoming key/edit waits again. A storage/verification failure remains visible and does not retry continuously; a subsequent deliberate state change permits another bounded attempt. Startup recall is convenience recovery, not a substitute for named project saves or backups.

Explicit sound Save, project Save, MIDI Profile Save, and personal FX-default Save also checkpoint the coherent working setup during their existing paused storage operation. Failure of this additional checkpoint is reported separately and does not falsely report an already successful named save as failed. Bank/project/default resets invalidate prior startup state logically; they do not silently save the old working state back immediately.

## Storage boundaries and compatibility

The physical journal remains `0x97000..0xE0000`: 73 existing 4-KiB sectors. No boot, calibration, identity, updater or trailer region changes. Existing `FMERBNK4` metadata and native-v12 interchange formats remain unchanged.

The optional startup record uses logical slot32, unused by layout3 instruments/projects, and a distinct `FMERAUX1` owner header. Older firmware treats these cells as foreign, retaining its complete normal instrument/project catalog. No automatic migration/formatting is introduced. A maximum of two dynamically selected auxiliary cells alternate; regular saves cannot reclaim them. On a completely populated current catalog, 33 regular current sectors plus two auxiliary cells leave38 other cells before any existing quarantine. A malformed or partially programmed/erased auxiliary owner remains quarantined and counts conservatively against the two-cell ceiling; recovery never erases an unknown sector to obtain capacity.

The first valid new checkpoint does not replace the old current checkpoint until owner, payload and commit have all been written and verified. The normal journal commit is last. Lost write acknowledgements force a remount before another mutation. Payload CRC, native validation, metadata epochs/defaults and the normal-directory fingerprint must all match before recall.

The directory fingerprint matters after downgrade: older firmware ignores auxiliary generations, so its next regular save may have a numerically lower generation than the startup record. The fingerprint detects that save without relying on a greater-than comparison. Any bank/project/MIDI/default change that invalidates the checkpoint restores the historical boot fallback: newest named project, otherwise newest named sound/defaults. Unrelated named data remains readable even when startup recall is unavailable.

### Auxiliary payload, 3504 bytes

| Offset | Bytes | Meaning |
| --- | ---: | --- |
| 0 | 8 | `FMERBST1` |
| 8 | 4 | schema1 |
| 12 | 4 | complete payload length3504 |
| 16 | 8 | both instrument-bank epochs |
| 24 | 4 | project epoch |
| 28 | 8 | layout generation |
| 36 | 8 | MIDI settings |
| 44 | 2 | personal FX-default rank |
| 46 | 2 | zero reserved |
| 48 | 8 | normal metadata generation |
| 56 | 4 | CRC of normal slots0..31 directory (IDs, generations, CRCs, lengths) |
| 60 | 4 | zero reserved |
| 64 | 3440 | existing lossless compact full native-v12 snapshot |

The deduplication fingerprint excludes native source-generation bytes16..19 and the derived outer CRC28..31. Actual musical state and MIDI values remain included. This avoids flash writes caused only by a transfer/revision number. The checkpoint reuses existing capture/wire buffers; no second native snapshot or audio allocation is added. Encoding, CRC, erase/program and logging run in main context. The ISR only admits/rejects the already requested quiet boundary and rechecks current keys, playback, queues and output silence.

## Diagnostics and automated inspection

New read-only private opcode40: request `F0 7D 46 4D 45 52 28 F7`. Reply uses the existing FMER decimal telemetry framing, opcode40 and exactly thirteen unsigned32 decimal fields:

`schema loaded load_result dirty last_result saved_count wait_mask generation_low generation_high seen_generation seen_midi stable_ms last_attempt_ms`

Schema is1. `loaded`/`dirty` are booleans. `load_result` uses store results0..9; `last_result` additionally accepts busy/stale/format10..12. Counts/times are per boot and wrap as unsigned32. The auxiliary generation is a64-bit value assembled from low/high. Wait bits: bit0 unavailable store/DSP; bit1 playback or held controls; bit2 pending events/import/save; bit3 USB audio/host; bit4 Bluetooth active/closing; bit5 recent host inspection; bit6 non-silent output or less than1s quiet.

`tools/fm1_session.py --firmware 736 --startup-telemetry ...` opts into this read-only evidence. Older736 builds may not answer; the optional query probes once per connection and records unsupported rather than fabricating status. A previously supported query timing out remains an error. Every private command postpones **automatic** checkpointing for10s, so an active diagnostic capture intentionally holds the store stable. To test autonomous recall, stop all queries for at least11s (and allow the remaining60s write cooldown), then read status. Explicit Save remains usable during inspection.

Storage status opcode21 and trace storage action13 now identify `startup_checkpoint`. Readers accept this completed/busy readback; user-facing write opcode22 still permits only existing actions1..12. No remote autosave-write command is added. Native backups can preserve the current working musical state and existing saved MIDI/bank/project data; they do not promise byte-for-byte auxiliary-journal history or transient autosave counters. A full ROM backup includes the physical auxiliary cells. A later normal catalog restore invalidates stale recall through the directory fingerprint.

## Verification

- New `target.startup_store_host`: full128-instrument/16-project catalog,220 alternating checkpoints, old-reader mounts and intervening old-firmware saves, exact recall and MIDI, every byte interruption on initial/current/reclaimed writes, repeated partial-bit creation/erase capacity limits, protected boundaries, reset invalidation and debounce/rate-limit/wrap policy.
- Existing journal/bank regression suites continue to pass, including their historical format/migration and interruption matrices.
- Actual production storage/capture/pause/import statements execute against the real DSP and synthetic NOR:690 checks, including all three modes, exact full working-state recall, stopped boot, unchanged named projects, USB stream/tail blocking and final-boundary key-race refusal.
- Same-page Bluetooth model/render tests pass. K3 Clock and K4 Send change only their respective MIDI value/revision, reverse correctly and leave link state/menu location unchanged.
- Session parser tests validate opcode40 framing, schema, unsigned32/ranges, unsupported optional-query behavior and action13 trace capability without widening legacy readers or write admission.

Host results do not establish physical flash timing, hardware wear/endurance, Bluetooth power behavior, cold boot or audio CPU qualification. The release report records those target gates separately.
