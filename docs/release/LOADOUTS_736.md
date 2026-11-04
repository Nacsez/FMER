# Expressions 3 and complementary instrument banks

30 October 2026. Local development736; published735 artifacts are unchanged.

## Catalog and profiles

Expressions3 contains224 original instruments:160FM and64VA. All192 previously
auditioned Expressions2 sound records are byte-for-byte unchanged. Balanced also
retains the approved Spectrum64 slot order and all62 owner favorites. The change
does not silently replace the sounds used by existing projects.

| Profile | Instruments | Role |
|---|---:|---|
| Balanced | 64 | Approved mixed selection, including bass, leads, pads, percussion and textures |
| Leads and Bass | 64 | Bass and lead focus, with expressive winds |
| Pads and Ambient | 64 | Sustained pads, evolving textures and breathy colors |
| Drums and Percussion | 64 | Entire percussion pool; no bass slots used as padding |
| Arps and Textures | 64 | Short keys, mallets, plucks, animated leads and unusual textures |

Classic remains a separate legacy collection. Each profile groups related musical
categories. The five current profiles collectively expose every authored sound.
Standalone profiles overlap deliberately: a mixed bank must contain examples from
the specialist banks. Companion resolves unwanted overlap when choosing a pair.

The32 new FM designs add16 percussion voices,8 arpeggio/key colors and8 pads or
textures. They use different routing, operator envelopes, fixed-frequency elements,
inharmonic ratios and modulation; they are not renamed copies. Examples include
Gravity Kick, Coil Snare, Velcro Rip, Glass Hat, Gamelan, Frog Beep, Water Clock,
Wax Choir, Jelly Tide and Orbit Moss. Recipes remain original GPL-3.0-only work;
neither private unit dumps nor V15/V16 voices enter this catalog.

## Choosing both banks

1. In Instrument loadouts or Firmware, choose a64-instrument profile for each bank.
2. **Avoid shared instruments in included profiles** is initially enabled.
3. Review the exact Bank/Slot/Original/Paired instrument table before confirmation.
4. Export exact bank choices if you want an independent copy of the proposal.
5. Confirm the ordinary backed-up, readback-verified deployment.

Balanced yields to the specialist regardless of which bank holds it. Balanced plus
Drums replaces14 Balanced slots and leaves Drums exactly intact; no shared sound
parameters remain. Replacement prefers the same category. If that family is
exhausted, Balanced fills underrepresented categories to retain variety. Engine
and stable catalog order break ties. All other Balanced/specialist pairs have enough
eligible sounds to eliminate overlap. This is a deterministic proposal, not random
generation or a modification of the supplied profiles.

For two different specialist profiles, BankB adapts within its musical families.
If that pool is exhausted, the preview reports the remaining shared sounds rather
than inserting an unrelated instrument. Selecting the same profile twice preserves
both copies. Custom snapshots and Classic are always exact, even when a custom
profile retains an included ID. Turning the checkbox off preserves both originals.
An unchanged device bank is not read or compared by this offline preview.

Adjusted snapshots receive their own `paired-...` identity and a `- paired` title.
The exported bank-pair document contains both nominal source profiles and actual
deployment profiles. The latest reviewed pair is saved locally; installation
records retain actual profiles. A durable deployment manifest records all exact
native bytes, destinations and digest before the first write. Disk failure at this
stage stops the operation. Partial transfer reporting and per-slot verification
remain unchanged. There is no automatic retry or source-profile mutation.

Projects keep their slot references. Choosing a new loadout can therefore change
how saved music sounds; preserving a project is not the same as preserving its
referenced instruments. The full pre-transfer backup remains the recovery source.

## Validation and audition

The new32 instruments were measured with an isolated existing735-r9 host renderer,
SHA256 `2035c335795f3bb908b76f4d02c673de56c3b6d4ad158bc854fa3fa4ca0acfc5`.
Each had14 renders: wet phrase, dry, soft velocity, three registers at three
velocities, long release and four-note headroom. Across448 renders there were no
clipped, sanitized or rejected samples/events, no near-silent failures, and no level
or tail warnings under these defined fixtures. This is bounded numerical evidence,
not a claim of subjective excellence or target CPU qualification.

The local review at `artifacts/development-736/sound-review/index.html` puts new
instruments first and offers96 audition WAVs (performance, soft and dry). The other
192 entries preserve their prior sound data; their audio is not rerendered in that
partial review. A complete distributable review ZIP requires all224 instruments
and672 clips and deliberately rejects this partial analysis.

Host tests cover every native sound roundtrip, catalog uniqueness without names,
category grouping, favorites, all five profiles, symmetric pairing, exhausted-pool
reporting, custom preservation and exact deployment journals. The actual browser
workflow covers copying, reordering/Undo, replacing, auditioning, pair previews,
opt-out, exact exports and canceling before hardware access. A second full browser
run uses the staged736 package and fresh736 host, then checks the mocked install
submission and persistence after reload:9 checks, no script errors, all hardware
access blocked. Profile changes also
test that stale asynchronous previews cannot attach controls to a replaced page.
No device writes or hardware audio conclusions are part of this library evidence.

See `evidence/loadouts-736-20261030.json` for sanitized hashes and result paths.

## Companion and format compatibility

Companion736 uses a dedicated exact-identity bridge; native format12 and the
eight-byte MIDI settings layout stay unchanged. Clock source3 is validated only
for known736 data. Older recipients reject it before any restore writes, and735's
bridge keeps its original0..2 bounds. This prepares persistence; it does not imply
Bluetooth radio or group-sync qualification.

Portable736 includes all224 original sounds as a Library catalog and exports of
the five profiles plus Classic. The source archive includes original recipes and
the reviewed experimental BLE source and notices; experimental bench binaries are
excluded. The builder can take `--host` to include an explicitly chosen candidate
renderer without replacing the workspace's baseline build. Final package staging,
clean-machine acceptance and device verification are separate gates.

## Portable rehearsal

The local Windows736r1 ZIP was extracted to a path containing spaces and started
with a minimal PATH and isolated user data. All14 checks passed: bundled Python
imports, one-click launch, actual browser controls, OEM and original catalogs,
profiles/pairing, per-unit setups, Help/source notices, audible host audition,
library persistence, idle-version replacement and shutdown after the last tab.
The included host was rebuilt from the final local736 core. The package contains
442 files and1000 corresponding-source entries, including61 BLE source/notice
files; no experimental binaries or private artifacts are in that source archive.
This is an extracted-package rehearsal on the development PC, not a clean virtual
machine or physical firmware install. Final package hashes and exact result paths
are in the evidence report; documentation may be repacked after final bench results.
