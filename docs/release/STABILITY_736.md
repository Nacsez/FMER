# Audio and MIDI stability work for development 736

30 October 2026. Local development candidate; no publication or change to the
released 734 or draft 735 artifacts is implied. Hardware installation, USB
capture and timing qualification are recorded separately by the bench workflow.

**Current gate:** final normal 736/r1 passes the ten-minute USB/audio functional
soak, but the newly added mixed FM/VA workload reaches 2,266 us against the
unchanged 2,177 us reserve requirement. Overall release timing remains open.
This workload was not measured on 735, so it is not evidence of a regression
against that release. Experimental BLE remains excluded following startup
faults; normal firmware was restored and verified healthy.

## What the reports establish

The owner reported occasional clicks when changing the master volume, effects
or other settings; external TRS clock not consistently synchronizing playback;
and a sustained squeal that continued while the instrument remained playable.
Those are observations, not a single diagnosed fault. The following software
defects were independently reproducible; none proves the cause of the sustained
squeal or establishes that every reported audible artifact is eliminated.

| Confirmed mechanism | Change | Evidence |
|---|---|---|
| Master gain changed abruptly at a render boundary. | Retarget a bounded 256-sample linear gain ramp from the current value. Initial gain is immediate, and settled zero is exact silence. | Actual board-adapter waveform comparison against an independent unchanged-gain render; exact 256-sample settling and callback-size invariance. The old implementation fails the new regression. |
| MIDI channel volume/expression multiplied active FM/VA output immediately. | Smooth CC7/CC11 gain on each active voice. New notes initialize to the current channel gain; settled gain returns to the original path. | Both engines and both controllers: bounded first step, exact settled mute, restored oscillator trajectory, independent chunk sizes. The old implementation fails. |
| Discrete effect model/order/bypass edits could clear or reinterpret state and jump the output. | Bridge the changed wet contribution to its previous value, removing the correction over 256 samples, about 5.8 ms. | Twenty edit cases, reset/bypass contracts, desktop and device arithmetic, independent sample/block processing; the old implementation fails the first boundary-continuity check. |
| Single-instrument sequencer and arp were advanced through mutually exclusive branches. | Advance both on incoming clock; merge internal events chronologically so neither starves the other. | Concurrent pattern and arp output on USB/TRS/BLE input contracts, including Stop/Continue. |
| Local Play could set external-clock playback running before MIDI Start. | With Transport Receive enabled, Play arms playback and waits for the selected master's Start. Clock-only operation remains available with Transport Receive disabled. | Wrong-source transport ignored; clocks alone do not launch an armed sequence; incoming Start does. The old implementation fails this regression. |
| Integer tempo filtering biased the estimate used by synced delay. | Keep fractional clock-period precision in a Q8 accumulator; initialize directly from the first valid interval. | At 75 BPM quarter-note delay is 800 ms; after the tested change to 150 BPM it is 400 ms. |
| Active Sensing loss could panic unrelated input and local performance. | Retire only notes owned by the timed-out external transport. Clock-loss handling remains separate. | USB/TRS/BLE timeout and disconnect isolation; local keys/patterns and other external transports survive. |
| External-clock note attacks could inherit the previous render block's bounded attack allowance. | Close the allowance at the end of rendering so events received before the next render belong to that block. | Four-track synchronous attacks and combined pattern/arp timing checks. |

The earlier 735 voice-replacement bridge, six-voice capacity, four independent
mono tracks, sample rate and output protection remain. These changes do not add
an extra synthesizer voice, allocate in rendering, log in rendering, reduce
quality, truncate ambient tails or run a second effects chain. The FX correction
is applied outside all delay/reverb feedback paths. It removes a boundary step;
it cannot make intentional waveform discontinuities, clipping or all rapid
parameter motion perceptually inaudible.

The first integrated 736 hardware stress measured 2,188 us, eleven microseconds
above the unchanged 2,177 us reserve gate, with no audio deadline miss. That is
an open timing gate, not a qualified pass. The follow-up optimization moves the
master gain's steady scale and ramp/metric state outside its per-sample global
loads, splits processing at the exact settling sample and publishes counters
once per callback. It keeps the same 256-sample ramp and numerical operations.
Old and optimized adapters produced byte-identical 286,400-frame FM/VA renders
and output meters across dry/all-FX cases, 1–128-frame blocks and frequent gain
retargets. Evidence is in
[the gain equivalence receipt](../../evidence/master-gain-736-20261030.json).
Adapter, multitrack and MIDI regressions pass; the target follow-up is recorded
below rather than inferred from that output equivalence.
The contemporaneous 735 comparison reached 2,144 us in that same workload;
it is separate from the earlier 735-r9 qualification maximum of 2,141 us.

The optimized target follow-up in
`artifacts/development-736/stress-736-final/report.json` passes: dry four-track
replacement reached 499 us, dry six-voice replacement 698 us, and four-track
all-FX playback at 480 BPM with edits reached 2,170 us. That leaves only **7 us
beyond the required reserve**, so it does not establish capacity for additional
radio work. The USB counter interval had zero underruns, overruns, missed
packets, stalls or resets, with four deliberate pauses and 23 fade/silence
packets. Saved-data checks passed. This qualifies that defined workload with
radio disabled; the additional mixed-workload result below supersedes any
inference that all current reserve workloads pass.

Two further changes keep FX input/output peak meters and last wet-sample
history local during each callback, and clear the same quarter-rate track-scope
positions without visiting unused frame positions. No DSP arithmetic, recovery,
visual samples or protection was removed. Before/after files match byte for
byte in desktop and device arithmetic: 720 FX orders / 8,317,440 samples per
mode, and 104 synth scenarios / 1,501,760 samples with all four scope outputs
after every callback. All seven targeted regression suites pass. See
[the exact-output receipt](../../evidence/hotloop-736-20261030.json).

## Clock, notes and transport are distinct controls

Clock Source selects which transport's MIDI clock and transport are authoritative.
It does not select where notes may enter. Incoming notes still follow the receive
channel and existing note/control settings. Transport Receive selects whether
Start/Continue/Stop follow the master; disabling it allows a locally launched
pattern to use the selected external clock. Internal clock is a separate source.
The UI/help should state these distinctions directly instead of presenting a
single ambiguous “MIDI sync” switch.

The integration matrix covers USB, TRS and the new BLE ingress contract in 1V,
6V and 4T: selected/wrong-source clocks, Start/Continue/Stop, song position, tempo
changes, clock timeout, external arming and independent note reception. In the
single-instrument modes, an already requested single pattern can continue beside
the arp; enabling the arp does not discard that playback intent. A local Stop
clears that request, while an external Stop retains it for Continue.
One local voice still cannot sound two simultaneous attacks: its bounded local
onset allowance reports the skipped onset, while both generated MIDI streams
remain available externally. The live bench tests concurrent local pattern/arp
audio admission in 6V and tests 1V pattern transport independently.

Input ownership IDs are USB 1, TRS 2, local keyboard 3, sequencer 4, arp 5 and
BLE 6. Clock setting 3 explicitly maps to BLE input 6. BLE must not reuse input
4, which would collide with sequencer ownership. Independent bank-select and
Active Sensing state now cover the three external transports. The new
`fmer_dsp_input_disconnected(source)` API retires only that transport's notes and
bank/sensing session; it stops following generators only if that input is the
selected external clock. Existing local/generated output ownership survives a
USB disconnection. No automatic MIDI thru or note/CC echo is added.

The BLE checks here exercise the actual DSP entry point with simulated packets.
They do not qualify the radio, pairing, RF jitter or multiple peer groups. BLE
packet timestamps are not yet a sample-accurate event scheduler: packets already
coalesced by a link can produce timing jitter even though tick counts remain
correct. Radio/board evidence and any release gate belong to the separate BLE
qualification. The additive clock-source value also requires compatible
Companion validation and menu labels; old firmware must retain its older range.

## Sustained-squeal investigation

The original shorter regression renders each of the four reverb models with
maximum drive, modulation, delay feedback, reverb decay and filter resonance.
After three seconds of excitation and 32 seconds of unforced decay, its largest
final-second peak was 2.741e-10 full scale, with no non-finite recovery. This did
not reproduce the physical squeal.

The optional `fx_stability_desktop` and `fx_stability_device` audit executables
extend that check to every one of the 720 permutations of the six effects.
Each receives a deterministic four-part broadband phrase, twelve rapid
filter/model/order/time edits, then a fixed configuration and silence. Every
order gets 35 seconds of rendering; 24 distributed cases also get 95 seconds
with the maximum one-second delay. Long delays need the extra time: .85 feedback
at one second can legitimately take over 50 seconds to lose 60 dB. This audit
checks decay rather than introducing an arbitrary tail cutoff.

The cases distribute all four reverbs, both delay models, all three filter types
and cutoff values 20/80/1300/7000/20000 Hz across the orders. This is complete
order coverage, not the full Cartesian product of every parameter and order.
Each case checks finite/bounded output, no recovery sanitization, final tail
below -80 dBFS, decreasing late-window energy above -120 dBFS RMS and exact silence after reset.
The CSV retains final levels, energies, state peaks and output-limiter counts.
Limiter activity is expected under these deliberately extreme settings and is
not treated as a clean-sound measurement.

Both complete audits passed: 744 cases per arithmetic mode, 1,488 total cases,
54,960 seconds (15.27 hours) of simulated audio. Neither needed a non-finite
recovery. The largest final-second peak was 7.810e-6 full scale, or -102.15 dBFS.
The first run exposed an overstrict measurement assertion in one case per mode:
its final peak was below -143 dBFS, but its tiny residual lost less than 6 dB
between late eight-second windows. The audit now exempts energy below
-120 dBFS RMS from that slope test while retaining the final-peak requirement.
Initial results remain recorded. No DSP change or tail cutoff was made to
obtain the pass.

A separate actual multitrack-adapter regression runs four patterns at 300 BPM
for 12 seconds with 120 live filter/model/order edits, then issues Stop and lets
the unforced audio decay for 40 seconds. It passes the final -80 dBFS RMS check,
adds no non-finite recovery or allocations, and produces exact silence after
panic. This uses the real native-pattern/transport path, whereas the all-order
audit uses a deterministic synthetic four-part excitation.

Results and source hashes are in
[the sanitized receipt](../../evidence/audio-stability-736-20261030.json).
Raw CSVs and the duplicate receipt remain under `artifacts/audio-stability-736/`.
Do not substitute these host audits for on-device sustained playback with MIDI
traffic, knob motion and USB audio capture.

The board's existing late-DMA-half safeguard intentionally retains the previous
buffer instead of publishing into memory already being played. Repeated late
blocks can in principle make a repeating tone; that remains a hypothesis for
this report, not a reproduced cause. The existing severe-overload path requests
panic/protective pause and publishes zeros on subsequent safe callbacks. No
change to that board path is made by this audio/core pass. A recurrence needs
timestamped overload counters and an audio capture alongside the retained state.

## USB audio scope

The USB ring audit found a concrete scheduling mismatch. The pinned upstream
driver primes 104 stereo frames and regulates toward 80–128 frames. Its original
producer can publish smaller render chunks. FMER publishes its entire 128-frame
block only **after** DSP, MIDI/control adoption and scope capture. At a legal
2,177 us render time, the USB consumer can empty the old reserve before that
whole block arrives, even when the audio DMA deadline is met. Separately, native
state adoption and persistent saves deliberately stop audio DMA; the old USB
consumer continued draining and eventually repeated its last frame throughout
that quiet interval. These are distinct from endpoint stalls and DSP overruns.

The local 736 build applies a checked source transformation to the pinned USB
driver; the acquired upstream file remains unchanged. Prime is now 264 frames
and the regulation band is 240–288, still inside the same 512-frame ring. The
nominal additional buffering is 160 frames, approximately 3.63 ms at 44.1 kHz.
No audio-rate, precision, voice-count or ring-size reduction is involved. Native
restore, persistent save and OTA pauses explicitly discard queued PCM, fade the
last queued stereo frame to zero over 64 samples, then send silence until a fresh
render reprimes the stream. This is an intentional transport interruption, not
an effect-tail gate during ordinary playback. The fade work occurs only while
the DSP is deliberately paused.

Command 31 status schema 2 appends `intentional_pauses` and
`intentional_pause_packets`. The latter counts fade/silence packets from a marked
pause until successful reprime; it does not inflate `underruns`. Only the 736
native bridge accepts schema 2. Older bridges retain their existing schema 1.

The regression extracts and executes the actual original and generated driver
functions with a whole-block producer, 1 ms USB packets and bounded packet
jitter. Each version runs 64 deterministic 30-second schedules: short render,
2,144 us render, alternating load and variable 200–2,177 us render. Results:

| Host scheduling regression | Original driver | Local 736 driver |
|---|---:|---:|
| Schedules with starvation | 48 / 64 | 0 / 64 |
| Total ring underruns | 32,857 | 0 |
| Unmarked simulated native restore | 211 | 5 |
| Explicitly marked simulated native restore | 211 (no pause support) | 0 |

The original-driver test is a negative control: it passes only if it reproduces
the defect. Separate assertions cover bounded ring occupancy, monotonic stereo
pause fade, pause-counter semantics, reprime, native/storage pause ownership and
stale-operation refusals. These tests model scheduling, not USB host enumeration
or target interrupt timing. They do not establish that every observed hardware
underrun had this cause.

The first matched live comparison on Malachite used 90-second Windows captures
around a roughly 46-second workload containing repeated RAM scene adoption,
dry note replacement and a four-track/all-FX sequence at 480 BPM with live FX
edits. The counter interval covers that workload, not the entire 90-second file:

| Live comparison | 735 baseline | Initial integrated 736 |
|---|---:|---:|
| USB ring underrun delta during the measured workload | 56 | 0 |
| USB overrun / missed packet / stall / reset deltas | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 |
| Explicit intentional pauses / pause packets | Not exposed by schema 1 | 4 / 22 |
| Maximum render time in the four-track/edit case | 2,144 us | 2,188 us |
| Unchanged 2,177 us CPU reserve gate | Pass | **Fail** |

Both captures contain 3,969,024 frames at 44.1 kHz, approximately 90.0005 seconds
of PCM. The 736 run added no audio deadline overrun, generated-note drop or
retained crash, and its saved-data checks passed. Its four deliberate pauses
are expected during scene changes; their 22 fade/silence packets are visible
separately rather than being reclassified as successful continuous audio.
This is evidence for the USB scheduling repair, **not a release-qualified
timing pass or proof that the owner's sustained squeal is resolved**.

Local raw records are `artifacts/development-736/baseline-stress/` and
`artifacts/development-736/stress-736/`: `report.json`, `usb-before.json`,
`usb-after.json`, and `usb-audio/report.json` retain the intervals and WAV hashes.
The optimized follow-up described above passes this workload at 2,170 us with
zero USB fault deltas. The separate ten-minute result follows.

### Final normal-build ten-minute capture

Final normal 736/r1, compatible-package SHA-256
`5ce5ffd26c7e84033dc6ea13b994f0519d1a917dfbad672d9a775a1a96f88a0c`,
completed the isolated Malachite soak. The fixture uses ACID BITE, NASAL PIPE,
GLOCKICE and WIRE SNARE on four tracks at 150 BPM, all effects enabled, and 107
sets of live FX edits. It records about nine minutes of playing followed by
over 60 seconds of unforced Stop decay. No RAM restore or Panic occurs within
the capture; the original working state and MIDI setup are restored afterward.

| Final normal-build measurement | Result |
|---|---:|
| Captured two-channel frames / nominal duration | 26,460,160 / 600.0036 s |
| USB underrun / overrun / missed packet / stall / reset deltas | 0 / 0 / 0 / 0 / 0 |
| Intentional pause delta during capture | 0 |
| Audio overrun / MIDI overflow / generated-note drop / crash deltas | 0 / 0 / 0 / 0 |
| Final ten-second peak / RMS | 1 / 0.479 Q15 units |
| Maximum render time | **2,266 us** |
| CPU reserve limit / excess | 2,177 us / **89 us over** |
| Functional result / overall result | Pass / **Timing gate open** |

All sampled playing buffers contained signal above the audit's activity
threshold. The late tail is consistent with the observed Windows conversion
noise floor; it does not establish bit-perfect transport. No sustained tone
was reproduced in this workload. Streaming counters were sampled before the
endpoint closed; separate post-close deltas were also zero. Storage metadata
checks matched, and all clients closed after cleanup.

The earlier version of this same mixed-instrument fixture reached 2,279 us;
the final normal build measured 13 us lower. These are observed peaks on two
736 builds, not a general performance guarantee. This new workload was never
run on 735, so neither regression nor improvement relative to 735 is established.
Keep the reserve limit unchanged and qualify this fixture as well as the older
480 BPM stress before calling timing complete. The radio's startup faults and
its additional runtime budget remain a separate no-go; this result does not
qualify BLE or Bluetooth audio.

Receipt: `artifacts/development-736/soak-20261030T150257.163073Z/report.json`.
WAV SHA-256:
`0e8791e881f3182bdfad32a4288b2460433df5811004d854f8deaffad24a53a4`.
The before-optimization mixed run remains under
`artifacts/development-736/soak-20261030T144946.275490Z/`.

See [the USB regression receipt](../../evidence/usb-audio-736-20261030.json).

The current renderer supplies a two-channel interleaved PCM output whose two
channels carry the same mono mix. “Two channels” does not mean independent
left/right placement or four separate mixer stems. Device discovery, endpoint
streaming and Windows/DAW capture must be tested through the real USB interface;
the previous sandbox-only `MMRESULT1` was not proof of a device/driver defect.

Four-track recording would require explicit pre/post-FX tap semantics, buffers
and an output channel map, USB descriptors/endpoints and streaming support,
Companion/Help labels, and a fresh bandwidth/CPU/storage budget. Shared serial
effects cannot simply be assigned to four independent stems without defining
where their common return is recorded. Preserve the faithful mixed output as
the baseline before advertising additional channels.

## Verification and remaining gates

Nine targeted CTest suites pass: desktop and device-arithmetic synth/effects,
portable performance/multitrack, actual board adapter, multitrack adapter and
MIDI integration. The MIDI suite contains 312 integration checks. The negative
controls compile the old implementation against the new tests and fail the
expected gain, FX boundary and external-transport assertions.

Reproduce the optional audit with the existing host CMake configuration:

```text
cmake --build <host-build> --config Release --target fx_stability_desktop fx_stability_device
<host-build>/Release/fx_stability_desktop > stress-desktop.csv
<host-build>/Release/fx_stability_device > stress-device.csv
```

The unchanged target timing gates remain 2177 us reserve and 2600 us publication
guard for 128 frames at 44.1 kHz. The qualified 735-r9 stress maximum was 2141 us,
leaving only 36 us against the reserve threshold. New gain/FX transition work,
concurrent generators, radio work and USB traffic therefore need **new physical
qualification**. Host speed cannot establish that margin. Preserve banks and
projects for target qualification, and keep broad owner audition and soak
testing separate from automated correctness checks.

`tools/fm1_736_clock_bench.py` is the prepared, explicitly invoked Malachite-only
USB follow-up. It requires the verified physical USB location and exact 736
identity, preserves RAM/MIDI setup and checks storage generations for unintended
writes. It exercises receive-channel independence, USB rejection while TRS is
the selected clock, Start/Stop/Continue, 1V/6V/4T pattern progression, simultaneous
single-pattern/arp playback, tempo changes and clock timeout. Its Windows
`perf_counter` scheduler records send intervals and late rescheduling rather
than claiming precise wire-clock timing. Three offline tests cover valid fixture
construction, delayed-host scheduling without catch-up bursts and invocation
guards. Preparing or importing this script does not access hardware.

The complete live USB clock run passed on Malachite. Receipt:
`artifacts/development-736/clock-20261030T144300.759205Z/report.json`, script
SHA-256 `94a94ffae327edf99e3f9d1ca54d6ac21924d03ffec196f213e556d908e6233d`.
The 6V Start test generated six sequence and six arp notes; 4T generated
24 sequence notes; 1V pattern playback generated six. All tested Continue paths
resumed at the expected next pitch, 47. The separate 1V concurrent test retained
both output MIDI streams while admitting one coincident local attack and
reporting the other through the existing capacity counter. Wrong USB clocks
were ignored when TRS was selected, while accepted USB note reception remained
independent of that clock setting. Clock-loss handling and the 75-to-150 BPM
tempo transition passed. No new deadline overruns, MIDI overflows, rejected
messages, crashes, load sheds or LCD timeouts occurred; original RAM/MIDI were
restored and all persistent storage checks matched.

This is USB ingress evidence only. The live clock-period estimates changed
from 1,462 to 730 audio frames per tick; their computed quarter-note delay
durations were approximately 796 and 397 ms. Those are telemetry-derived
expectations, not measured echoes. Windows send lateness peaked at 3.61 ms;
the run is not a precise MIDI-wire-jitter qualification or a new audio capture.

The reverse source test (real TRS clock ignored while USB is selected) still
needs a physical transmitter. Effective beat-synced delay is checked by the
core tests; the live script reports the selected subdivision and clock-derived
expected duration, not an audio measurement or an unavailable telemetry field.

Related records: [735 CPU qualification](CPU_735.md),
[735 click diagnosis](CLICK_FIX_735.md), and local
`artifacts/audio-stability-736/{regression.log,report.json,stress-*.csv,stress-*.log}`.
