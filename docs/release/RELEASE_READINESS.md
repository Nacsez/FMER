# Current release work: 736 / Companion revision 2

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

Controls have been returned to the owner. Further device access requires a fresh
untouched-controls handoff; no bench operation is part of packaging.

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

## Historical candidate O checkpoint (superseded)

The following table records O evidence at the time; the final target is qualified
separately above. All pending/closed states in this section are historical.

Candidate O was installed and completely preserved on both units. Offline/source,
eight alternating-role connections, 30 actual-menu cases, both short mixed roles
and 18-second received-note/clock USB PCM passed. Its completed ten-minute combined
capture passed functional audio and restoration but failed the unchanged CPU gate
by two microseconds. O was not admitted; published files stayed unchanged.

| Contract | Historical O evidence / status |
|---|---|
| Preservation | Both O installs, 13 warm startup checks and full raw native/MIDI/catalog restoration independently pass. |
| Pairing | Eight O role-alternating connections and 30 menu cases pass. The long capture takes two firmware attempts, then stays connected; no universal reliability claim. |
| Long PCM/clock | 600.003628s /26,460,160 frames, 32,364 matching clocks, finite audible PCM, quiet tail and zero gated faults pass. |
| CPU reserve | O2,127/2,179us FAIL unchanged2,177us gate. Matched follower360.708event+1691.333DSP+127.500post includes preemption. |
| Short workloads | Both mixed roles pass at2,092/2,082 and2,124/2,047us. Separate18s notes/clock PCM passes. |
| Host/source | 1,344 Python tests/21 expected skips,45 rebuilt Release CTests and exact286,456-byte isolated source reproduction pass. |
| Gates remaining at that checkpoint | Final candidate CPU, physical-cold recall, V16 admission and package/source closure; no promotion or handback had occurred. |

See [qualification](QUALIFICATION_736_R2.md) for exact identities, matched-block
evidence and preserved M/L/K/J/I/H history. This historical section does not
qualify O or supersede the current admission above.

# Previous source milestone:735 / Companion r11

The owner authorized a source push and unpublished draft on October24,2026 after
successful second-computer testing. See [735 release notes](RELEASE_NOTES_735.md),
[installation](INSTALLATION_735.md) and [returned QA](COMPANION_R11_QA.md).
The exact tested Companion ZIP and firmware735-r9 are retained. Publication is
reserved for the owner. Published734-r5 remains unchanged. The table below is
historical734 evidence and must not be treated as a new735 qualification.

# Release preparation â€” build 734

Public release checked21 October 2026: the owner made Nacsez/FMER public and
published build-734-r5 at18:19:44 UTC. It contains firmware734-r2 and Companion734 r5.
The release is pre-1.0 in project scope, although its GitHub prerelease flag is off.
Published asset/tag bytes remain fixed. Development and feedback now follow the
[beta workflow](BETA_FEEDBACK.md) and [1.0 roadmap](ROADMAP.md).

| Area | Status |
|---|---|
| Feature specification | Reconciled against source: 11 arp types, Phaser, 32 song entries per lane, 64-step patterns and shared effects. |
| Manual graphics | 31 annotated feature sheets, five workflow diagrams and one shortcuts sheet; production renderer/browser captures, with illustrative state identified. |
| Copy and video preparation | General descriptions, individual highlights, exact limits, eight video plans and short-form alternatives drafted. |
| Help integration | Sheets appear in related offline handbook topics and a searchable visual gallery. Parameter/menu references remain available. |
| Source/public metadata | Clean allowlisted export, public README/AGENTS, feedback template, ignore rules and file hashes; no existing private history exported. |
| Extracted target source | Source-built runtime and public configuration inputs reproduce the exact 734-r2 application and FWSC; all 34 extracted-tree CTest suites and 42 loader checks pass. External compiler/headers required. |
| Firmware and radio | Firmware734-r2 remains locked; Amethyst has a verified V15/FMER round trip and returned-PC reinstall. Bluetooth first after release and primary feedback; not advertised as working. |
| Automated verification | Full workspace regression passes; live Amethyst comparison and preservation pass. See VERIFICATION.md and the exact portable rehearsal referenced by the release manifest. |
| Publication | Nacsez/FMER and build-734-r5 are public; future release publishing remains the owner's decision. |
| Original splash artwork | Owner confirmed ownership and GPL-3.0-only permission on 19 October; original PNG, generator and source notice included in both source packages. |

## Current acceptance and next work

The publication audit verified all11 downloaded assets, source/tag synchronization,
34 extracted-source suites,42 loader checks,11 portable-package checks and exact
firmware reproduction. Publishing is not evidence that every remaining acceptance
item passed. Separate-PC reset/edit/save acceptance has not been explicitly
reported since the r5 fix; keep that item open until it is observed.

The r5 package includes the r4 OEM V15 catalog and capability-gated community FM6
capture preview. Read [returned-PC QA](COMPANION_R5_QA.md) and
[catalog scope](COMPANION_R4.md). Track public reports without silently expanding
compatibility or radio claims. No device was accessed by the publication audit.

## Licensing and qualification boundaries

The owner has selected GPL-3.0-only for original FMER firmware, Companion and
default instruments and the original splash artwork. Dependency notices remain in
force. The artwork permission item is closed; [ARTWORK.md](ARTWORK.md) records the
owner's grant and the delivered source form. The linked-runtime gap is addressed for734-r2 by licensed source replacement,
with the compiler external and public configuration-data provenance. Read the
[options and boundaries](RUNTIME_REVIEW_734.md). No vendor proprietary engine
or runtime archive is linked; no bespoke permission request was made.

Source-rebuild results should be read at their actual scope: an extracted-tree
build on the development computer is not a clean Windows VM or universal binary
reproducibility qualification. Keep second-computer installation evidence separate
from source reconstruction and from physical audio/reliability tests.

Retained qualification limits include loaded audio reserve, long transport/power
endurance, optical display behavior and the complete recovery/starting-firmware
matrix. Public feedback can help prioritize these, but cannot turn an untested
transport or installation path into a supported claim. The portable release is
Windows10/11 x64; macOS/Linux and Bluetooth are deferred. Unknown layouts are
rejected before application writing.

## Requested feature list corrections

The named modulation stage is Phaser, not Flanger. Resonance emphasizes the cutoff
region; it is not a separate frequency parameter. LFO is a stored modulation
source rather than a seventh reorderable audio stage. Song has 32 entries per
lane with repeats/transposition; the 64 limit refers to pattern steps. Companion
installs bundled or local files and does not automatically download updates.
Battery percentage is an estimate; its USB color does not measure charger current.

Use MARKETING_COPY.md for publishable descriptions and the exact limits. The
visual guide is a manual aid: waveform captures are illustrative inputs rendered
by production code, not a new recorded performance or a physical LCD photograph.
