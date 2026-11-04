# Bluetooth MIDI connection workflow — 736 development

30 October 2026. This is the implementation and qualification record for the
on-device connection workflow. The radio's earlier successful diagnostic tests
did not implement a musician-facing pairing screen. The owner could select MIDI
settings that mentioned BLE but could not discover and connect a peer through
the instrument menus. That is an interface gap, not evidence that the previously
tested peer radio link failed.

This work stays local. Normal 736r1 and published 734/735 packages remain
unchanged. Malachite and Citrine are the two authorized development units;
Amethyst remains on V16. Instruments, projects and working states are preserved.

## Scope and user contract

The connection screen must distinguish three different choices:

1. **Wireless connection:** turn the radio off, make this instrument available,
   find another instrument, select a discovered peer, connect or disconnect.
2. **Musical timing:** select the clock source, send clock and receive transport.
   Which instrument initiated the radio connection does not determine which
   instrument controls musical time.
3. **Musical notes:** choose whether keys and generated sequence/arp notes are
   sent. Receiving clock alone must not duplicate the master's notes on a unit
   that is already playing its own patterns.

The finalized panel contract adds **GLO / BLUETOOTH MIDI** immediately after USB
LINK and before ICON LEGEND. Its stable model page ID is 10; it is the seventh
page in the displayed global traversal. Existing global page IDs remain stable.

| Control | Action |
|---|---|
| K1 | Select Off, Discoverable or Find. SEL applies the selection. |
| K2 / ALGORITHM | Select a discovered peer; the selected name and four-hex suffix identify the current radio session. |
| SEL | Apply a pending mode, connect the selected peer, or disconnect a ready/connecting session. It never saves MIDI settings on this page. |
| K3 | Open MIDI CLOCK. |
| K4 | Open MIDI OUTPUT. |
| GLO / SELECT | Continue normal global page navigation. |

Make one instrument Discoverable, then Find and select it on the other. The ready
status is **MIDI READY**, distinct from Connecting and Searching. Pairing does
not change the clock source or note route. The connection survives ordinary page
navigation; radio mode and peer are volatile, with power-up Off. Saves and updates
turn radio Off for flash safety, requiring an explicit reconnect. A selected BLE
clock source is not proof that a peer is connected.

The screen names the actual state: RADIO OFF, DISCOVERABLE, FINDING UNITS, UNITS
FOUND, CONNECTING, MIDI READY, DISCONNECTED, DISCONNECTING or RADIO FAILED. The
footer exposes the corresponding SEL action. THIS UNIT shows this boot's address
suffix for matching against the peer selection. LIST CHANGED asks the player to
turn K2 and select again; OFF AFTER SAVE explains the intentional flash-safety
disconnect. The name/suffix are connection aids, not durable device names.

Compiling the new page without experimental radio support shows an unavailable
explanation and no working pair action. The existing normal 736r1 artifact has
not been replaced. The menu-enabled candidate passes the scoped host and live
checks below; this is not a public release qualification.

The current driver provides one peer connection. Bluetooth audio, wireless
Companion library transfers, three-or-more-unit groups and universal third-party
pairing are outside this implementation. No nonfunctional audio option should be
shown. Each unit produces its own audio through its normal speaker, headphone
output or PC USB audio path.

## Practical two-instrument setup

On Malachite, open GLO / BLUETOOTH MIDI, choose DISCOVERABLE with K1 and press
SEL. On Citrine, choose FIND UNIT with K1 and press SEL. Choose Malachite with
K2 or ALGORITHM, matching its four-hex suffix to THIS UNIT on Malachite, then
press SEL. Both screens must show MIDI READY. These are the same control handlers
exercised by the menu fixture; the owner still needs to assess physical operation
and readability during a performance.

For two instruments playing their own patterns in time, use K3 to open MIDI
CLOCK and K4 to open MIDI OUTPUT. Set:

| Setting | Citrine: timing source | Malachite: timing receiver |
|---|---|---|
| TEMPO | OWN BPM | BLE CLOCK |
| SEND CLOCK | ON | OFF |
| MIDI START | OFF | ON |
| SEND KNOBS | OFF | OFF |
| MIDI OUTPUT / SEND | OFF | OFF |
| HEAR FMER | ON | ON |

SEND OFF stops transmitted note events; it does not disable clock output.
Leaving both note routes Off avoids layering the source's notes over the
receiver's own patterns. Press PLAY on Citrine to start both local transports;
press it again to stop both. Radio discovery roles and clock authority are
independent, so the other unit can instead be the timing source.

For notes-only control, retain each instrument's intended clock source, leave
SEND CLOCK and SEND KNOBS Off, and choose KEYS or ARP/SEQ as the sender's SEND
route. Keep the receiver's SEND Off to avoid an unwanted second source. OWN BPM
on both is an example for independent timing, not a setting pairing applies
automatically. Use one clock authority if timing and notes are combined.

Save MIDI settings before connecting, or reconnect after a save. The radio is
session-only and starts Off after a power cycle. A saved BLE CLOCK selection
can therefore wait for a peer until reconnection; choose OWN BPM for independent
standalone playback. Neither navigating to another page nor selecting a note
route implicitly changes clock authority.

## Installed candidate and live results - 30 October 2026

Malachite and Citrine run the same menu-enabled r2 package SHA256
`3a4074b51cf2a660ec7d2efbbcee173dbc01aa2da145a8d6656cdc1ad8030d1c`, ELF
`037763a2620be4c1ddea659117ffa79b70c9bfbbc13e2a05ac1c8c9326c97a67`.
Each unit was selected by its verified physical USB location and interface hash.
Fresh full backups preceded installation. All 128 instruments, all 16 project
slots, the FX default, MIDI settings and working RAM matched each unit's own
baseline after installation. Startup integrity and canary checks pass on both;
these were warm update starts, not a cold-power qualification.

| Evidence | Observed result | Scope |
|---|---|---|
| Menu-driven peer fixture | 30 cases pass; no direct radio opcode35 commands; 150 panel packets per unit | GLO, K1, K2/ALGORITHM and SEL invoke the real panel handlers. Physical encoders and artist usability remain an owner test. |
| Both radio roles and musical directions | Generated sequence notes, actual PLAY/STOP handlers, sequence/arp clocking, disconnect/reconnect and independent USB note ownership pass | Two FMER units; no stock, PC or third-party compatibility claim. |
| Clock totals | 153/153, 157/157, 154/154 and 155/155 sent/received | Total-count agreement; not musical jitter or phase accuracy. Sampled estimates range 115.57-120.89 BPM around the 120 BPM source. |
| Brief six-VA/all-FX work | 2,043 / 2,031 / 2,026 / 2,023 us peaks | All pass the unchanged 2,177 us reserve gate. The earlier long mixed4T deficit is still open. |
| Receiver USB PCM | 18.0187 seconds; generated BLE notes and clock-driven local sequence are both audible in recorded PCM, with no clipped samples or new gated faults | Verified Malachite endpoint via exclusive alternate/start counter changes; two-channel final mono mix, not wireless audio, stems or speaker qualification. |
| PCM render peaks | Malachite 684 us; Citrine 815 us | Simple sine fixture, not heavy-load reserve qualification. |
| Cleanup and preservation | Both test fixtures restore original RAM/MIDI, retain saved catalogs and disable radios | A subsequent, separate handback intentionally reconnects the pair. |

The menu fixture records RX-error increases of 49 on Malachite and 33 on Citrine,
without the gated queue/drop/transaction failures. Do not describe this as zero
RF errors. PCM master gain was 417-418 on Malachite and 821 on Citrine; no master
gain command was issued and exact constant gain is not claimed. The earlier
large, unexplained long-soak gain change remains unresolved.

The final handback leaves Citrine in 4T as clock source and Malachite in 6V as
clock receiver, stopped and connected on BLUETOOTH MIDI. Their sounds, projects,
patterns and musical working states remain unchanged. Only the temporary MIDI
profiles use the clock-only settings above; no settings save was performed.
The owner can resume manual playing. Turning power off loses the connection.

Full offline testing passes 1,207 Python tests (21 expected skips) and 40 CTest
suites, including the 23-case Companion HTTP suite. The later Help wording/map
refinement passes all 12 affected tests and the generated-source consistency
check. The offline results do not qualify target radio performance by themselves.

The sanitized receipt is
[bluetooth-menu-736-20261030.json](../../evidence/bluetooth-menu-736-20261030.json).
Private reports are under `artifacts/development-736-ble-ui/peer-menu-r2/`,
`menu-pcm-r2/` and `handback-r2/`; full offline summary is
`artifacts/runs/20261030T203234.779980Z-test-4c96d484/summary.json`.
No normal/public package was replaced, no portable application was repackaged
and no remote publication occurred in this pass.

Outstanding gates remain the heavier mixed4T CPU reserve deficit, the earlier
gain anomaly, physical-control/artist acceptance, musical jitter, actual cold
starts, range, current/temperature and battery runtime. Bluetooth audio,
three-or-more-unit groups, persistent bonding, PC GATT reliability and general
third-party interoperability are not supplied by this two-unit milestone.

## Evidence boundaries

The earlier `pair_ble_bench.py` uses explicit diagnostic radio actions to enable
the radio, scan and connect to a row guarded by its address and address kind. Its
18 passing cases establish scoped peer MIDI behavior. They do not establish that
the corresponding action is reachable with the physical controls.

The new regression must drive the same panel event handler as the hardware:
GLO button, encoder movement and SEL button. Read-only radio diagnostics can
verify the resulting connection, but the test must not use a direct radio
connect command to substitute for a missing or failed menu action. A virtual
panel test establishes firmware event routing; it does not independently qualify
physical encoder wiring, screen appearance or the musician's ease of use.

Radio addresses may change on reboot. Keep a selected peer's complete address
and address kind stable through connection admission; do not reinterpret a stale
row index after a scan reorders. A displayed name or USB port is not a permanent
physical-unit identity. Do not retain unrelated devices' raw scan records in
shareable evidence.

## Qualification plan

| Check | Method and expected behavior |
|---|---|
| Fresh state preservation | Explicitly identify each USB location/interface; record the installed image and radio startup state; back up full native RAM, MIDI settings, both instrument banks and projects before the update. |
| Honest normal build | Normal radio-disabled firmware must not present a working pairing action. Explain unavailable Bluetooth and retain the existing wired MIDI paths. |
| Discovery | Drive Make discoverable on one unit and Find unit on the other through panel events. Find only the intended peer for connection; show empty/searching/timeout states without blocking audio or menu navigation. |
| Selection | Select an observed peer, retain address plus address kind, and connect through SEL. A vanished/reordered peer must not silently become another target. |
| Connection result | Both units show the true connected state. Navigating to HOME, ARP, FX or SEQ does not stop an active session. |
| Notes in either direction | Send generated sequence notes in both directions, then keys; verify receiver note activity and no automatic MIDI echo. Connection initiator and musical sender are independent. |
| Clock and transport | Exactly one timing master; receiver follows BLE clock, Start and Stop. Verify local receiver sequences and arp advance. Separately verify notes-only routing does not change clock authority. |
| Role reversal | Repeat connection with the other unit initiating, and reverse the musical master independently. A radio role must not hard-wire clock authority. |
| Disconnect ownership | Disconnect via the menu while BLE and USB own the same pitch. Release BLE-owned notes and preserve the independent USB owner; mark the session disconnected. |
| Reconnect | Explicitly reconnect the intended peer without stale connected indicators or duplicate notes. Explain whether a session restarts automatically; do not silently claim saved pairing. |
| Menu/flash interactions | Saving/updating behavior must match its documented radio-off policy. It must not leave a false Connected state or silently resume a retired connection. |
| Loaded audio | Use unchanged 2,177 us reserve and 2,902 us deadline; capture PCM and audio/USB/radio counters with the link active. Keep the existing mixed-four-track reserve failure visible. |
| Cleanup | Restore each unit's native RAM and MIDI settings, stop transport, disable the radio and compare every saved instrument/project plus settings to its own baseline. |

Use the existing bounded peer fixture's musical assertions where appropriate,
but record a new script identity, firmware identity and artifact path for this
UI pass. Preserve failures and report functional, CPU reserve, audio capture,
musical timing and data-preservation outcomes separately.

Cold power-up, battery draw, temperature, range and musical clock jitter remain
separate qualification tasks. A warm software reboot can retain PMU state, so it
cannot stand in for an actual cold power cycle. Do not request an unattended
physical action or infer its success. PC Bluetooth remains independently
unreliable on the current host; a successful two-FMER link is not a PC
compatibility result.

## Documentation audit

The editable Help sources are `docs/help/topics.json` and
`docs/help/panel.json`; generated pages are under `host/help/`. Update the
connection, MIDI and limitations topics after the final control contract is
implemented, and add a dedicated Bluetooth procedure with exact menu labels.
Replace the obsolete claim that this work still depends on vendor radio-stack
integration: the current experiment builds from the reviewed source subset.
Keep a clear distinction between the normal radio-disabled build and the
experimental menu-enabled build. No Bluetooth audio claim is justified.

The main engineering history and earlier measurements remain in
[BLUETOOTH_736.md](BLUETOOTH_736.md); this shorter document records the menu work
and its new acceptance evidence without rewriting that history.

## Offline Help and visual verification

The current source generates 32 illustrated handbook topics, 46 physical-control
diagrams, 198 parameter definitions and 37 feature/workflow sheets. The dedicated
[Bluetooth procedure](../../host/help/bluetooth.htm) includes six exact
240-by-240 renderer states: unavailable, off, discoverable, a discovered peer,
the initiating unit ready and the discoverable unit ready. The latter explicitly
says MIDI BOTH WAYS rather than continuing to ask the player to find it on the
other instrument. Existing global-page captions were recaptured with the new
eleven-page traversal; the screenshots do not infer physical screen acceptance.

Final captures are under
`artifacts/development-736-ble-ui/help/captures-final/` (145 PPM files). They come
from `fm1_ui_tests` and `fmer_feature_capture`, built against the current renderer;
no hardware, third-party page asset or invented screen image is used. The UI
fixture passes its exact DMA/raster checks and retains the reviewed capture hash
`bfb960842aae8852`. Both ready-state images and the unavailable-state image were
visually reviewed. The unavailable text measures 204 pixels within its 224-pixel
content width; its full text is NOT IN THIS BUILD.

The initial complete Help/product/source-license selection passed 29 tests.
After the final peripheral-ready/error-wording refinement, all 12 affected
Help/link/illustration/source-license tests pass again, and
`python tools/build_companion_help.py --check` confirms generated bytes match
their sources. These are offline results, not Bluetooth radio, physical control,
timing or audible-output qualification. Exact commands, hashes and counts are
recorded in `artifacts/development-736-ble-ui/help/report.json`.
