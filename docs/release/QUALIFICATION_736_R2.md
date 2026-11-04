# FMER 736 revision 2 qualification

4 November 2026 UTC. Source, physical results and release admission are separate.

## Local release admission

The exact final 736 revision 2 package is now promoted locally, and the guarded
V16 migration is enabled for that target only. The composed admission record is
[V16_736_ADMISSION.json](V16_736_ADMISSION.json), SHA-256
`f3d3cd386c7b942388c9574264fd4b94a2c33bd19dc1921a965b856f69fbd95d`.
A text-only V16 compatibility explanation and its metadata pin were refreshed in
all 13 catalog entries; all firmware payload bytes remain unchanged. Focused
admission/recovery and package/compatibility checks pass. Package closure is
recorded separately in the generated release manifest and exact portable
rehearsal record; hardware/admission checks do not themselves prove packaging.
Local activation is separate from publication.

## Final target (internal P): live reserve, PCM and physical-cold pass

Both designated units now run candidate P. Normal installation, all 13 warm
startup checks and independent preservation of 128 instruments, 16 project slots,
FX defaults, MIDI and working state pass. All 45 rebuilt Release CTests and
1,344 Python tests with 21 expected skips pass. An isolated source export
reproduces 286,392 application bytes from 1,102 files and 335 compiled inputs.

P moves the exact gain-ramp/steady output conversion and publication loop into
executable RAM without changing samples or publication order. The aligned code
uses 448 additional RAM bytes, leaving 32 bytes in that region; the measured
startup pool remains 243,184/294,912 bytes. Musical banks and heap use are unchanged.
Both short mixed-load roles pass: 2,082/2,105 and 2,027/2,055 microseconds, with
2,411 and 2,405 matching clocks. The first connection needed one firmware retry;
the reverse connection succeeded first try. Full musical and handle cleanup pass.
All 30 actual-menu cases also pass, including eight raw navigation-preservation
comparisons and four six-VA/all-FX peaks of 1,941-1,955 microseconds. All four
clock counts match; RX errors and variable tempo estimates remain visible.
The completed 600-second BLE/mixed4T/USB capture passes functional checks and
the unchanged CPU reserve: 2,066/2,163 microseconds, leaving a minimum 14-microsecond
margin. It contains about 539 seconds of playback and at least 60 seconds of
unforced tail, with 32,355 matching clocks, 15,337 notes per unit and 107 FX edits.
The actual 26,460,160-frame waveform is unclipped; its final tail peaks at one
Q15 unit. Full state/catalog/storage/handle cleanup passes. Initial pairing
succeeds first try in this capture; RX errors (67/125) and MASTER variation
(132-133/82-83) remain recorded without an assigned cause. The separate 18-second
incoming-note/clock-pattern USB check also passes. The owner then powered both
units off and unplugged them. Exact P read-only checks after restart independently
pass: lower uptime, loaded startup records, complete musical/MIDI/catalog/journal
preservation and current-boot clock qualification. One unit retains the reviewed
360 MHz register state; the V16-origin unit applies the reviewed normalization.
These records qualify the known configurations, not electrical frequency, power
draw, temperature or battery endurance. Final artifact/export closure is separate.
O's completed functional capture and 2,179-microsecond reserve failure remain
historical evidence. The unchanged gate is 2,177 microseconds. Root owns the
reviewed admission and package sequence; public publication remains the owner
action. Hardware evidence alone does not complete portable/source consistency.

## V16 migration qualification scope

The final exact target is qualified by composed evidence: a physical source-built
RAM-helper V16-to-earlier-FMER transaction with full readback and a cold start;
subsequent normal firmware updates preserving musical data; an exact final-target
writer simulation covering 189 sector steps and 2,477 fake NOR mutations; and
the final target's menu, mixed-load, actual USB capture and physical-cold results
above. A direct physical V16-to-final-target ROM transaction was not exercised.
The source fingerprint and protected geometry remain exact; variable user data
is archived rather than converted. Unknown source/layouts and other targets remain
refused. The actual ROM writer and startup verification are separate operations.

The tested restarts were performed and confirmed by the owner; lower uptime and
loaded records corroborate them. Software does not measure rail removal, electrical
clock frequency or PLL lock. No general torn-flash/power-loss recovery, damaged
bootloader repair, stock-V15 behavior under retained V16 boot, Bluetooth audio,
three-unit group, precise musical-jitter, radio-range or power/battery claim follows.
Historical failures below remain part of the qualification record.

## Historical candidate O completed warm checks / reserve failure

Candidate O is now installed on both designated units. All 13 warm startup checks
and independent preservation of 128 instruments, 16 project slots, FX defaults,
MIDI and working state pass. The full offline check passes 1,344 Python tests with
21 expected skips; all 45 rebuilt Release CTests pass, including 23 Companion
HTTP cases. An isolated source export reproduces all 286,456 application bytes
from 1,102 files and 335 compiled inputs, with eight closure guards.

O combines the guarded completed-packet receive path with exact-output pattern
snapshot cleanup. Eight alternating-role pairings and all 30 actual-menu cases
pass; both approximately 40-second mixed roles also pass at 2,092/2,082 and
2,124/2,047 microseconds. Received-note and clock-driven local-pattern USB audio
pass the separate 18-second capture.

The completed 600.003628-second combined Bluetooth/USB capture passes functional
audio, exact 32,364 clock totals, quiet tail and complete musical/handle cleanup.
It still fails the unchanged 2,177-microsecond CPU gate at 2,127/2,179 microseconds.
The follower's same worst block is 360.708 event + 1,691.333 DSP + 127.500 post-DSP
microseconds; elapsed phases include preemption. This capture connected on its
second firmware attempt, then stayed ready. Earlier first-attempt successes do
not establish universal reliability. RX errors rise 241/316, and MASTER readings
vary 132-133/82-83 Q10 with cause unassigned. Historical N/M/L/K failures remain.
Exact O physical-cold checks and release admission are not complete. No portable
promotion, public upload or handback is implied.

## Historical candidate N completed checkpoint / O preparation

Both units completed exact candidate N installation and all 13 warm startup
checks with complete instrument, project, FX-default, MIDI and working-state
preservation. Package SHA-256 is
`b34c9276a59c1c7d174fd23065b1b458a9a0f6cb7caad61916cfd65388d03e3a`;
ELF is `68770166f1436ed0dc9fb4b2f4f6b4155c310e5995e244a3885cfe2637782be8`.
N adds read-only observations; musical objects, clock and scheduling are unchanged.
All 45 rebuilt Release CTests pass. This does not qualify hardware behavior.

The alternating-role connection fixture passes its first five cases, then fails
case six after three fresh attempts (0x3E); the final two cases are not run. Full
cleanup passes. The failed peripheral saw an already plausible packet at its
first read; adjacent register values are not proof of packet completion or a
decoded radio-channel cause. Earlier failures occurred both with and without
completed audio halves during setup. The owner's closer placement is not a fix.

The separate long run records 26,460,160 frames / 600.003628 seconds, including
539.024 seconds of playback and at least 60.918 seconds of unforced tail. All
32,355 clocks match, 15,337 notes per sequencer and 107 FX edits complete. PCM
peak 519 / RMS 72.5579 Q15 and tail peak 1 / RMS 0.4791 pass. All gated faults,
endpoint closure and complete raw native/MIDI/catalog/handle cleanup pass.
**CPU reserve still fails: leader/follower peaks 2,123 / 2,178 microseconds
against the unchanged 2,177-microsecond gate.** RX errors increase 92 / 125;
MASTER readings vary by one/two Q10 counts, with cause unassigned.

Six raw selector12 records independently decode and match their before/after
counters. The follower's same worst block is 385.833 microseconds of event work,
1,658.042 DSP and 134.208 post-DSP, totaling 2,178.083. It includes control
adoption, pattern publication and active USB audio, but no native snapshot or
scope publication. These elapsed phases include preemption and multiple
functions; they do not identify a unique culprit or exclusive CPU cost.

Candidate O is prepared separately: a guarded completed-packet path retains full
radio validation and fallback, while direct pattern-buffer clearing and reuse of
same-call getters preserve all 716 snapshot bytes, PCM and MIDI. The snapshot
getter's linked stack falls from 788 to 68 bytes; no target-time saving is yet
claimed. Its exact package is
`cdac99cbaecdb76951158d0ed033eac5249f739ead3325050c57bc2cb3304d28`,
ELF `1e6617aafe3f599bc8db53ebd9272c09dbb837cfbe39650d75c2cf4a3a1b9a28`.
O source/linked reviews and 45 rebuilt Release CTests pass; installation and live
qualification are pending at this checkpoint. M's 2,196, L's 2,261 and K's 2,182
long-capture failures remain historical evidence. No release admission, final
portable promotion, remote synchronization or owner handback is implied.

## Historical candidate M completed checkpoint

Both designated units now run exact candidate M, package `6a92848c32dec4db16b415e801e5bfadbd5476b6eaa42e573c8a37a95c30f047`,
ELF `241bebb8d2371a4e02a55e4d8641d76163247e1f523381ccdfebd489c2cd7727`. Fresh backups, normal application writes, all 13 startup checks and
independently decoded preservation of 128 instruments, 16 project slots, FX
defaults, MIDI and working RAM pass on both. Observed startup allocation is
243,184 / 294,912 bytes, leaving 51,728 bytes; executable RAM retains 516 bytes.

M prepares the original four-model, 101-decay, eight-line reverb coefficients
before audio. Exact float matches use the table; arbitrary valid API values keep
the original calculation. There is no approximation or change to sample order,
voice count, sample rate or effects. Two same-compiler arithmetic profiles each
match 28,174,848 samples, activity and counters across 720 FX orders and the
canonical/adjacent-value cases. Only the effects object changes from L; protected
regions and clock/radio/board/synth objects remain unchanged.

All 30 actual-menu Bluetooth cases pass: both roles, inline Clock/Send edits,
navigation, generated notes, Start/Stop, local sequence/arp clock input and
disconnect ownership. Eight raw navigation comparisons preserve musical data.
Four connected six-VA/all-FX peaks are 1,965 / 1,972 / 1,947 / 1,975 microseconds,
below the unchanged 2,177-microsecond gate. Clock totals match 156 / 151 / 154 / 152.
All gated fault deltas and complete cleanup pass. RX-error deltas remain 16 / 8;
sampled tempo estimates vary 113.78â€“129.71 BPM. Four observed connections each
use one handshake; neither those counts nor matching clocks qualify general
pairing reliability or musical jitter. This menu fixture records no USB PCM.

The rebuilt exact-M Release suite passes 44 CTests. The full offline check passes
1,340 Python tests with 21 expected skips. An isolated 1,100-file source export,
333 compiled inputs and eight closure guards reproduce all 285,444 allocated
application bytes exactly. This is a source rehearsal, not a final release ZIP.

The first mixed-track arm completes 40.484 seconds at 2,092 / 2,085 microseconds,
with all 2,405 clocks matched and eight FX edits. The reverse-role connection
then fails before playback after all three bounded attempts (0x3E); both final
handshake observations are fresh. No reverse workload or CPU pass is claimed.
Complete musical state, catalogs and handles are restored. This is a failed
two-arm fixture despite the first arm passing, and the 30-case menu pass does
not erase it.

The independent combined run records 26,460,160 frames / 600.003628 seconds,
including 538.997 seconds of playback and at least 60.943 seconds of unforced tail.
The connection remains stable after two initial setups. All 32,354 clocks match;
15,337 notes per sequencer and 107 FX edits complete. PCM peak 536 / RMS 72.5001
Q15 and final-ten-second tail peak 1 / RMS 0.4791 pass. All gated faults, endpoint
close checks and full musical-state/catalog/handle cleanup pass. **CPU reserve
fails: leader/follower peaks 2,099 / 2,196 microseconds, 19 above the unchanged
2,177-microsecond gate on the follower.** RX errors rise 84 / 137 and MASTER
varies by one Q10 count on each unit; no constant-gain claim follows.

The first excess is observed between 459.118 and 462.118 seconds. Event maximum
stays 384 microseconds, DSP maximum rises 1,688 to 1,690 and radio ISR maximum
stays unchanged. Independent cumulative maxima do not identify the offending
block or its cause. Total render time also includes post-DSP pattern/native
publication, scope, USB tap and DMA copy. Read-only same-block attribution is
the next diagnostic step; no speculative quality or scheduling change is inferred.

A separate 18.018685-second USB PCM check passes both generated BLE notes while
the receiver sequencer is stopped and clock-driven receiver-local playback with
note sending Off. Its 794,624 frames are finite, non-clipping and nonzero, with
371 matching clocks, peaks 633 / 704 microseconds and full cleanup. Endpoint
start/alternate counters bind the actual captured unit. This simple fixture does
not qualify the heavy workload, analog sound or musical jitter. Exact-M physical
cold qualification remains pending; these warm results do not authorize release. L's completed functional long capture
remains a reserve failure at 2,261 microseconds; K's earlier failure is 2,182.
Do not infer that the cache fixes either physical result. Public V16 admission,
final Companion/source/media closure, remote synchronization and handback remain
pending; publication remains the owner's action.

The maintainer retains the sanitized evidence index and underlying private receipts; this public summary records their qualification scope.

## Historical candidate L completed checkpoint

| Item | Value |
| --- | --- |
| Package SHA-256 | `8664a3dfc827827d8e2a49317039191b73ec497c16e7504d793af5c4bb0329a0` |
| ELF SHA-256 | `4eaa4415b0c5ff77f2766c6d46b2de345b5ba4afdca58ed2676e79cfcb200727` |
| Reproduced application | 285020 bytes; SHA-256 `8fb69794b4c9b65d06b167e9e6ee735f1b694705ef41be99c7483622496ad0b8` |
| Change from K | Cache three unchanged FX phase-increment expressions; no sample-rate, voice-count, effect or arithmetic-order reduction. |
| Output preservation | 720 FX orders / 8,317,440 samples per arithmetic mode match each same-compiler baseline exactly, including activity/counters. |
| Linked boundaries | Only the effects object changes; protected sections and clock closure remain unchanged. RAM text retains 444 bytes. |
| Musical preservation | Both installations verify all 128 instruments, 16 project slots, FX defaults, MIDI and working RAM. |

The full menu fixture passes pairing in both roles, inline Clock/Send edits,
navigation, generated notes, panel Start/Stop, local sequence/arp clock input,
disconnect ownership and reconnect. All eight raw before/after navigation pairs
retain musical state; only generation/checksum fields differ. Four short
connected six-VA/all-FX cases peak at 1,981, 1,978, 2,002 and 1,988 microseconds.
The four clock totals match at 154, 151, 153 and 152. All gated fault deltas and
complete state/handle cleanup pass. RX-error counts increase 16/8 and sampled
tempo estimates vary, so matching counts do not qualify musical jitter.

Each of the four deliberate connections uses one observed handshake per unit.
That does not prove every future connection succeeds or resolve the earlier
establishment cause. K's bounded initial-attempt policy remains in L; no
automatic reconnect after MIDI READY, Bluetooth audio or group support is added.
This menu fixture records no USB PCM. The completed long capture is reported separately below; final package/source closure remains open.

The exact rebuilt L Release suite passes all 44 CTests. The isolated source
rebuild reproduces all 285020 allocated application bytes. These results are
distinct from the older Debug baseline and do not replace physical load tests.
The maintainer retains the sanitized evidence index and underlying private receipts; this public summary records their qualification scope.

The separate short mixed4T/FX run completes40.453/40.468seconds. Unit peaks
2164/2133 then2037/2039microseconds pass2177; both clock totals match2404/2404.
Eight FX edits per arm and complete cleanup pass. No PCM is recorded here and
the completed long capture remains a reserve failure.

The long USB/Bluetooth capture completes26,460,160frames /600.003628seconds,
including539.136seconds playing and at least60.812seconds of unforced tail.
The connection stays established,32362clocks match, each sequencer emits15339
notes and107FX edits complete. PCM peak494/RMS72.3138Q15 and final-ten-second
tail peak1/RMS0.4791 pass the activity/quiet checks. All gated fault deltas,
endpoint-close checks and full state/catalog/handle restoration pass.

Leader/follower CPU peaks2142/2261microseconds: the follower fails the2177gate
by84microseconds. RX errors increase82/171, and MASTER varies132-133/82-83Q10
with cause unassigned. First observed excess lies between228.117 and231.313s,
around FXedit45: event maximum rises384to447us, while the DSP maximum1698us and
radio ISR maximum remain unchanged. These are independently accumulated maxima;
they do not prove a same-block cause or uniquely attribute the spike to an FX
change or radio interruption. No constant-gain, click-free or analog claim follows.

M optimization work is not qualified by these L results. Public V16 admission
and final release staging remain blocked until the unchanged physical gates and
matched Companion/source/package checks pass.

## Historical candidate K checkpoint

| Item | Value |
| --- | --- |
| Package SHA-256 | `17202a9d5aed036becf318218c014c2000911fb920f3ee62d41c6cd8713cf9b4` |
| ELF SHA-256 | `b6517102a7a51fe349e667d6039ab16249f872cddccea70df174b241914d51d0` |
| Reproduced application | 284880 bytes; SHA-256 `7ea431364e76cf1dd653d5db447f60e604d17e98bbd286a26b0672a5c67187b7` |
| Change from J | Bounded initial connection attempts to the selected peer; linked musical objects, clock helpers and protected boundaries unchanged. |
| Preservation | All 128 instruments, 16 project slots, FX defaults, MIDI and working RAM verified on both units. |

Central initial connection failures of the reviewed kind can receive up to three
total attempts within the original 12-second deadline. Cancel/Off remains
available, and a link that reached MIDI READY is not automatically reconnected.
This is a bounded mitigation, not an explanation or repair of the underlying
radio establishment cause. The owner-reported 15-30 cm spacing remains an
uncontrolled environmental condition, not a range qualification.

All eight alternating-role actual-menu connection intents reach MIDI READY on
both units. Cases 2 and 6 each show two hardware connection setups within one
host intent, consistent with successful firmware retry; the intermediate failure
reason was not captured separately. There are no host connection retries.
RX-error counters increase by one per unit in case 2 and two per unit in case 4;
the separate gated fault deltas remain zero. Complete state and handle cleanup
passes. This does not establish failure-free pairing or general interoperability.

The short connected mixed4T/FX arms complete 40.453 and 40.531 seconds. The two
units peak at 2,106/2,107 and 2,174/2,049 microseconds, below 2,177 with only a
3-microsecond worst margin. Clock totals match 2,403/2,403 and 2,409/2,409.
No PCM is captured by those short checks; restoration passes.

The subsequent combined run records 26,460,160 USB PCM frames over 600.003628
seconds: 539.186 seconds of playback and at least 60.754 seconds of unforced
tail. It is not 600 seconds of playback. The connection remains established,
32,365 clocks match exactly, both local sequencers emit 15,343 notes, and 107 FX
edits complete. The follower endpoint is proved by its USB start/alternate
changes while the other unit remains unchanged. Both USB channels carry the
same mono master, not independent stereo or four stems.

Independent WAV analysis gives peak 501 Q15 and RMS 71.9208 Q15; the final ten
seconds have peak 1 and RMS 0.4791 Q15. Audio activity, quiet tail, all gated
audio/USB/MIDI/radio faults, endpoint closure and full preservation pass.
The leader/follower CPU peaks are 2,089/2,182 microseconds: **functional PASS,
CPU reserve FAIL**. RX-error counters still increase by 84/153. Observed master
gain varies by one Q10 count (132-133 and 82-83), with cause unassigned; this is
not a constant-gain or click-free listening qualification.

K's isolated source rebuild reproduces all 284880 loadable application bytes.
The exact final K Release controller regression passes. A separate 44-test
Debug CTest follow-up passes, but used existing binaries while K source was
changing; it is broad baseline evidence, not a final K/L rebuild. The earlier
full Python check (1340 tests, 21 expected skips) remains separately scoped.
No source-only result substitutes for the failed physical reserve gate.

Independent connection, short-load and combined-load reviews are indexed with
hashes in the maintainer-retained sanitized evidence index. Private device receipts are not distributed with the public source export.
All earlier J/I/H failures remain below. Bluetooth audio, three-or-more-unit
groups, musical clock jitter, analog quality, power and battery endurance are
not qualified by this checkpoint.

## Historical candidate J checkpoint

| Item | Value |
| --- | --- |
| Package SHA-256 | `1237214d6047c486f851dc910c36bf63b0a8ef19c086681ab4168580c806d58b` |
| ELF SHA-256 | `b71a889c3c88c727bd97e4b2f2de8c371cc37f3f1d84fe2ed10e0de7248e5b3c` |
| Reproduced application | 284464 bytes; SHA-256 `39b4fa6bcd565ed2d5e50bab2afb51200f10eaa43f159e280038a28773f48f04` |
| Change from I | Schema6 bounded handoff/audio-completion observations; musical objects and clock helpers unchanged. |
| Preservation |128 instruments,16 project slots, FX defaults, MIDI and working RAM verified on both units. |

The owner placed the units approximately15Ã¢â‚¬â€œ30cm apart during J preparation.
That distance is an owner estimate, not an independent range measurement.
Different distance, reboot and image mean later success cannot be attributed
solely to J. Eight actual-menu connections alternate roles successfully. The
two short mixed4T/FX arms complete40.578/40.562s with peaks2098/2128us and
2010/2057us on the two units, below the unchanged2177us reserve gate. Clock
totals match2407/2407 and2406/2406; restoration passes. No PCM is captured in
these short connection/timing checks.

Both later attempts at the600s USB/BLE/mixed workload fail their first pairing,
before playback or opening audio capture. Zero samples are recorded. Both
adopt fresh connections and close0x3E without valid RX; peripheral first real
events are119938us and118517us. These findings do not establish a cause, a
600-second CPU pass or an audio result. Cleanup and keepalive remain clean,
with original RAM/MIDI/catalogs restored. Intermittent establishment and the
long combined workload are still release blockers.

The latest full offline check passes1340Python tests with21expected skips.
The preceding separate44CTest pass includes23actual Companion HTTP tests.
The earlier six catalog failures remain in their failed report; they were
closed by reviewed source-pin correction and focused tests before this newer
complete check. Further K work requires its own build and evidence; no new
admission, remote publication or final handback is inferred here.

## Historical candidate I checkpoint

| Item | Value |
| --- | --- |
| Package SHA-256 | `8b2c419951ed506ee1d28473008ebdbb3f50f4cfdadd7e1e16d40cbb52a17435` |
| ELF SHA-256 | `8adacec1ac24498bd6dfaf6434d0d70dbdfe8dd731694e0299e92e8e4a2446cc` |
| Reproduced application | 284048 bytes; SHA-256 `4da89e8841e05884880ee474cbbd1b10bf30d6077b14dee4d9600c31433945e7` |
| New processing change | Cache128 integer VA note frequencies during initialization;512B table; desktop/device-arithmetic PCM remains exact. |
| Radio change | Bounded schema5 establishment observations; no connection retry or RF-policy change. |
| Musical preservation | All128 instruments,16 project slots, FX default, MIDI and working RAM verified on both units. |

The V16-origin unit's original installation report remains failed: Windows
returned `midiInAddBuffer` error6 while reopening MIDI for final identity checking,
after terminal stage2 acknowledgement and585728 required bytes transferred.
A separately hashed read-only reconciliation confirms healthy runtime, schema5,
qualified clock startup and complete preservation. No extra application write
occurred, and the failed record was not replaced with a success record.

Companion's resulting correction allows at most three transient read-only
reopens within the original verification deadline, following complete driver
cleanup and bound to the exact interface/location. It does not repeat either
firmware stage. An exhausted check reports **Firmware transferred; startup not
yet verified**. Tests pass68transport,7guidance and19loadout/install cases; the
last count is a recorded terminal observation without a retained raw test log.

The first I mixed-load run fails its initial connection0x3E before a playback
arm. Both sides adopt interval9/window2/offset5; no valid data arrives. The
peripheral's zero-event observation17us and first real event109172us are facts,
not a proven cause. The next connection-only attempt also stops on its first
failure: only the central advances its connection serial, while the peripheral
retains earlier observations. A later reverse-first eight-connection run passes
with one RX error and complete cleanup. Earlier failures remain qualification
blockers. All these fixtures restore original RAM/MIDI/catalogs; no keepalive or
cleanup errors are reported.

The follow-up mixed4T/FX timing fixture completes40.484s with Malachite/Amethyst
at2132/2172us, then40.609s with roles reversed at2134/2127us. Clock totals match
2405/2405 and2412/2412; all gated fault deltas are zero and complete restoration
passes. No audio was recorded and the worst reserve margin is only5us.

The subsequent600s combined USB-audio/BLE/mixed attempt fails before playback
or opening the audio endpoint: zero samples, no CPU/audio result. New central
serial13/offset5 is contrasted with retained peripheral serial11/rolecentral/
offset4 from the preceding successful session; its old first-RX indication is
not evidence of data received in this failed attempt. Cleanup passes both units.
Further observation work must carry a distinct candidate identity and cannot be
described as a connection fix before qualification.

The full I offline run retains six stale transport-hash failures among1328Python
tests with21expected skips. A reviewed13-record catalog repin changes no firmware
bytes or admission; the18affected regressions pass afterward. All44CTest cases,
including23actual Companion HTTP tests, pass separately. The source-only target
rebuild reproduces the exact application. No remote release/admission or final
handback follows from this checkpoint.

## Changes under review

- Bluetooth K3 Clock and K4 Send edit their settings on the Bluetooth page.
  Send uses the same `AUTO` label and routing semantics as MIDI OUTPUT.
- Working-state startup recall uses a separately owned, bounded two-cell
  journal. Named instruments and projects are independent. Automatic writes
  require stopped, quiet operation with no radio session or USB audio stream.
  See [Startup recall](STARTUP_STATE_736.md).
- Two scalar FM operator loops execute in the existing fast-RAM reservation.
  Their arithmetic and sample order are unchanged. Candidate G uses no clock
  increase, voice reduction, sample-rate change or effects reduction. The later
  V16 startup-clock qualification below is a separate approved operating change.
- Companion and illustrated Help use release wording, describe the actual
  two-unit Bluetooth MIDI scope, and retain honest installation boundaries.

## Historical frozen candidate H

H retains G's musical engine, sample rate, voice count, effects and guarded
memory layout. It adds the owner-approved startup clock normalization and
bounded BLE establishment observations described below. It adds no radio
retries, changes no RF register values, and makes no Bluetooth audio/group claim.

| Item | Value |
| --- | --- |
| Package | `fmer736-compatible-r2.fwsc`, 613169 bytes |
| Package SHA-256 | `aa92425a71484000cc4afcb307a3e18c5f89d025d0a43a3d9f93d4491bd68e28` |
| ELF SHA-256 | `e900552a0eef3bf3b7ec41c141d61e97480c55062cc061e1b7c03aeca10e65ea` |
| Loadable application | 283680 bytes; SHA-256 `cdcf66f005f0ff5d8e24cf279a1deec44747300995ff09b53f451d70971c1527` |
| RAM code | 24088 of 24576 bytes; 488 bytes remain |
| Initialized data / BSS | 7876 / 88048 bytes; 2368 bytes remain after alignment |
| Retained `.noinit` | 640 bytes, including the 132-byte clock record |
| Audio pool / workspace | 294912 / 44272 bytes; unchanged |

The clock functions occupy 1006 bytes in the existing RAM-code reservation.
The linked audit confirms all 26 calls remain inside that RAM closure, without
flash literal pools or compiler helpers on the mutation/failure path. The board
enters through a volatile indirect call after supply checks and before LCD,
DSP, USB, RF and audio initialization. Stack reservations, flash write barriers,
protected boot and storage boundaries are unchanged. Further hot-code growth
requires a new map and target timing review with only 488 bytes remaining.

### Clock scope and provenance

`firmware/fm1/clock_boot.h` adapts MIT-licensed `hal_clock_a` from
`jvitkauskas/m-bootloader` commit
`64b74d009e6d21fe85ca60754b7c01d438214804`.
Per-file provenance and source pins are in `firmware/fm1/CLOCK_PROVENANCE.json`,
with MIT attribution in NOTICE. This adapter is separate from the unchanged
licensed ROM recovery helper.

The known older 360 MHz profile receives zero writes. The exact known
V16-derived 320 MHz profile receives 15 reviewed clock-register writes using
the established 360 MHz setting and existing HSB/LSB dividers. Oscillator
selection, SPI, SFC configuration, supply settings, calibration, boot flash and
musical storage remain unchanged. Waits use the independent 24 MHz timer and
bounded checks; register readback is not an electrical PLL-lock measurement.
Unknown states, including the emulator's all-zero synthetic profile, receive
no clock writes and retain existing execution behavior. They are not reported
as qualified 360 MHz hardware.

Before its first write, the adapter arms the retained early-failure counter.
A post-write failure stays in RAM until the existing watchdog selects rescue
on the next startup. Rescue skips normalization, RF and DSP and retains the
diagnostic record. Source, linked-code and injected host failures establish
that control flow; physical clock-fault injection has not been performed.
Read-only opcode 41 exposes the record. Companion accepts it only alongside
an initialized, non-rescue audio runtime.

Warm H records show Malachite already at the recognized 360 MHz profile with
zero writes. Amethyst changes from the recognized 320 MHz profile with 15
writes in 1148.17 microseconds. Both retain their checked non-clock fields and
start audio without initialization failure or safe mode. Their pre-existing
SFC configuration differs and remains preserved. These results do not measure
current draw, temperature, battery cost or electrical clock frequency.

### Warm target checks

Both H updates pass complete 128-instrument, 16-project-slot, default-FX,
working-RAM and MIDI preservation comparisons. Runtime smoke passes, and both
preservation fixtures finish without cleanup errors.

The matched CPU fixture imports and verifies the same musical state on both
units, then sends the same six-VA/all-FX workload. It makes no MASTER, clock or
power changes. The unchanged reserve gate is 2177 microseconds:

| Workload | Malachite | Amethyst | Result |
| --- | --- | --- | --- |
| Matched six VA/all FX, radio Off | 1971 us | 1989 us | Pass |
| Matched six VA/all FX, connected | 1961 us | 1982 us | Pass |
| Actual-menu fixture, each central role | 1985 / 2001 us | 1953 / 1973 us | Pass |

All 30 actual-menu cases pass using GLO, K1, K2/ALGORITHM and SEL, without
direct radio action opcode 35. They cover both central roles, generated notes
in both directions, clock-driven local sequence/arp, panel Play/Stop,
disconnect/reconnect, independent USB note ownership, navigation and reversible
inline Clock/Send edits. All four sampled clock sent/received counts match.
Sampled tempo estimates range from 117.16 to 126.29 BPM around a 120 BPM source;
this is functional sync evidence, not musical-jitter qualification. Original
RAM, MIDI and saved catalogs are restored on both units.

The separate 18-second USB capture contains audible, finite output for generated
BLE notes and for a local pattern driven by BLE clock with note sending Off.
There are no clipped samples or new gated audio, USB, MIDI, performance or radio
queue faults. This simple fixture peaks at 633/750 microseconds and does not
replace heavy-load testing. Malachite gain remains 133; Amethyst varies by one
count, 82 to 83. No MASTER command is sent and no operator action is confirmed
within that window. The variation is recorded without attributing a cause or
claiming constant gain. The capture is the final mono mix on two USB channels,
not analog/speaker or click-free qualification. Cleanup and catalogs pass.

The establishment observer records bounded scalar scan, CONNECT_IND, first
event/receive and close/timeout state. BLE_DIAG remains disabled and there is no
real-time logging I/O. Nineteen simulated BLE suites pass. Earlier G connection
failures remain recorded; H success alone does not establish their cause or
prove a universal connection fix.

### Physical cold recall and ten-minute radio-Off loads

The owner confirms physically power-cycling both units. Read-only captures before
and afterward show successful H startup, no rescue/crash, exact MIDI and named
catalogs, and every original working-state musical byte preserved; only the
generation counter and its derived CRC differ. Startup recall loads generation 920
on the older-stock-boot unit and 4 on the V16-origin unit. The first takes the
recognized 360 MHz path with zero clock writes; the second repeats the exact
320-to-360 normalization with 15 writes in 1150.875 us. These observations do not
measure electrical frequency, current or battery runtime.

A distinct post-cold actual-menu run passes 30 cases and four connections across
both roles. Clock counts match 155/155,158/158,153/153 and154/154. Short six-VA/all-FX
peaks 1994/1969/1976/1980 us pass 2177 us. Sampled tempo 117.91?124.30 BPM is functional
clock evidence, not precise jitter qualification; RF error counts remain nonzero.

| Radio-Off workload | Peak | Reserve margin | Scope |
| --- | --- | --- | --- |
| Older-stock-boot unit, after physical cold restart | 2175 us | 2 us | 600.003628 s actual USB capture |
| V16-origin unit, warm startup | 2171 us | 6 us | 600.003628 s actual USB capture |

Both use the same mixed three-VA/one-FM four-track workload, 107 sets of FX edits
and at least 60 seconds of unforced post-Stop tail. Actual endpoint ownership is
proved by exclusive USB alternate/start counter changes. Each capture contains
26,460,160 frames of the final mono mix on two channels; all 27 opening buffers are
audible. The final 10 seconds have peak 1 Q15 and RMS 0.4791 Q15, within the unchanged
quiet-tail gate. Audio/USB/performance fault deltas are zero, named storage is
unchanged and complete RAM/MIDI cleanup passes. These very small margins do not
establish general headroom or active-radio load qualification. Gain observations
are 132/133 and 82/83 respectively, not constant-loudness or analog-output evidence.

### Connected mixed-track failure and fixture restoration

The first connected arm runs 40.485 seconds: the leader peaks 2121 us and the BLE
follower 2230 us, exceeding the same reserve gate by 53 us. All 2,405 sent clock ticks
are received and gated fault counters do not increment. This is a reserve miss,
not a measured audio deadline fault. No audio was captured in this timing fixture.

Reversing the radio roles then fails 0x3E before the second playback arm. Neither
unit observes valid connection-data RX; the peripheral's first observed event is
121,798 us after adoption, compared with 12,017 us at the central. The exact cause is
unproven. The two-arm fixture therefore fails; earlier warm/cold connections do
not establish that clock normalization resolved intermittent establishment.

The failed fixture also stopped servicing one host session during the peer wait,
allowing normal idle startup saving to checkpoint temporary test state. The first
observed 0x3E precedes that checkpoint completion by approximately 10.69 seconds;
the later save is not supported as the cause of the initial link failure. This
is approximate host/device timestamp alignment, not microsecond synchronization.
An action 13 trace can also describe a no-op/deferred capture and is not itself
a flash-write count.

Named instruments/projects remain unchanged. Original working state and MIDI
were restored and verified, then the original durable startup snapshot was
confirmed clean at generation 922 on the affected unit; the other remains 4.
The private fixture now maintains both host sessions during waits. This is a
fixture correction, not a firmware fix or a successful repeated stress run.
H remains frozen while further diagnosis receives a separate experimental identity.

### Source, emulator and migration checks

A fresh allowlisted export with 1098 files rebuilds all 283680 loadable H bytes
and the complete target layout exactly. Non-loadable ELF path metadata differs
and is not claimed to match. The extracted host passes all 42 CTests, including
23 real Companion HTTP cases. A 331-input manifest and eight guard tests bind
the compiled source/header/build/asset closure. Eight clock/parser/provenance
tests and four guide tests pass in that export. A subsequent parser-only fix
accepts an interrupted `UNCHECKED` observation between stage publication and
the corresponding MMIO write; nine focused tests pass and that state stays
unqualified. H target bytes are unchanged.

The unchanged pinned `fm1-emu` native interpreter at revision
`db8d472e62f35d18e392e3abc66474daed65ffe9` boots the exact H FWSC at configured
60, 240 and 360 MHz for four emulated seconds each. Display and nonzero audio
appear without interpreter halt. Each run reports unknown clock state, zero
adapter writes and no change to the harness-selected frequency. This tests
the actual package and interpreter, not browser WASM, physical PLL behavior
or target CPU reserve.

The exact H ROM-writer simulation passes its 189-step, 188-address,
2477-mutation transaction and final-header failure cases while preserving
every protected interval. Hardware evidence remains composed: V16-to-E with
the source helper, E cold startup, then protected FMER updates through G to H.
A direct V16-to-H ROM transaction has not been performed. H cold startup and
the defined radio-Off soaks now pass, but connected-load reserve and intermittent
establishment remain open. A final sanitized admission receipt and exact final
public package/Companion rehearsal are also necessary before enabling migration.
An image with verified write/readback but unqualified startup must be shown
as installed with startup checks pending, without automatic firmware retries.

Private receipts below remain local; their hashes permit later audit without
including unit identifiers or recordings as release assets. Paths are relative
to `artifacts/release-736-r2/`.

| Evidence | SHA-256 |
| --- | --- |
| `clock-module-audit-h/linked-review.json` | `67340ac588183d62d97c1164ac548afb6d4a52769f6d292a254c81173963781a` |
| `peer-controlled-h-r2/report.json` | `af510596e3a788ae235728c17e5bf9ca6485f117af56009a8bdb5273c4916af6` |
| `peer-menu-h/report.json` | `c60236c4501b7c3c2f9f0ad652a5a48418c48c89c006d4d866e4a23591e71f39` |
| `peer-pcm-h/report.json` | `ab1005cb086acc909fb02296986be4b947338467d12ccfd7fabb2c9e0384b457` |
| `source-h-rehearsal-receipt.json` | `a0d375fe5c793658007ec7f63a9d8184fdbcdd063912fa355f0bde7f9d821d30` |
| `emulator-clock-audit/boot-h-summary.json` | `931cf3d0a124288956ab4c7a5cdccc7b1314ca11b05af3013c0f20502a571f91` |
| `cold-h-independent-review.json` | `13649381290a5e3898dfd7732a3c416f2c75d8be1a0086a77ab06ced9730d034` |
| `peer-menu-h-cold-independent-review.json` | `8cba4958b8fd5e547eb2e29f7e8d5bf27ff6bcdb7ec3ea9b9a707f92a500afcb` |
| `malachite-usb-soak-h-independent-review.json` | `108c750aefe3c6063e3fe859a75946a8908fb30834374650d980020079d96974` |
| `amethyst-usb-soak-h-independent-review.json` | `20cba1340b3f6b944774e4f8c1f531a3955e383cc4da2e4dfe5ed900365063a5` |
| `peer-mixed-cpu-h-independent-review.json` | `f22cf3a7b2c67ddf6c28461080de60c5fd9b6296b0e4847336b55ea6f2266822` |
| `mixed-h-failure-ordering-review.json` | `1e831408d73aef6738dfab1b4f20b1263d14619d57bc7481c109f23bc01435de` |
| `post-mixed-h-owner-checkpoint/original-state-comparison.json` | `1d3328ff3ef5cf1266df48ccd0e4144b4654ab82c4b030b650751d2295ad2a76` |

The final offline `check` passes1327Python tests with21expected skips. Its receipt
is `artifacts/runs/20261104T033931.583986Z-check-24447a07/summary.json`.
The earlier generated Help NOTICE failure is retained in historical records;
regeneration, six focused Help checks and eight actual offline-browser checks
close that documentation defect. Companion's startup verification requires normal
audio initialization, ready storage and a qualified current clock record in
addition to verified image/backup lineage; incomplete startup cannot silently
become a successful installation or an automatic write retry.

These are development-computer checks. The final portable ZIP still needs a
matched fresh export and exact-package rehearsal after admission decisions.
No pending hardware gate is closed by the source or emulator rehearsal.

## Historical candidate G

Candidate G retains the final `AUTO` label, the correct `B` clock indicator,
exact sign-bit magnitude operations, and the zero-gain LFO optimization from F.
It relocates the unchanged synth renderer into the existing guarded RAM-code
region. The 5,795-byte interpreted RF register script moves to ordinary
startup-copied RAM data; the complete script remains covered by the retained
before/after RF integrity hash. No RF register values or clock settings change.
Earlier candidates A-G are not the current proposed H release asset. G's
completed checks and subsequent V16 clock finding are retained below.

| Item | Value |
| --- | --- |
| Package | `fmer736-compatible-r2.fwsc` |
| Package bytes | 613169 |
| Package SHA-256 | `7e94e6e0e0edbf5bcae99cddefc0fd3814c568c82e393afd692f6d8accc0f112` |
| ELF SHA-256 | `33fc05501c2b741008c4e0e5c7ae6bc3b6799e7fff74510b7bf0f36f35a7dfb6` |
| RAM code | 23084 of 24576 bytes; 1492 bytes remain |
| Initialized data / BSS | 7876 / 87952 bytes; 2464 bytes remain after alignment |
| Audio pool / workspace | 294912 / 44272 bytes |

The renderer occupies 4,384 bytes in guarded executable RAM. Its ten calls use
register-indirect instructions to cross the target's RAM/flash call-range limit.
The PC/write guards, linker region boundaries, audio arena, display workspace
and both stack budgets remain unchanged. The globals have moved within their
existing reservation; no fixed RF/calibration scratch address was found there.
The RF script's extracted ELF bytes still match the pinned original SHA-256
`df0b4e689e0e4f46a6cd88b1f75e4749566e736839405bb28faca54b7eea7238`.
Future hot-code changes still require a new map review; free application flash
cannot replace executable RAM automatically.
RAM audio routines may still call flash-resident helpers and are not safe during
flash erase/program. Existing quiet flash handoffs remain required.

## Historical audio and timing evidence through G

The two relocated target loops have byte-identical unrelocated instruction
streams: 168 bytes for the modulated kernel and 150 for the pure kernel.
The desktop host probe produced identical audio and state across
104 scenarios and 1,501,760 samples. Its before/after SHA-256 is
`c242a9773870e741fc0ca93e2caffe1ac8009f4136b47214e5718dce90f04982`.
These checks establish arithmetic preservation for those probes, not target
timing or bit-identical hardware output. Separate device-arithmetic regressions
also pass; the desktop comparison must not be described as a target PCM capture.

The pre-update ten-minute mixed four-track USB capture passed functional checks
and post-Stop tail checks with no new gated audio/USB/performance faults. It
reached 2250 microseconds against the unchanged 2177-microsecond CPU reserve
gate, so reserve failed. The owner confirmed physically lowering MASTER during
this capture. That observed gain change is explained; it does not retroactively
explain the separate October 30 gain anomaly.

Candidate C's ten-minute target soak passed functional audio/USB and preservation
checks, but peaked at 2296 microseconds and failed reserve. Candidate E also passed
the ten-minute functional audio/USB checks, quiet-tail checks and RAM/MIDI restore,
but peaked at 2283 microseconds and failed reserve. Neither is a CPU release pass.
Candidate F removes mathematically redundant zero-gain LFO work while preserving
phase and exact fixed points, and hoists an unchanged delay display getter. Its
144-case desktop and device-arithmetic PCM/state/scope comparisons are exact
(2,079,360 samples each). Its ten-minute hardware soak passes functional audio,
USB, quiet-tail and musical-preservation checks, but peaks at 2265 microseconds
and fails the unchanged reserve gate.

G's desktop and device-arithmetic PCM/state/scope probes remain byte-identical
to F across the same 144 cases and 2,079,360 samples each. Nine affected CTests,
18 simulated BLE suites and 40 focused Python checks pass. The additional RF
hash regression detects a change to every byte of the relocated script and
simulated executable RAM. The private audit receipt is
`artifacts/release-736-r2/cpu-g-offline.json`, SHA-256
`82114c3c0061850cd3f91ddc19d16c1ef6dc834cb60b61daa479007a9ebefb3e`.
G's ten-minute target USB capture now passes the complete mixed-track/FX workload,
quiet post-Stop tail, audio/USB fault gates and original-state restoration. Peak
render time is 2168 microseconds, below the unchanged 2177-microsecond reserve
gate. The final successful startup fixture's six-VA/all-FX sustained and
repeated-attack checks separately pass at1963 and1944 microseconds. Earlier
fixture runs measured1928/1954us but failed unrelated fixture assertions, as
recorded below. The owner reported another physical MASTER adjustment;
it is recorded as operator action, not an unexplained gain regression.
Startup-copy/guard checks and physical cold recall pass on both units. Current
peer and V16-clock findings below remain separate from the Malachite soak;
this is not a broad battery, thermal or jitter result.
The 2902-microsecond block period,
2600-microsecond publication guard and 2177-microsecond reserve gate are unchanged.

## Historical devices and preservation through G

Malachite has a fresh complete backup of all 128 instruments, all 16 project
slots, working state, MIDI settings and default FX routing. E and F were
installed through the protected application-only updater; their startup and
functional results are recorded above. F cleanup restored the working state and
MIDI settings. G is now installed, and the complete 128-instrument/16-project-slot
comparison, FX-default preservation, RAM/MIDI restoration and runtime smoke pass.

Amethyst's V16 migration has a verified final ROM image and a successful owner
cold restart into FMER. Moving it from the shared hub to a direct USB root port
allowed the reviewed stock ROM command to enumerate the ROM interface. The
first RAM-helper upload stopped with Windows error 31 before helper execution
or any flash write. Reopening the stable, identical ROM interface without
another reset command succeeded. Two complete 1-MiB reads match byte-for-byte;
their full digest is retained in the private backup receipt.
The cause of the transient upload failure is not proven.

The V16 application/boot region matches the reviewed official package. The
protected identity sector matches the earlier backup. Native V16 storage is
nonempty and must remain recoverable from the backup. The old FMER updater is
not admitted on V16: native staging can overlap its storage. The separate
source-built MIT recovery helper completed the reviewed candidate-E sector plan:
full original preimage checked, application header invalidated first, application
and explicitly initialized FMER journal written, root CRC published last, and
the complete final ROM verified. Boot, configuration gap and protected tail
remain unchanged. The original V16 musical storage remains recoverable from its
full backup; it is not converted to FMER projects or instruments.

The physical ROM migration installed E. After successful cold startup, the normal
935 updater installed G while retaining the V16 boot code. G startup integrity,
audio/radio initialization, all128 instruments/16 project slots, working RAM,
MIDI and FX-default preservation pass. An exact G ROM-writer simulation separately
passes all2477 mutations and final-header failure cases. This is composed
qualification of V16-to-E, normal E-to-G and the exact G plan; it is not a claim
that a direct V16-to-G ROM transaction was performed on the unit.
Companion's public migration gate remains disabled pending final paired checks.
Interruption diagnosis is read-only and requires
the admitted RAM helper to remain running; no automatic retry, resume or
general power-loss recovery is claimed.

Fresh-storage verification exposed a read-only Companion parser omission: the
boot-empty Load result legitimately uses slot65535. The parser now accepts that
sentinel only in its idle no-job/no-recalled-slot context. All outbound slot
bounds remain unchanged; the exact observed frame and negative cases have tests.

The startup fixture needed two corrections before final qualification: its local
CPU note admission now permits the exact velocity100 workload, and its catalog
comparison treats the protocol's global journal generation as an observation
counter rather than a per-instrument revision. Original working state was verified
after each stop; raw catalog comparisons show unchanged CRC/name/presence data.
These fixture failures are retained as failed runs, not counted as passes.

The corrected startup fixture passes actual-menu K3/K4 inverse edits without
page changes, an unsaved working-state/MIDI automatic checkpoint, full original
RAM/MIDI restoration, and a second checkpoint of that restored state. All144
named catalog rows retain their payload CRC, name and presence; the checkpoint
advances the journal generation as designed. After the owner's physical cold
restart, both units loaded their original saved working state and MIDI settings
without a new automatic write. Malachite loaded generation920 and Amethyst2;
both report loaded1/result0 and saved_count0. Exact RAM/MIDI and named-catalog
comparisons pass. These read-only checks did not write firmware or reset a unit.

## Historical G clock and peer findings

The final actual-menu peer fixture passes all30 functional cases, both central
roles, notes, clock-driven local playback, Stop, reconnect and independent USB
note ownership. Complete original RAM/MIDI/catalog restoration passes. Its CPU
reserve gate does not pass on Amethyst: six-VA/all-FX peaks2265/2271us, while
Malachite measures2013/1994us against the unchanged2177us limit.

A matched native-state comparison with Bluetooth off gives1971us on Malachite
and2262us on Amethyst. Both use exactly the same instrument/effects and MIDI
configuration. Validated protected boot configuration records request360MHz on
the older stock boot and320MHz on V16, with the same24MHz oscillator and bus
divider fields. FMER G inherits those system clocks. TIMER4 measurements use
the independent24MHz oscillator; this is not a software conversion error.
The measured slowdown supports the inherited-clock explanation but does not
establish electrical clock frequency or rule out every hardware difference.

The owner explicitly chose qualification of the established360MHz setting on
V16-migrated units. The resulting H startup adapter uses the pinned MIT clock
sequence in copied executable RAM before LCD/DSP/USB/RF/audio initialization,
strict known-state preflight, bounded oscillator waits, register preservation,
and the existing watchdog rescue path. Existing360MHz and unknown/emulator
states receive no clock writes. Readback is not a PLL-lock measurement. This
required a new image, map review and physical regression. Completed H checks
and remaining gates are recorded above; no power-consumption claim follows
from the host tests.

Two subsequent connection attempts failed with0x3E before any MIDI packets.
One peripheral did not accept CONNECT_IND; the other accepted it but exchanged
no connection data. These are retained failures, separate from the earlier
functional pass and from CPU reserve. H adds minimal establishment diagnostics;
no speculative retry or claim that clock normalization fixes them is made.
Both units' saved musical data and original working state were restored after
each attempt. The owner confirmed adjusting MASTER on both units during this
session and raised Malachite to a modest capture level. These gain changes are
operator actions; the historical October30 anomaly remains unexplained.

An allowlisted source export builds independently of private acquisitions. Its
target image reproduces all281620 loadable application bytes and the candidate-G
memory layout; differing non-loadable ELF metadata is not treated as a binary
match. The extracted host passes all41CTest cases, including23 real Companion
HTTP tests. A322-input manifest records the compiled/build/asset closure so the
final source package can be checked after documentation-only updates. This is
a rebuild on the development computer, not a clean-machine compiler qualification.

The repeated full workspace Python baseline passes1310 tests with21expected
renderer-dependent skips. The following host build and all41CTest cases pass,
including23real Companion HTTP tests. Those skipped cases are covered by the actual-host HTTP tests
and are not represented as successful device or Python executions. Subsequent
documentation and admission-gate edits receive their focused checks separately.

The preliminary portable ZIP passes14extracted-package checks with bundled
Python and a minimal PATH: actual Edge controls, library/OEM/profile workflows,
offline Help, audible host rendering, per-user persistence, graceful replacement
of an idle older service and last-tab shutdown. ZIP SHA256
`5237cb2ea2f1cda70bab49c6e90bfefc2f03db3178e44e998447da8e1abfc242`.
This is a development-PC rehearsal, not a clean second-PC or hardware installation
test. It retains the disabled V16 migration gate and is not the final release
asset. Final admission/prose changes require a new matched source/package and
exact-ZIP rehearsal before staging.

## Scope retained

Bluetooth MIDI supports one peer, not Bluetooth audio or a three-unit group.
USB audio presents the mono main mix on two channels, not four isolated stems.
TRS MIDI is input-only. General PC Bluetooth compatibility, precise musical
jitter, current draw, temperature and battery-runtime cost are not established
by successful two-unit musical tests. Cold-start and physical audition remain
distinct from host tests and warm software restarts.

Private ROMs, unit identifiers, recordings and detailed bench logs stay outside
the public source export. Published 734/735 artifacts remain unchanged. Any new
GitHub release remains an unpublished draft for the owner's review.
