# From public testing to 1.0

## Current work: 736 revision 2

This candidate implements six-voice single-instrument playing, four mono tracks,
two-FMER Bluetooth MIDI, working-state recall and guided Companion recovery.
Implementation is not release admission. The latest connected mixed-track
workload reaches 2,230 microseconds against the unchanged 2,177-microsecond
reserve gate, and an intermittent Bluetooth connection failure (0x3E) remains
under investigation. Do not call the full release qualified. See
[the current qualification record](QUALIFICATION_736_R2.md) and
[Bluetooth menu and workflow evidence](BLUETOOTH_UI_736.md).

Bluetooth audio, three-or-more-unit groups and general computer/other-firmware
interoperability remain separate work. Selectable display palettes and custom RGB
colors are also backlog items; the current display uses the fixed CADER theme.

## Historical intake baseline

Status checked 21 October 2026: the owner published `build-734-r5` at
18:19:44 UTC. Firmware is 734-r2; Companion is 734 r5. GitHub had no issues at
the time of this check. That is an intake baseline, not evidence of no bugs.
The GitHub release is published without its prerelease flag; the product remains
pre-1.0 under the owner's existing numbered-build policy.

## Work order

Owner direction, 22 October: reserve the wider promotional push for the stable
release. [Stable-release outreach](STABLE_RELEASE_OUTREACH.md) retains verified
directories, community/press contacts, proposed actions and installer checks.
No submissions or messages are scheduled or sent automatically.

| Lane | Immediate work | Completion evidence |
|---|---|---|
| Public feedback | Use the three issue forms and [triage process](BETA_FEEDBACK.md); group duplicates and record positive coverage | Reproduction, affected build and a traceable disposition for each report |
| Reliability | Prioritize installation, saved data, sound continuity, transport and mode regressions | Regression plus appropriate packaged/physical checks and owner or reporter retest |
| Companion | Keep exact package revision in diagnostics; extend separate-PC installation, recovery and library acceptance | Revision is already included in736 revision2 exports; actual package trials preserve data and drafts |
| Qualification | Expand loaded audio, USB-audio endurance, MIDI topology, power and recovery coverage | Repeated, measured runs with exact setup and no unexplained regressions |
| Bluetooth | Resolve the connected-load reserve failure and intermittent connection failure; measure timing, power and wider interoperability | Defined two-unit workloads pass before admission; group/audio support needs its own implementation and evidence |
| Release | Update Help and change notes with each accepted candidate | Verified source/assets, offline package, preserved data and explicit owner signoff |

The current [backlog](beta-backlog.json) contains known engineering/acceptance
items, not fabricated public reports. Add issue URLs when real reports arrive.
Keep published assets immutable while qualifying the next candidate. Use an
isolated branch or worktree when changing runtime/interrupts; promote only after
its gates pass. Do not reduce voices, FX, sample rate or interface
responsiveness to make a radio feature fit unnoticed.

## Candidate for the complete release

These are proposed exit criteria for the owner to review, not a claim that they
have all passed or a guaranteed ship date:

- No unresolved P0/P1 defects in supported workflows. Repeated P2 failures have
  a fix or an explicit owner-accepted limitation and workaround.
- All current automated regressions pass with skips explained. Installation,
  recovery and save-format changes have preservation/failure-path evidence.
- The exact portable package passes extraction, launch, offline operation,
  upgrade/library preservation and shutdown checks on clean Windows 10 and 11
  x64 environments. Existing development-PC checks are not clean-VM evidence.
- FM/VA, 1V/6V/4T, arp recording, Song, mixer, saves and supported MIDI
  have a repeatable physical acceptance matrix. A new mode must not reduce an
  existing mode's keyboard or sequencer behavior.
- Sustained loaded playback, USB audio and paired MIDI run for a proposed two
  hours per relevant setup without unexplained dropouts, stuck notes, resets or
  corrupt saves. Record CPU/queue/stack peaks; zero crashes alone is insufficient.
- Audio reserve is measured against the existing 2,177 microsecond target per
  128-frame block at 44.1 kHz; any miss requires explanation and an explicit
  engineering decision, not silently changing the threshold.
- All known critical candidate fixes have a follow-up test; the owner completes
  a sustained musical workflow on the exact candidate. Keep a suggested minimum
  one-week candidate observation window; elapsed time or an empty tracker alone
  does not establish readiness.
- Help, MIDI tables, compatibility claims, licenses, source rebuild and package
  hashes match the candidate. Installation compatibility remains a tested matrix,
  never "every firmware" by implication.

Two-unit Bluetooth MIDI has passed bounded physical functional checks, but the
latest connected-load result still prevents full candidate admission. If the
remaining timing, connection or physical quality gates fail, bring that evidence
to the owner for a scope/date decision. Do not generalize a short pair test to
every session or device. Group support requires three physical instruments;
Bluetooth audio requires a separate audio transport and its own qualification.

After each candidate, summarize newly reported problems, reproduced problems,
verified fixes, untested workflows and outstanding blockers. Report devices and
setups actually tested rather than a success percentage with an unknown denominator.
