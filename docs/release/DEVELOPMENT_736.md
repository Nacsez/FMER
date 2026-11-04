# FMER 736 development review

30 October 2026. Local work on `release/next-package-compat`; no remote push,
release replacement or publication is authorized in this pass. Published 734 and
the 735 draft artifacts remain unchanged. This is an owner test candidate, not
a claim that every release gate has passed.

## Changes for the next listening session

| Area | Implemented behavior | Verification and limits |
|---|---|---|
| Volume and controller changes | Continuous master-gain ramp and smoothed MIDI volume/expression changes | Exact settled values; retarget and output regression coverage |
| Abrupt FX edits | Bounded transition correction outside feedback paths for changed types, order and bypass | All 720 orders plus maximum-delay cases exercised; original reported squeal remains an incident without an exact reproduction |
| USB recording | Ring reserve now matches FMER's whole-block audio publication; explicit quiet/reprime handling during deliberate pauses | Actual Windows PCM capture; two channels contain the same final mono mix, not independent stereo or stems |
| Clock and notes | Concurrent single-instrument pattern/arp advancement; explicit external Start arming; corrected tempo estimator and source-specific timeout ownership | USB Start/Stop/Continue, tempo change, selected-source rejection and clock loss exercised on Malachite; electrical TRS still needs a transmitting external device |
| FX navigation | ALGORITHM selects the focused effect's flavor; SEL+ALGORITHM selects delay division | Filter, chorus/phaser, reverb and delay follow one convention; Drive has one saturation algorithm |
| Sound library | 224 original sounds and five 64-slot themed collections | All 192 previously approved recipes retained; 32 new voices rendered and checked; listening judgment remains with the owner |
| Paired banks | Explicit complementary Balanced preview avoids overlap with a chosen specialist collection | Exact slot substitutions and deployed manifests are retained; original/custom collections remain selectable without substitution |
| Companion | 736 protocol/catalog support, new libraries, illustrated Help and packaged offline Windows application | Extracted-package browser, library, audition, persistence and shutdown tests; firmware install still independently validates the device layout |
| Recovery diagnostics | Read-only retained exception/reset report | Added after the radio experiment failed during startup; does not clear or alter retained evidence |

## Five sound collections

Balanced is the mixed collection. Leads and Bass, Pads and Ambient, Drums and
Percussion, and Arps and Textures provide focused alternatives. The existing
Classic profile is retained separately for compatibility. A profile always
contains 64 instruments and can populate either bank. Balanced's approved
contents remain exact unless the owner chooses the clearly labeled paired
variant. See [loadouts and audition results](LOADOUTS_736.md).

## Boundaries that matter

The FM-1 TRS MIDI connector is input-only. Connecting two input ports cannot
provide synchronization. USB notes, USB clock, TRS notes and TRS clock are
distinct routing choices; accepting notes does not automatically select their
transport as the clock source. See [USB audio and DAW setup](USB_AUDIO_736.md)
and [stability evidence](STABILITY_736.md).

The normal 736 package excludes the experimental radio. Of six controlled
startup variants, the first five failed before a completed RF return. The sixth
passed initialization in 163,927 us after adding bounded stock-derived DC-DC
switching/tuning. Calibration succeeded, before/after RAM hashes match, local
canaries pass and startup error counters are zero. Supply fields remain 7/15,
clock registers are unchanged and CPU 1 remains held.

The fifth independent snapshot showed CPU 0 executing, CPU 1 held and DC-DC
disabled/LDO enabled. Earlier rail changes alone did not solve startup. The
third/fourth retained exception records are invalid and cannot diagnose their
failing registers. This controlled result supports a supply-mode prerequisite
in this configuration, not proof of every earlier fault's cause.

Malachite and Citrine now run the subsequent isolated RX candidate. Their 18-case
peer fixture passes both central/peripheral roles, notes both directions,
clock-driven sequence/arp with matching counts, Stop/reconnect and independent
USB ownership. Both startup checks and complete working RAM/MIDI cleanup pass;
saved catalogs remain unchanged. Four brief connected six-VA/all-FX peaks range
2,020-2,034 us, below the existing reserve gate.

Peer operation currently uses bench commands; musician-facing Bluetooth controls
are not implemented. The owner authorized the measured stock-derived power setup.
It works on two units with unchanged clocks, but current draw, temperature, cold
startup and rundown-battery behavior have not been qualified. No percentage battery
penalty or assumption of always-higher consumption is justified; DC-DC efficiency
is unmeasured.

The subsequent eight 30-second PCM comparison passes functional audio/USB gates.
Six-VA peaks 2,120-2,157 us pass reserve; mixed 4T at 2,255-2,274 us fails every arm, including
radio off. Both units' full musical preservation and test cleanup pass.
[PCM evidence](../../evidence/bluetooth-736-pcm-20261030.json). A subsequent
ten-minute peer capture stays functionally clean in one session and sends 8,360
generated notes. Six-VA peaks 2,166 us pass; mixed4T 2,255 us fails reserve.
Both units' cleanup passes. An independent audit finds master gain 326 to 124 to 81
during long 6V; long mixed stays 81. Cause is unknown. Reduced RMS matches that gain
ratio; constant-loudness long-audio comparison remains unqualified. [Long-soak evidence](../../evidence/bluetooth-736-soak-20261030.json).
This does not close
the heavier normal mixed-soak failure, extended endurance, cold startup or musical-jitter gates. Clock counts match, but sampled estimates
span 110.69-122.77 BPM around 120 BPM. Current PC GATT remains unreliable; the
previous PC MIDI success is separate from a dependable desktop workflow. Both
units retain their experimental images; normal release firmware stays unchanged.
See [radio investigation](BLUETOOTH_736.md),
[startup evidence](../../evidence/bluetooth-736-startup-20261030.json),
[PC evidence](../../evidence/bluetooth-736-pc-link-20261030.json) and
[two-unit peer evidence](../../evidence/bluetooth-736-peer-20261030.json).

Amethyst remains on original V16. The old updater's staging record overlaps
V16's sequence storage, so the new guard refuses that route before staging any
updater. A V16 migration requires a reviewed storage-preserving plan and a fresh
full-ROM backup; the older pre-V16 dump cannot establish its current state.
This is why another physical unit does not remove the migration boundary.

Four-channel USB stems, Bluetooth audio and three-or-more-unit Bluetooth groups
are not implemented. Four post-fader dry stems plus the shared wet master are
the proposed recording extension; the current shared nonlinear FX cannot be
honestly reconstructed as four independent wet stems.

## Acceptance before a public release

The final normal package is `fmer736-compatible-r1.fwsc`, SHA256
`5ce5ffd26c7e84033dc6ea13b994f0519d1a917dfbad672d9a775a1a96f88a0c`.
Its application occupies 235,584 bytes; RAM-resident code is 9,368 bytes,
static data/BSS span is 85,504 bytes (12,800 bytes free in that region), and the
fixed workspace remains 44,272 bytes. Malachite reports 226,832 bytes used in
the 294,912-byte startup arena. These are different resources, not one pool of
interchangeable free memory.

The final ten-minute mixed-engine recording has zero USB underruns, overruns,
missed packets, stalls or resets, and zero new audio faults or load shedding.
After Stop, its final ten seconds contain only the measured one-count Windows
conversion floor; no persistent squeal was reproduced. Saved-storage metadata
remains unchanged. **The overall stress result is still a failure of the CPU
reserve gate:** peak rendering is 2,266 microseconds, above the unchanged
2,177-microsecond target, although below the approximately 2,902-microsecond
audio deadline. Do not present a clean recording as a pass of that separate gate.

1. Keep audio functional and saved data unchanged under long mixed-engine use.
2. Preserve the existing 2,177 microsecond CPU reserve target. Passing shorter
   cases does not qualify a heavier mixed-engine case that misses that target.
3. Obtain owner listening feedback on transitions and the new sound collections.
4. Test electrical TRS clock with a real MIDI-output source and Ableton with its
   actual selected audio driver/input; USB simulation cannot close those rows.
5. Qualify radio startup, both link directions, disconnects, clock jitter and
   loaded audio before exposing a public Bluetooth workflow. Never widen CPU
   guards to hide the observed startup exception.

`TEST_REPORT.md`, `BENCH_LOG.md` and the linked evidence receipts record final
commands, builds and measured results. Private recordings, backups, complete
device logs and experimental packages remain in ignored `artifacts/` storage.
