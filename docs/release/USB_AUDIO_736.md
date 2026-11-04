# USB audio audit for 736

30 October 2026. Source/descriptor audit, scheduling regressions and the initial
matched live comparison. Final normal 736/r1 completes the ten-minute USB/audio
functional soak with zero streaming faults and a quiet unforced tail. Its new
mixed-instrument workload still fails the unchanged CPU reserve requirement;
that remains a release gate. Descriptor recognition alone does not establish
a continuous recording.

## Current transport

FMER exposes USB Audio Class 1 capture: **two channels, 16-bit, 44,100 Hz**,
with an asynchronous isochronous IN endpoint 4. Both channels carry the same
final mono mix. This is not stereo imaging or four independent mixer stems.
There is no USB audio playback endpoint or 48 kHz alternate setting.
The board taps the final interleaved Q15 master output immediately before the
audio DMA copy, including the current master, mixer and shared effect settings.

The ring remains 512 two-channel frames. The pinned upstream source primes
104 frames and targets 80-128; the checked 736 build transformation primes 264
and targets 240-288. FMER publishes whole 128-frame blocks after rendering, so
the extra reserve prevents legal render time from starving the USB consumer.
The additional nominal buffering is 160 frames, approximately 3.63 ms.
The acquired upstream source remains unchanged. Packets carry up to 46 frames
(184 bytes) per USB millisecond; packet-size correction tracks the physical
I2S clock's small difference from nominal 44.1 kHz.

Native scene adoption, persistent saves and OTA intentionally pause rendering.
736 marks those interruptions, discards stale queued PCM, fades its final
queued two-channel frame over 64 samples, then sends silence until fresh audio
reprimes the stream. Ordinary Stop still allows the effect tail to decay.
Command 31 schema 2 appends `intentional_pauses` and
`intentional_pause_packets`; these distinguish deliberate interruption from
unexpected ring underruns. Older firmware and bridges retain schema 1.

USB Master/Link mode replaces normal PC-device operation and detaches normal
PC UAC/MIDI. Returning to PC/NORMAL must rebuild those interfaces cleanly. A
USB-C cable alone does not determine which software role is active.

## Evidence and remaining qualification

The extracted actual driver regression exercises 64 deterministic 30-second
schedules with a whole-block producer and USB packet jitter. The original
driver produced 32,857 underruns across 48 schedules; the transformed driver
produced none. Explicit pause handling also eliminates the separately simulated
native-restore starvation. This models scheduling, not host enumeration or
physical interrupt timing. See the
[regression receipt](../../evidence/usb-audio-736-20261030.json).

The initial Malachite comparison captured 90 seconds on each firmware, around
roughly 46 seconds of repeated RAM scene adoption, note replacement and dense
480 BPM four-track/all-FX playback with edits. Counter deltas cover that measured
workload rather than the whole 90-second recording:

| Measurement | 735 baseline | Initial integrated 736 |
|---|---:|---:|
| USB underruns | 56 | 0 |
| USB overruns / missed packets / stalls / resets | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 |
| Intentional pauses / fade-silence packets | Unavailable in schema 1 | 4 / 22 |
| Four-track/edit render maximum | 2,144 us | 2,188 us |
| CPU reserve requirement | At most 2,177 us | At most 2,177 us; **failed** |

Both WAVs contain 3,969,024 frames at 44.1 kHz. The 736 workload added no audio
deadline overrun, generated-note drop or retained crash. Saved-data checks passed.
The deliberate pauses remain transport interruptions, not a claim of unbroken
playback through scene adoption. The follow-up master-gain optimization has
byte-identical host output over 286,400 FM/VA frames. Its target follow-up passes
at 2,170 us in the same dense four-track case, with zero USB fault deltas and
four intentional pauses / 23 fade-silence packets. Only 7 us remain beyond the
required reserve; this does not qualify extra radio workload. The optimized records are under
`artifacts/development-736/stress-736-final/`. See
[the stability report](STABILITY_736.md) for the exact scope and remaining gates.

Raw local evidence is under `artifacts/development-736/baseline-stress/` and
`artifacts/development-736/stress-736/`. Each includes `report.json`,
`usb-before.json`, `usb-after.json` and `usb-audio/report.json`; the capture
reports record the WAV hashes. These data do not yet reproduce or explain the
owner's sustained squeal.

The final normal-build soak in
`artifacts/development-736/soak-20261030T150257.163073Z/report.json` adds
26,460,160 captured frames (600.0036 nominal seconds). Four mixed FM/VA
instruments play with all effects and 107 sets of FX edits, followed by over a
minute of unforced Stop decay. There are zero USB underruns, overruns, missed
packets, stalls, resets or intentional pauses within the recording, and zero
new audio deadline faults, generated-note drops or crashes. The final ten
seconds peak at 1 Q15 unit with RMS 0.479, consistent with the observed Windows
conversion noise floor. No persistent tone was reproduced. The final streaming
snapshot precedes endpoint close; post-close counter deltas are also zero.
Original RAM/MIDI state was restored and storage checks passed.

This run is a **functional pass and an overall timing-gate failure**: peak
render time is 2,266 us, 89 us over the unchanged 2,177 us reserve limit. The
earlier 736 run of this same fixture reached 2,279 us. The mixed fixture was
not run on 735, so it cannot establish a regression or improvement against
735. The older 480 BPM workload and this mixed soak must both qualify. BLE
remains excluded after experimental startup faults; normal firmware is healthy.

Final normal compatible-package SHA-256:
`5ce5ffd26c7e84033dc6ea13b994f0519d1a917dfbad672d9a775a1a96f88a0c`.
Captured WAV SHA-256:
`0e8791e881f3182bdfad32a4288b2460433df5811004d854f8deaffad24a53a4`.

## Diagnosis of missing Windows/Ableton audio

1. Check PC/NORMAL mode and the expected composite USB device. Capture is an
   **input/recording endpoint**, not a Windows output.
2. Enumerate Windows AudioEndpoint and WinMM/WASAPI devices by endpoint identity,
   not only display name. Windows may retain `Line (FMER Test01)` while current
   firmware identifies as FMER.
3. Query command 31: configured, alternate, primed, flowing, feeding, ring fill,
   starts/packets/frames, underruns/overruns/missed/stalls, adjustment counts,
   fill bounds, USB resets and, on 736, deliberate pauses. Keep timestamps and
   the verified physical USB location.
4. Open the two-channel recording endpoint at 16-bit 44.1 kHz. Correlate PCM
   energy with a known note. Exercise close/reopen, Windows rescan, USB role
   return and concurrent MIDI/audio.
5. Run a sustained pattern/all-FX capture without RAM restores, logging counters
   and PCM throughout, then Stop without Panic and measure the unforced tail.
   Distinguish Windows conversion noise, endpoint-close events and external
   incoming notes from an internally sustained effect or missing USB packets.

The earlier 735 audio probe worked outside the agent execution sandbox;
MMRESULT1 inside that restricted context did not indicate a device/driver
failure. Repeat outside that restriction when diagnosing endpoint availability.
Ableton's selected driver must expose the Windows capture endpoint; Companion's
MIDI connection does not itself select an Ableton audio input.

## Four stems: feasible scope and honest boundaries

| Option | Audio meaning | Nominal payload at 44.1 kHz / 16-bit |
|---|---|---:|
| Current two channels | Identical copies of the final shared-FX mono mix | 176,400 B/s |
| Four mono stems | One post-instrument/fader track per channel, before shared FX | 352,800 B/s |
| Six channels | Current two-channel master plus four mono dry stems | 529,200 B/s |
| Four stereo stems | Eight channels; requires a defined per-track stereo/FX policy | 705,600 B/s |

These are payload arithmetic, **not measured endpoint capacity**. Six channels
at the existing maximum 46 frames require 552 bytes per packet, below the USB
full-speed 1,023-byte isochronous limit, but FIFO allocation, descriptors, ring
sizing and Windows/DAW routing still need implementation and qualification.
Existing 184-byte endpoint storage cannot simply be relabeled.

Shared nonlinear or reordered FX cannot be separated into four independently
wet tracks after mixing. Four independent FX chains cost additional CPU/RAM
and change the sound. The useful first stem profile is four post-fader dry mono
tracks plus the preserved wet master. It needs preallocated taps and a clear
recording mode; the existing two-channel mode should remain the default.

Community resampling/48 kHz and multichannel variants are research candidates,
not grounds to replace the stack wholesale. Audit and qualify each descriptor,
ring and lifecycle change separately.

Release wording: **Two-channel USB recording of the final mono mix; separate
USB stems and Bluetooth audio are not currently available.** Missing or silent
USB recording remains a bug to investigate, rather than a stem-mode limitation.
