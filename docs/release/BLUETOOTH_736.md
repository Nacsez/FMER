# Bluetooth 736: source-only radio integration

30 October 2026. **Source-only RF startup now passes on Malachite with the
isolated stock-derived DC-DC setup. Malachite and Citrine now pass MIDI notes,
clock, transport and reconnect tests in both central/peripheral roles, with
short six-voice/all-FX reserve checks passing. Eight peer-based PCM windows
have no new gated audio/USB faults, but mixed four-track playback exceeds the
unchanged CPU reserve gate with radio both off and on. PC interoperability,
long soak and musical jitter remain unqualified. This is not yet a release GO.** This supersedes the earlier claim
that the only available path requires the vendor task runtime. It does not
retroactively qualify Bluetooth on released 734/735 builds.

### First physical boot, 30 October

The experimental image did **not** pass bring-up on Malachite. Its radio
initialization reached RF group10 and then rebooted into the working-app rescue
path. The retained breadcrumb is `0xB103050A` (RF_INIT, group10), with previous
operation address `0x11920`; the CPU exception counter is1. The rescue boot
skips DSP/radio initialization, explaining heap0, cutoff0 and radio flags0.
Those values do not establish an exhausted heap. The exact exception requires
the retained PC/guard flags; do not infer an RF register or XIP root cause from
the breadcrumb alone. Subsequent read-only diagnostic36 retrieved a CPU
exception at `0x0210A824`, debug flags `0x1000` (PC-limit violation), EMU0 and
uptime2079ms. In the failed ELF, `fm1_rf_field` returns to `0x0200A822`; the
saved return register has that correct address. ETM records its epilogue at
`0x0200A538`, followed by `0x0210A822`, exactly1MiB beyond the intended return.
The guard correctly stopped execution outside the application. This establishes
an invalid control transfer, not its underlying cause. Neither loosening the PC
limit nor disabling fault checks is an acceptable workaround.

Decoding the RF program shows group8 already invoked calibration before its
last writes to `0x1191C` and `0x11920`; the group10 breadcrumb therefore does not
mean calibration itself stalled. Candidate explanations include return-address
corruption and a shared RF/flash-clock or XIP interaction. No cause-specific fix
is proven. The failing package SHA256 is
`a2f017e8d82b965926f1c06e7100e76c73b9054ffce9e5c2f64536a6ce4c0437`.
Its ELF SHA256 is
`b8ce98f66c64d05630667fffb42932cb438fdb365f621313e367a89f2e9e12ce`.
Raw evidence: `artifacts/development-736/radio-health/read/events.jsonl`.
Retained exception: `artifacts/development-736/retained-crash-read/report.json`.

The owner-facing736 remains radio-disabled. Root restored Malachite's normal
candidate; Citrine was not flashed with this experimental image. A new
read-only diagnostic36 exposes retained exception/reset evidence even from a
normal build, without clearing it or rerunning radio initialization. Review
that record and the exact failed-image disassembly before another RF attempt.
An independent integration defect was also corrected: attaching radio IRQs now
restores the previous vector-write protection state, leaving the boot setup
window available for USB/UART/timer/audio attachment. Final protection remains
enabled. This correction is not yet claimed as the cause of the group10 fault.

**Radio remains a release NO-GO for this736 pass.** A future bounded experiment
can place the entire RF interpreter, its helpers and constant tables in RAM,
checking the complete call closure and adding stack/return canaries and finer
stage records. A RAM-only crystal-ramp helper alone is already present and was
insufficient here. First establish a repeatable clean startup, then advertising,
GATT and audio reserve; the prepared peer scripts cannot qualify those stages
before startup works. Keep the wired736 improvements independent of this work.

### Isolated RAM closure follow-up

The follow-up now builds offline without changing production sources. Its
RF initialization interpreter, calibration helpers, jump tables and constants
fit in the existing startup-copied RAM-text region:23,396/24,576 bytes. Data is
2,084 and BSS87,760 bytes, leaving8,448 bytes before the unchanged startup arena.
The exact ELF is `65c8bcdebd2f9ce845a1eddae57c6063e2fc1f82453f69babf415afc6c0a1cf2`.
This includes the normal736r1 synth/effects objects and preserves the linker,
stack sizes, hardware PC/write guards, boot/crash addresses and audio workspace.

All83 object relocations from the RF RAM section target RAM or retained state;
there are no direct calls to XIP. Four indirect call instructions resolve only
to the RAM TX-LO setters and burst helper. The wrapper holds interrupts around
pre-audio initialization, checks eight local stack canaries and hashes the
entire RAM code/table region before and after. Isolated read-only opcode37
exposes retained stage/hash/canary evidence. It does not change RF register
values, calibration algorithms or the radio clock setup.

The source snapshot, nine explicit copied-source adaptations, original/modified
hashes,194-input manifest, exact-ELF rebuild recipe and parser live under ignored
`artifacts/development-736-radio/rf-ram-probe/`. Rebuilding reproduced the exact
ELF; nine parser checks pass. Public RF tables match the pinned original after
removing only placement attributes. Evidence is summarized in
`evidence/bluetooth-736-ram-probe-20261030.json`.

The subsequent bounded Malachite attempt used package SHA256
`7c7243f57209a811a8eb51a285137d1115db09ba0c359d5b54f00e87077c43d6`
and also failed before advertising. Its
retained trace stopped at stage2 (entered RF initialization); after-call hash
and canary fields were never finalized and must not be interpreted as a
successful or failed integrity comparison. The new crash has PC`0x01C02012`,
return`0x01C01F12`, EMU0, debug`0x10` (invalid bus access), uptime2079ms and
crash count2. Its breadcrumb again identifies RF group10, this time with last
register address`0x11908`. The exact instruction reads `b[r7+396]`, intended to
read `fm1_rf_cal_on` at BSS`0x01C162EC` using base`0x01C16160`. The minimal
exception record does not preserve r7 or the effective failing bus address.
Thus a bad register value and a radio/memory-access interaction cannot yet be
distinguished. No known constant can be safely corrected from this evidence.

The rollback target is normal radio-disabled736r1, package SHA256
`5ce5ffd26c7e84033dc6ea13b994f0519d1a917dfbad672d9a775a1a96f88a0c`.
That normal image has been restored and its736 identity/native state is healthy.
The final readback confirms all128 instruments, all16 project slots (five
occupied projects), MIDI settings and default FX routing match the backup.
`artifacts/development-736/malachite-radio-final/preservation.json` records all
four comparisons as passed. Its runtime smoke advances audio with no new fault
counters; the retained count2 belongs to the two failed radio attempts. The
final wired-clock regression also passes in
`artifacts/development-736/clock-20261030T153311.960057Z/report.json`. These are
normal-firmware recovery checks, not successful Bluetooth tests.
There were no advertising/link tests, no Citrine radio write and no Amethyst
write. The simple hypothesis that moving the RF interpreter away from XIP is
sufficient has failed its physical test. Preserve guards and stop repeated
full-instrument experiments here. The next investigation should capture the
full exception register frame and effective bus-fault address, then reproduce
RF initialization on a minimal source-only board with the same clock/memory
layout. Only after that startup is reliable should the prepared GATT/peer/audio
tests run. No release radio capability is claimed. The owner subsequently
requested continued investigation and authorized measured power-setting tests
on Malachite; the bounded follow-ups below supersede that investigation pause.

### Full-frame and stock-supply follow-ups

The third physical attempt added a bounded, read-only full exception-frame
capture, interpreter bounds/cursor diagnostics and P33 supply-field reads.
The exact ELF is
`74463b8da1994f75e92813d2212a8695ccd96acc1a2c033fde821f17772aff99`.
Before RF initialization, P33 offset06 was11 (VDC14 field3) and offset09 was27
(SYSVDD field11), with zero P33 timeouts. Startup again stopped at group10.
Neither the full-frame validity marker nor the existing crash-record magic was
valid. The raw words resemble an exception-stack overwrite, but are **not a
valid captured register frame** and cannot establish the failing instruction.
The added group10 RAM hash did not finish. The before-RF hash did finish;
there is no completed after-RF hash comparison. Evidence is
`artifacts/development-736/radio-frame-health/report.json`.

Upstream reports prompted a separately reviewed supply experiment. Direct
analysis of the licensed V15 image confirms final VDC14/SYSVDD fields7/15;
the receipt is
`artifacts/development-736-radio/research/power-v15/power-verification.json`.
Actual V15 enables DC-DC before its final rail writes; newer upstream code
raises rails before DC-DC setup. These are not identical startup sequences.
Generic PMU documentation describes lower ranges, so the stock values are
device-specific evidence, not a general electrical guarantee. The owner
explicitly authorized testing these tradeoffs on Malachite.

The fourth attempt changed only those two supply fields, one step at a time,
VDC14 before SYSVDD, with100us waits and exact full-byte readback. Any unexpected
readback or bounded-transaction timeout prevents RF initialization. Ten tests
exercise the actual C helper, including unexpected jumps directly to the final
value. The tested ELF is
`bf7ee64352992ab1c7eba2ed363ca99daf9f42b7b18d72fba9a0e783cdbca10e`;
package SHA256 is
`ef1f1a16e98f8713ee1b0c92997698d2dbb3c88b57141e777b1dafb2184f1c20`.
No PLL, DC-DC or second-core setting was changed.

The ramp passed on hardware: raw06/09 changed11/27 to15/31, meaning fields3/11
to7/15; timeout and sticky-failure counters remained zero. RF startup still
failed at group10 with no valid full frame, and the added group10 hash again
did not complete. Thus supply-field changes alone are **not a demonstrated
fix**. They do not prove the actual delivered voltage or DC-DC state. No
temperature, battery-life or radio-performance claim follows from this test.
See `artifacts/development-736/radio-power-health/report.json`. Malachite was
restored to normal736r1 and all instruments/projects, MIDI and FX settings were
verified unchanged in `artifacts/development-736/malachite-power-recovery/`.
Warm reset may retain PMU state; software rollback alone is not proof that a
cold3/11 baseline has been restored.

The next prepared isolation removes two diagnostic hash calls (at group10 and
inside the optional fatal handler), retaining the complete pre/post RF hash
and the full-frame validity commit. It adds direct CNUM/SP/SSP/USP/ICFG and
documented C1_CON reads at group10, plus a pre-RF P33 offset00/DC-DC read.
There are no helper calls at the group10 snapshot. The source and exact-build manifest are under ignored
`artifacts/development-736-radio/rf-stack-probe/`; this is an experimental
candidate, not release firmware or a qualified radio link.

The fifth bounded attempt used ELF
`93e92eb31ff2b22a3ac4385bb7c968d69ea0c4d6efd3efd18a37900ff26b8800`
and package
`930584905b53ec9b861f45e7cb0e27ab6d4aa3b6f77f839ca2ed74b8451d20be`.
It still failed startup, but both new snapshots are valid. CNUM0 and
C1_CON`0x01000002` show that the active core is CPU0 and CPU1 is held, with its
run bit clear. Active SP stayed within the reviewed user-stack interval;
SSP remained`0x01C7C000`. The saved USP register contained`0x01C01114` before
RF as well as at group10; USP is not a continuous mirror of active SP, so this
is not evidence of corruption caused by RF initialization. The interpreter
advanced from the earlier group10 marker at3777 to operation4006/opcode1 after
removing the hash observer. The full exception record remains invalid and
cannot identify the fault instruction.

Pre-RF P33 offset00 read`0x77`: the documented LDO13 enable bit2 is set and
DC-DC13 enable bit3 is clear. This is a concrete difference from stockV15's
power setup, despite the successful7/15 rail-field ramp. A bounded stock-derived
DC-DC transition/tuning experiment is a remaining hypothesis; it is not yet a
proven fix. No CPU1 hold change is supported by this measurement. Evidence:
`artifacts/development-736/radio-stack-health/report.json`. Those first five attempts
stopped before advertising or a BLE MIDI connection; wired736 recovery remains
separate from radio qualification.

### Sixth attempt: RF initialization completes

The bounded DC-DC experiment passes RF initialization on Malachite. Its ELF is
`8051be12494914ba4d70c04cb47ed95f0a28ddbe6cc7681dc83027881ebfc276`;
package SHA256 is
`c400a7c5acb274a4cdd22ca277d5ac291139bf0b0f015940cc7b9262be21a6c9`.
The source, manifest, source delta and exact-build recipe are under ignored
`artifacts/development-736-radio/rf-dcdc-probe/`; package inputs retain the same
GPL/Apache notices and normal736r1 DSP objects. No production image changed.

This experiment adds only P33 offset00bits2/3 and tuning bytes07/08, retaining
the already reviewed7/15 rail ramp. It verifies LDO enable, waits1ms, verifies
DC-DC enable, waits1ms, writes/readbacks07=A5 and08=96, then clears LDO and
waits1ms. Stock clears LDO before tuning; our deliberate ordering variation
prevents an intentional LDO-off write after an earlier tuning mismatch. This
is not an electrical guarantee if hardware fails to follow a write. Any
mismatch or timeout refuses RF startup, with no automatic retries. Twelve
actual-C tests,39 parser checks and42 loader-preservation cases pass.

Hardware readback changed00/07/08 from`77/00/00` to`7B/A5/96`, with ready set,
no failed stage and no timeout. RF initialization completed in163,927us:
stage4,3,454 interpreter operations, sections including15/done, matching
before/after RAM hashes2169148080 and zero stack-canary failures. Calibration,
BBP and SPI error counters are zero. The checked random address is valid;
CPU1 remains held and measured clock registers are unchanged. Evidence is
`artifacts/development-736/radio-dcdc-health/report.json`.

This establishes a successful startup with the combined supply/DC-DC profile,
not which individual DC-DC write was necessary, delivered voltage, battery
cost, cold-boot repeatability or cross-unit margins. The previous invalid crash
record is still retained; it does not indicate a new fault in this successful
boot. Radio remains disabled until the explicit bench enables it. Next is the
prepared PC-central BLE-MIDI test on Malachite, followed by audio/CPU reserve,
long-run and repeat-start checks. No advertising, link, musical jitter or audio
transport claim is implied by this initialization result.

Current upstream audit also identified later link-quality work to test after
startup succeeds: Optimist issue17 proposes minimum receive-window widening,
CRC-valid receive accounting and supervision-timeout corrections. These fixes
are not present in our pinned driver or Optimist main
`fcdc4881e8788365c62ea8be7fa11b4d82966bac` as inspected today. They are not a
startup fix and have not been applied silently. Primary references:
[receive/CRC report](https://github.com/w0ts/optimist/issues/17),
[documented CPU1 hold register](https://github.com/hugelton/felucca-bsp/blob/305c372c3ec18f3917744e608998a0d7fd700135/chip/fm1_cpu1_stop.h),
[upstream power investigation](https://github.com/charlesvestal/fm1-x0x/issues/21).

### First PC connection and remaining transport failure

The same c400a7 image subsequently advertised a connectable, random-address
BLE endpoint. The PC's RZ608 adapter was enabled only for the test and restored
to its prior OFF state afterward. A restricted process could discover the
address but WinRT returned no device requester; a full-access process reached
GATT. Keep that host access difference separate from radio packet failures.

The first full-access discovery attempt timed out after one link-layer
connection,21 received packets,10 transmitted/acknowledged packets and26
receive errors. A later attempt reached the MIDI service, subscribed and
passed incoming note-on/off with independent USB-note ownership. A generated
sequence delivered25 note-ons,25 note-offs,149 clocks and Start to the PC.
No Stop arrived within the test's250ms window; that test failed. This is
limited proof of bidirectional MIDI data, not transport-complete qualification.
An independent host reproduction using the exact c400 DSP adapter and same RAM
scene produced the same149 clocks/25 note pairs plus one Stop, then stopped
clock generation. This rules against that specific core fixture omitting Stop;
it does not prove wireless delivery. Live USB/BLE count comparison and bounded
post-Stop latency capture are the next discriminators.
The target advertisement reported RSSI−98dBm, a weak received signal that
requires follow-up; it is not a calibrated range measurement.

Evidence is under `artifacts/development-736-radio/pc-ble-dcdc-r4-detailed/`.
The harness records expected-peer advertisement metadata and serialized radio
status samples during discovery. Later revisions also snapshot failures before
cleanup and compare USB/BLE generated status counts around Stop. No unrelated
peer identities are retained and no persistent instrument data is written.

A separate `rf-rx-probe` implements a conservative16µs receive margin,500ppm
local allowance with upward rounding, CRC-valid-only supervision and removal
of the false EVTCOUNT liveness shortcut. Existing source notices are preserved;
the changes are original FMER edits motivated by the primary issue17 report.
Fourteen simulated suites pass, including every legal interval/SCA combination,
CRC noise, absent-peer counters and CRC-valid duplicates. Hardware-swallowed
duplicates without RX interrupts remain a documented caveat. Its ELF is
`5a3d4587085e0d3d4986de3ce2c943a0f9242904ca1ac2d8e1d428aef6631d8a`;
the package is `e50dbccb1550357533e2ed6f8057333ca6cb29d0eac006023c025fcddb7d4c6d`.
It retains the successful power setup and unchanged audio/IRQ/guard behavior.
The same new regressions fail against the old c400 driver in exactly the margin,
CRC-noise and stale-event-counter cases; valid observed duplicates still pass.
The metadata-corrected package receipt is `staged-rx-probe3`, with unchanged
firmware bytes and42 loader-preservation cases passing.
Physical results must be recorded separately; host tests do not establish
that this is the cause of the PC's discovery or Stop failures.

### Direct FMER pair: functional qualification passes

After the owner's explicit authorization to test Citrine, both units received
the exact e50dbccb receive-margin experiment. Citrine completed RF startup in
147,617µs with matching pre/post hashes, no canary failure, and DC readback
changing from77/00/00 to7B/A5/96. Malachite's corresponding startup was165,541µs.
This establishes the tested profile on these two units, not all FM-1 revisions.

`artifacts/development-736-radio/pair-ble-rx-r1/report.json` passes18 cases:
the units exchange central/peripheral roles; generated notes travel in both
directions without automatic echo; clock/Start/Stop drive the receiver's
sequencer and arp; disconnect releases BLE notes while preserving independent
USB notes at the same pitch; reconnect succeeds. Four clock trials count
157/157,156/156,156/156 and157/157 sent/received ticks with no reported active
clock timeout. Both units establish four connections during the complete run.
Report SHA256:
`439cf075521efc2b96380db884f5fec7c765f5ffbfaeadb1aeb815541cad2276`.

The short linked six-VA/all-FX attack trials peak at2025/2022µs on Malachite
and2034/2020µs on Citrine, below the unchanged2177µs reserve gate. No new audio
overrun, MIDI overflow, retained fault, load-shed or LCD timeout is observed in
those windows. Radio queues do not drop events; every transmitted data packet
is acknowledged. There are27 and12 raw receive errors across the full run,
respectively, with recovery; that is not equivalent to lost musical events.
Both working RAM/MIDI states and persistent instrument/project catalogs are
restored and verified, with no cleanup errors. The PC Bluetooth adapter is not
used by this pair test. Amethyst remains stockV16 and is not opened.

These passes do not establish optical/audio quality under sustained combined
load, battery/thermal cost, cold-boot repeatability or precise musical timing.
Instantaneous receiver tempo estimates ranged110.7–122.8BPM during the120BPM
fixture despite exact final clock counts. BLE wire timestamps are retained
for diagnostics but currently do not schedule audio against a synchronized
peer clock. Measure phase/jitter before claiming tight ensemble timing.
The latest PC trial still timed out at GATT with approximately−100dBm reported
signal; the owner also reports that the PC's Bluetooth is generally unreliable.
This does not erase the reproducible direct-unit passes or qualify broad PC
compatibility. The controlled peer-based PCM/CPU comparison follows below.

### Peer PCM comparison and remaining reserve gate

The same e50 image ran eight30-second captures: radio off, advertising,
connected traffic, then off again; each arm used identical six-VA/all-FX and
mixed-FM/VA four-track fixtures. Citrine generated the incoming BLE clock from
its own120BPM rests-only sequence. Malachite retained Internal clock authority;
its generated four-track notes returned to Citrine. No PC Bluetooth radio or
host-generated BLE timing was involved.

| Arm | Six-VA peak | Mixed four-track peak |
|---|---:|---:|
| Off before | 2129us | 2274us |
| Advertising | 2120us | 2255us |
| Connected traffic | 2157us | 2268us |
| Off after | 2125us | 2257us |

Functional/PCM checks pass in all eight windows; the2177us CPU reserve gate
passes for six-VA and fails for mixed four-track in every arm. This does not
support attributing that reserve deficit to Bluetooth. There are no new gated
audio-overrun, USB-underrun/drop/stall/reset, nonfinite-output or radio-queue-drop
counters. Raw RF receive-error activity is reported separately and is not zero.
All recordings are audible with no saturated samples; independent WAV starts
are not phase-aligned and adjacent-sample statistics are not a click detector.
USB captures the duplicated final mono mix, not four stems. Both units' working
state and saved catalogs match their backups after cleanup.

Raw report: `artifacts/development-736-radio/peer-audio-rx-r1/report.json`.
This remains a short functional comparison, not a600-second mixed soak,
precision clock-jitter, low-battery, cold-boot, thermal or power-efficiency test.
All arms use the same supply profile, so they do not measure its battery cost.

### Reproducible tracked experimental build

The reviewed runtime is now reproduced by tracked source under the existing
`--experimental-ble` flag. Ordinary builds still exclude every new supply,
RF startup and expanded fault-diagnostic path. The experimental builder selects
the reviewed IRQ hook and forces tiny timer primitives inline; all RF startup
code and tables remain in the existing startup-copied RAM region. Per-file
original/local hashes and license notices identify the adaptations.

Rebuilding and packaging from tracked source reproduces **exactly** both
previous packages:

- Experimental: `e50dbccb1550357533e2ed6f8057333ca6cb29d0eac006023c025fcddb7d4c6d`.
- Normal, radio disabled: `5ce5ffd26c7e84033dc6ea13b994f0519d1a917dfbad672d9a775a1a96f88a0c`.

The normal ELF is also byte-identical. The tracked experimental ELF differs in
nonloaded object metadata only: all loadable bytes and all seven section layouts
match the tested image. RAM code is24044/24576 bytes, data2084 bytes, BSS87776
bytes, fixed workspace44272 bytes and retained diagnostics508 bytes. Existing
arena/stack/boot/protection boundaries remain unchanged. Diagnostic37/38/39
parsers are `tools/fm1_ble_rf_startup.py`, `fm1_ble_rf_frame.py` and
`fm1_ble_rf_power.py`; they never open hardware on import or self-test.

`tools/test_ble_own.py` now runs16 host suites, including22 simulated power/DC
failure scenarios extracted from the actual board functions. They check stalled
and unexpected readbacks, jumps to target, unrelated-bit changes, transaction
timeouts and no intentional LDO-off after earlier failure. All16 suites and39
parser checks pass; both packages pass42 loader-preservation cases. Receipts:
`artifacts/development-736-radio/tracked-promotion-review.json` and
`evidence/bluetooth-736-promotion-20261030.json`.

The image still exposes connection actions through bench commands only. A
user-facing discovery/connection workflow, stable identity strategy, calibrated
clock scheduling and remaining release gates are separate work; storing a
per-boot temporary MAC is not persistent pairing.

A later controlled experiment may reclaim roughly14KiB of RAM code by returning
some RF startup code/tables to XIP. Earlier XIP failures happened before the
DC-DC correction and therefore do not prove that full RAM placement is always
necessary. Keep the working layout now; compare a bounded XIP candidate only
after the current runtime is stable, preserving PC guards and the known rollback.

## What changed

Current [fm1-base](https://github.com/charlesvestal/fm1-base) includes an original
source BLE stack from [Optimist](https://github.com/w0ts/optimist), with a WL82
radio driver from [felucca-bsp](https://github.com/hugelton/felucca-bsp). The
stack is event driven: radio receive/event interrupts, bounded rings and fixed
storage. It needs no vendor archive, RTOS, task queue, scheduler emulation or
reconnect allocation. The prior unresolved `os_taskq_post_type` blocker belongs
to a different implementation; supplying a no-op would still be wrong there.

The imported subset is pinned to fm1-base
`d8ff8f41aa511e03d70a7c565c9fa0f1dd18ae2f` and BSP
`305c372c3ec18f3917744e608998a0d7fd700135`.
[`third_party/ble_own/PROVENANCE.json`](../../third_party/ble_own/PROVENANCE.json)
records all 56 source/test/license hashes and original URLs. No upstream build
scripts are executed. The stack/driver offers GPL-3.0-only OR MPL-2.0; FMER uses
the GPL option. Public Apache-2.0 radio table/calibration source retains its
JieLi/M-VAVE notices. The MPL compiler helper retains its own license and source.
See [`NOTICE`](../../third_party/ble_own/NOTICE), the upstream licensing record
and [Mozilla's larger-work explanation](https://www.mozilla.org/en-US/MPL/2.0/FAQ/).
No private ROM or proprietary executable is an input to this build.

The fixed baseband DMA layout lives in aligned startup-arena storage. The
additional RAM-placement, bounded diagnostics and receive-margin/liveness
adaptations are recorded per file in PROVENANCE.json and NOTICE. The original
public radio tables remain available alongside their placement-only derivative.

## Supported scope of the experiment

| Capability | Present implementation / limit |
|---|---|
| BLE peripheral | Standard BLE-MIDI service, subscription, incoming/outgoing short messages |
| BLE central | Scan, select a BLE-MIDI device by address, connect and subscribe |
| Pair topology | **One physical radio link at a time**, in either role |
| Security | Initial `BLE_CENTRAL=3` profile has no pairing/encryption; a peer requiring security reports `NEED_PAIR`, not success |
| Clock | New musical Clock Source value3 maps to MIDI source6; radio central/peripheral and musical clock leader/follower are separate settings |
| Input ownership | Source6 has separate notes, sustain, controller/bank state and disconnect recovery; USB1/TRS2/keyboard3/sequence4/arp5 stay distinct |
| Output routing | Local/generated output may fan out deliberately; no automatic incoming-MIDI echo |
| Save/restore and firmware transfer | Wired only; not a Bluetooth promise |
| Three or more instruments | **Not implemented by this physical stack**; the older portable three-peer simulation does not create radio links |
| A2DP audio | Not imported or linked; separate follow-up described below |

Names are display labels. Scan selection snapshots the full address and address
type, so a list row aging out cannot silently select a different device.
The experimental board derives a fresh static-random address each boot from
the hardware RNG and rejects a stuck RNG. It does not claim persistent unit
identity or read guessed flash locations. The wrapper also rejects invalid
static-random/all-zero/all-one addresses. Persistent address/bond storage is
later product work; diagnostic34 reports the active address.

## Resource evidence

The retained isolated target probe uses the current board source plus the
previous qualified 735-r9 DSP objects. It is an ELF/link test, deliberately not
a flash package. Its numbers do not replace the final integrated 736 map.

| Region | 735-r9 comparison | Initial static radio probe | Radio with startup storage |
|---|---:|---:|---:|
| Application bytes | 232,456 | 267,004 | 268,188 |
| Static RAM span | 85,408 | 92,608 | 89,712 |
| Static free within 96 KiB | 12,896 | 5,696 | 8,592 |
| RAM-resident code | 9,200 | 9,236 | 9,236 |
| Fixed workspace | 44,272 | 44,272 | 44,272 |
| Extra startup-arena allocation | 0 | 0 | 3,408 |
| Extra retained reset breadcrumb | 0 | 48 | 48 |

The last map retains approximately 400 bytes above the provisional 8 KiB static
reserve. Other 736 additions can consume that margin: inspect the integrated
map before accepting the build. The existing 288 KiB startup arena had about
68 KiB unused at the last device snapshot; this allocation leaves substantial
arena room but is not a measured stack watermark or loaded-radio CPU result.

No voice count, sample rate, FX quality, buffers or stack guard is reduced.
The source-only radio uses IRQ29/45 at priority2, below audio3 and tick4. Its
maximum interrupt duration is measured separately; lower priority does not
prove that late radio events are harmless or that UI timing is unaffected.

The subsequently integrated736 build in
`artifacts/development-736-radio/integrated-r2/report.json` includes real board
ingress/output/diagnostic wiring and the current DSP source: **271,812 application
bytes,89,824 static bytes,8,480 static bytes free,9,388 RAM-code bytes**. Workspace
remains44,272 bytes and radio startup allocation remains3,408 bytes. It passes
compile/link/hash checks with identity`FM-1_736` and source-only runtime. This
candidate predates the separate USB audio buffer correction and is not the
final package. The remaining static reserve margin is288 bytes.

## Boot and memory contract

`firmware/fm1/ble_radio_board.h` is included once after the existing IRQ, time,
guard and flash HAL. `tools/build_fm1_candidate.py --experimental-ble` validates
the import hashes, adds the source include paths and defines
`FMER_EXPERIMENTAL_BLE=1`. Ordinary builds leave the feature off.

1. Board startup calls `fmer_ble_prepare(address, allocate)` before audio/USB
   starts. The existing startup allocator is supplied through a callback.
2. One aligned, zeroed 3,408-byte allocation contains both 64-event queues,
   eight-entry peer table and fixed radio DMA block. It is never resized,
   freed or allocated again on reconnect. Allocation failure disables BLE.
3. Radio calibration is source code, measured each boot; SDK board constants
  106/107/108 are used, not a copied unit's measured187 trim. It does not write
   SDK VM, identity, boot, patch or project flash.
4. RF startup skips the upstream global clock group1, preserving the UART and
   core clock configuration. BT power/reset bits14–15 at0x10010 are adjusted.
   The shared crystal trim ramp can transiently disturb XIP. Its 36-byte
   `fm1_rf_burst_run` is linked in `.ram_text`, has no calls or flash data access,
   and executes with interrupts masked. This is why calibration belongs before
   audio starts; enabling it from an audio callback is prohibited.
5. The linker retains `.noinit*`, including a48-byte watchdog breadcrumb.
6. Radio advertising is still off after preparation. Explicit enable starts it.
7. OTA, ROM entry and the existing quiet flash-save handoff disable the
   experimental radio before flash-busy time; reconnect is explicit afterward.

The baseband registers take a full SRAM base/end and relative16-bit offsets
within the1.5 KiB fixed block. Startup arena placement preserves the required
alignment and relative layout. A fake-driver regression covers that layout;
actual DMA and RF operation still require the physical bench.

## Board integration contract

| Call | Owner / purpose |
|---|---|
| `fmer_ble_prepare(address, allocate)` | Boot only, before audio; fixed allocation/calibration/IRQ attach |
| `fmer_ble_set_enabled(on)` | Main loop; enables/disables radio with radio IRQs held |
| `fmer_ble_set_scan(on)` | Main loop; refreshes bounded peer list |
| `fmer_ble_service(now_ms)` | Main loop; drains at most16 reports, ages list, handles pending TX-overflow disconnect |
| `fmer_ble_get_peer(row, address, random, name)` | Main loop; snapshots stable selection |
| `fmer_ble_connect_peer(address, random)` | Main loop; initiates explicit address connection |
| `fmer_ble_send(packet, time_ms)` | One audio-owner producer; never forwards incoming messages implicitly |
| `fmer_ble_poll_session(&known)` | Audio owner before receive; nonzero requires `fmer_dsp_input_disconnected(6)` |
| `fmer_ble_receive(&event)` | One audio-owner consumer; wire timestamps remain peer timestamps, not local uptime |
| `fmer_ble_status(words)` | Main loop;32 diagnostic words, no I/O inside interrupts |

Queue entries carry a session generation. An interrupted old producer cannot
publish an old note into a new link: the consumer discards that generation.
Only each queue's consumer changes its read index. RX overflow advances the
session so held BLE notes are released. TX overflow requests link shutdown in
the main loop because silently dropping a note-off can leave a remote note
stuck. Other MIDI sources continue. Reconnection requires an explicit action.

Board RX is drained directly by the audio owner, with at most eight packets per
half and the existing two-new-note limit shared with USB/TRS/keys. It is not
copied into a second queue that could outlive the session generation. Wireless
clock timestamps currently remain diagnostic only: batch/jitter behavior at
high tempos must pass physical tests before claiming a performance-ready clock.
Normal radio-disabled builds cap the selectable/accepted clock source at TRS2;
experimental builds permit BLE3. A failed radio boot cannot silently retain a
saved BLE clock profile; the board changes that boot's RAM setting to Internal.

Diagnostic schema1 fields:0 schema;1 flags (initialized1, failed2, enabled4,
linked8, MIDI-ready16, scanning32, overflow-abort64);2 generation;3 RX drops;
4 TX drops;5/6 RX/TX queued;7 visible peers;8 events;9 RX packets;10 TX packets;
11 ACKs;12 RX errors;13 maximum ISR ticks;14 connects;15 bad RF operation;
16 BBP timeouts;17 SPI timeouts;18/19 scan/trim calibration return codes;
20 allocated bytes;21 RF operations;22 central state;23 failure;24 failure code;
25 connection interval (1.25ms units);26 supervision timeout (10ms units);
27 repeated RX;28 late instants;29 current breadcrumb;30 previous breadcrumb;
31 previous fault-stage address. Counters are individual atomic snapshots, not
a simultaneous lock-held snapshot. Calibration failures remain visible.

Native diagnostic34 has42 decimal fields: the32 above, then six address bytes
(least significant first), RNG-valid, applied RX packet count, queued TX count
and last received13-bit wire timestamp. With an additional byte1–8 it returns
peer row0–7 instead: schema2,row,valid,random-address,six address bytes and17
Latin-1 name bytes (NUL-terminated).

Native action35 takes two7-bit bytes: action,value. Actions:0/0 disables;
1/0 enables advertising;2/1 starts scanning,2/0 stops it. Connect3/row additionally
requires the expected address kind (0 public,1 random) and the six expected
address bytes, least significant first and encoded as high/low nibbles. The
board compares these with its fresh row snapshot and rejects stale/reordered
rows before attempting RF connection. Unguarded connect is rejected. Reply35
contains action and native result code (0 means
accepted, not already MIDI-ready). Busy/failed/unavailable radio is explicit.
`tools/fm1_ble_diagnostic.py` constructs and strictly parses these packets;
imports perform no device I/O. Invoke through an exact identity-verified736
bridge. A nonexperimental build answers status with disabled fields and rejects
actions rather than claiming a working radio. No new artist-facing pairing
menu is exposed until this headless qualification works.

Read-only diagnostic36 returns24 decimal words: schema1, valid, the16 retained
crash words (magic,count,vector,PC,return address,EMU flags,debug flags,SP,PSR,
ICFG,uptime_ms,fourETM addresses,early count), then reset P33/source/watchdog
control and boot magic/pending/failure count. It is available with radio disabled
and does not clear evidence. `crash_request()`/`parse_crash()` validate its form.

## Tests and next gates

`python tools/test_ble_own.py --out <new-artifact-directory>` verifies hashes and
builds14 host cases: primitive/LL state, minimal/full central, BLE-MIDI parsing,
scan parsing, fake baseband driver, minimal driver, central/scan drivers,
full-stack pair handshake, the arena DMA adaptation and FMER queue publication.
The latter exercises overflow, old-session late publication and32-bit index wrap.
All14 pass in `artifacts/development-736-radio/host-r4/report.json`, including
the subsequent exact peer-address/kind guard cases.
MSVC adaptations affect only isolated fake-driver test copies/barriers, not
target code. Host simulation establishes neither over-the-air sound nor timing.

The exact board MIDI function extraction additionally passes167 checks,
including USB-disconnected BLE output, deliberate USB/BLE fanout, overflow
failure and updater silence. Strict diagnostic/build/protocol Python tests
pass24 checks after adding retained-crash coverage. The earlier offline snapshot
`evidence/bluetooth-736-20261030.json` records its dated artifact hashes.

Target compile/link and memory evidence:
`artifacts/development-736-radio/probe/{compile-arena-result,link-arena-result,elf-arena-report}.json`;
RAM-burst disassembly:`ram-text-assembly.txt`. The probe uses only the existing
source Newlib/LLVM runtime and imported source, no radio archive.

Current remaining gates, after the pair and PCM results above:

1. Close the mixed-four-track CPU reserve deficit without reducing quality or
   relaxing2177us. It occurs with radio disabled as well as connected.
2. Add an explicit on-device connection workflow and define durable identity;
   preserve clock-role/transport-role separation and disconnect ownership.
3. Measure clock phase/jitter and timestamp scheduling; exact counts alone do
   not establish tight synchronization.
4. Repeat long mixed-load/UI/USB audio soak, cold boot, interference/reconnect
   and low-battery/thermal/battery-cost testing on qualified units.
5. Qualify broader host/peer interoperability separately; current RZ608 PC
   failures do not erase the direct FMER pair result or establish PC support.

Amethyst currently has V16. Do not stage the old935 updater merely to diagnose
it: its0xE7F00 record overlaps V16's sequence region. V16 migration/readback and
preservation are a separate gate before treating it as the second FMER peer.

### Prepared PC-central bench

The ignored `artifacts/development-736-radio/pc_ble_bench.py` is ready for an
explicit operator run after installing the experimental candidate on Malachite.
Use the pinned local venv with Bleak3.0.2. `--self-test` exercises packet parsing,
timestamp rollover, running status, realtime interleaving, and a real native12
fixture without opening any device. It passed on30 October; that is not a radio
test result.

`--run` admits only identity736 at Malachite's verified USB location, captures
its working RAM and MIDI settings plus all instrument/project catalog records,
and makes no persistent writes. It reads the per-boot MAC from diagnostic34 and
scans/connects only that address. Nearby BLE identities are not retained.
The workloads cover incoming notes, generated sequence notes and clock to the
PC, incoming Start/Clock/Stop, and disconnect isolation while USB holds a note
at the same pitch. Cleanup independently disables the instrument radio,
releases test notes, restores RAM/MIDI and verifies both persistent catalogs.

The available PC RZ608 Bluetooth radio was powered off. The bench may temporarily
enable that adapter (or an unambiguous sole Bluetooth adapter), then restores its
original state in cleanup. A Windows access denial or disabled adapter is an
explicit failure; it does not install drivers or change other adapters. Each
scan, connection and GATT write has a timeout. This tests source ownership and
transport admission; separate audio capture and loaded timing qualification are
still required.

`pair_ble_bench.py` in that same ignored directory prepares an independent
Malachite/Citrine bench with both USB locations and interface hashes verified.
It swaps central/peripheral roles, checks generated notes in both directions,
uses BLE clock to advance the receiver's sequence and arp, verifies source
ownership across disconnect/reconnect, and measures repeated six-voice/all-FX
attacks against the unchanged2,177us reserve gate while linked. It does not
modify the PC radio. Raw scan-row replies are redacted; only the expected peer
MAC is eligible for a guarded connection. Both units' RAM/MIDI and persistent
catalog checks have independent cleanup. Its eighteen-case live pass is
recorded above; wider compatibility and timing remain separately qualified.

## Bluetooth audio and a three-unit cloud

The same upstream now contains a source BR/EDR/SBC A2DP path. It makes audio a
credible follow-up, not a checkbox on the MIDI implementation. Its documented
headphone/speaker latency is approximately150–300ms, unsuitable as a claim of
immediate keyboard monitoring. Its combined BLE/A2DP scheduling asks for
30–45ms BLE intervals, which must be evaluated against musical clock jitter.
Additional source/license closure, encoder CPU, packet buffering and long audio
soak are required. No A2DP source or binary is linked in this experiment.

For three or more units, either extend the controller/driver to schedule
multiple independent links (substantial new radio work), use a qualified
external central/bridge with one link to each FMER, or use existing wired USB
links with an external host/router. A single-link stack cannot be made a
three-peer cloud by enlarging the MIDI queues. A host-based star is the nearer
credible research path; direct multi-peer operation remains a separate goal.

Primary implementation references: pinned
[own-stack bridge](https://github.com/charlesvestal/fm1-base/blob/d8ff8f41aa511e03d70a7c565c9fa0f1dd18ae2f/device/bt_own.c),
[BLE design](https://github.com/charlesvestal/fm1-base/blob/d8ff8f41aa511e03d70a7c565c9fa0f1dd18ae2f/docs/bt/BLE-STACK.md),
[radio calibration](https://github.com/charlesvestal/fm1-base/blob/d8ff8f41aa511e03d70a7c565c9fa0f1dd18ae2f/docs/bt/RF-CALIBRATION.md),
[BR/EDR notes](https://github.com/charlesvestal/fm1-base/blob/d8ff8f41aa511e03d70a7c565c9fa0f1dd18ae2f/docs/bt/BT-CLASSIC.md).

## Proposed on-device Bluetooth workflow and remaining qualification

This section is a design proposal, not implemented controls or a release claim.
The current peer evidence uses bench commands. Keep the existing CADER palette,
large selected-row outline, musical labels and exact numeric musical values.
A radio connection must not silently change playing mode, patches, pattern
position, MIDI note routing or clock authority.

### Separate connecting from conducting the music

Use **Find unit** and **Make discoverable** for the two radio actions. In the
technical details these are central and peripheral respectively. Either connected
unit can send or receive MIDI; both directions and both role assignments have
scoped bench coverage. The radio central schedules the link, but it does not
have to provide the musical clock. Avoid using Master/Slave as connection labels.

Keep musical authority in the existing MIDI controls: **Clock source: Internal /
USB / TRS / Bluetooth**, **Send clock** and **Receive transport**. Selecting
Bluetooth clock means following received clock; it does not switch the unit's
radio role. A concise status line can show **Clock: Internal** or **Clock: Peer**,
with **Waiting for Start** when the current transport policy requires it. Opening
or leaving these pages must not interrupt a running sequence or change authority.

### Proposed GLO connection page

| Control or state | User action and feedback |
|---|---|
| Bluetooth mode | Off, Make discoverable, or Find unit; show a visible starting/scanning state |
| Nearby units | Bounded list of fresh scan results; full-width focus outline and explicit Connect action |
| Peer | Show the selected session peer and connection state; Details can expose address and address kind |
| Link status | Distinguish Searching, Connecting, MIDI ready and Disconnected; packet activity is not readiness |
| MIDI settings | Direct route to the existing note-route and clock controls; current selections remain visible |
| Disconnect / Off | Explicit immediate action; release only Bluetooth-owned notes and preserve USB/TRS owners |

GLO retains its normal page navigation and long-press landing behavior. SEL acts
on the visibly focused Connect/Disconnect action on this page; HOME returns
without disconnecting. Scanning progress is bounded and never freezes input or
sound. No generic successful-looking status may replace a failed GATT subscription.

Connect must capture the selected row's complete address and address kind, then
compare them with a fresh scan-row snapshot before acting. If the list changed,
show **Device list changed. Select the unit again.** Never connect by stale row
number, display name alone or an automatically substituted nearby device.

The present address is generated per boot and is not a durable hardware identity.
A list labeled **Seen this session** is truthful; **Saved paired units** would not
be. Companion unit names remain local organizational labels. Do not invent
persistent names, silently bind a new address to an old alias or promise automatic
reconnection after a restart. Durable pairing needs a separate licensed identity/
storage design, collision/reset behavior and migration tests before implementation.
Starting Off after a cold boot is the conservative initial proposal, until that
design and reliable startup have been qualified.

### Plain failure states

Use a short explanation and one action: **No nearby FMER found - scan again**;
**Connection timed out - retry**; **MIDI service not ready - reconnect**;
**Link lost - reconnect or choose another clock source**. A disconnected peer
must disappear from live-ready indicators. Keep detailed reason/counter history
available to Companion diagnostics without raw JSON or guessed causes on the LCD.
Do not describe Windows access restrictions or weak RSSI as proof of unsupported
firmware. Never retain a false MIDI-ready state after an interrupted transaction.

### Qualification before enabling the interface in a public build

1. Preserve the fresh address/kind selection guard and verify reordered/disappearing
   rows, duplicate names, cancel, bounded retries and recovery without a reboot.
2. Repeat both radio roles and both musical-clock directions, including independent
   note routing, Start/Stop/Continue, USB ownership and disconnect/reconnect.
3. Measure arrival timestamps, scheduled audio phase and jitter. Count continuity
   alone is insufficient; investigate the 110.69-122.77 BPM snapshots at a 120 BPM
   source before claiming tight sync. Keep malformed and stale timestamps bounded.
4. Close the unchanged mixed-workload CPU reserve gate without quality reductions,
   then repeat longer PCM/USB/UI and interference/reconnect tests with radio active.
5. Measure current draw, temperature, cold-start behavior and battery rundown on
   multiple units. The stock-derived supply/DC-DC setup works on two measured
   units with unchanged clocks, but its efficiency and battery cost are unknown.
   No percentage battery penalty or always-higher-consumption claim is justified.
6. Qualify supported PC/mobile/other-firmware peers separately. Publish a tested
   compatibility table; do not infer a three-unit cloud or Bluetooth audio from
   the current two-FMER MIDI result.

Only then add screenshots, the header/legend connection symbols, Help workflows
and Companion controls for these implemented states. Keep the normal build's
current radio-disabled behavior and the experimental evidence distinct until
that explicit promotion decision.

