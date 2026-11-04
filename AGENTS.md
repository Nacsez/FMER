# FMER public-source agent instructions

Read README.md, CONTRIBUTING.md, LICENSING.md, docs/SOURCE_BUILD.md,
docs/DESIGN.md and the relevant directory AGENTS.md before editing.

The owner directs the project. Users report issues and optional reviewed
diagnostic summaries; they should not create unsolicited pull requests. Code
contributions need explicit maintainer approval. Do not publish, push, upload
logs, or access/flash hardware unless the user authorizes that action.

Preserve attribution, per-file licenses and dependency pins. Original FMER code,
Companion and original defaults are GPL-3.0-only. Do not relicense vendor assets,
imported patches or artwork implicitly. Never commit device dumps, private musical
libraries, credentials, AppData or personal recordings.

Use CADER's palette and value model in docs/DESIGN.md. Prefer visual, musical
controls and exact values. Keep firmware screens and Companion documentation in
sync. Capture diagrams with the real renderer, not invented device screens.

Keep the musical core portable. No allocation, logging I/O, blocking locks,
filesystem or flash operations in audio processing. Use bounded queues and
explicit note ownership. Maintain diagnostic counters and format logs outside
the real-time path. Never present unsupported placeholder behavior as working.

Follow docs/SOURCE_BUILD.md for this reduced source tree. The historical private
workspace's research corpus, device evidence and toolchain acquisition are not
part of this snapshot. Some workspace-wide audit tests require that private
context; do not fabricate it or disable device compatibility checks to pass.
Run host CTest and the source-snapshot tests before hardware consideration.

Use isolated libraries in tests. Record exact build inputs, outcomes, failures
and skips. Host tests do not qualify audio, electrical behavior or a physical
transport. Unknown hardware layouts remain blocked. Protect the boot/identity/
calibration regions and saved musical data in every installer modification.

734-r2 target builds default to the included licensed source runtime. Keep its
per-file provenance and notices, and the public configuration-data provenance.
The compiler is external; do not link or distribute unreviewed vendor archives.
Do not promote vendor-reference builds or weaken installer preservation guards.
Read docs/release/RUNTIME_REVIEW_734.md.

Current source milestone is firmware736 / Companion736 revision2. Read
RELEASE_NOTES_736.md and INSTALLATION_736.md under docs/release. Preserve old
published artifacts. Prepare new assets from the exact reviewed source,
firmware, Help, libraries and portable-package rehearsal; never imply that a
source update publishes or qualifies a release.

Custom FWSC acceptance requires the reviewed updater and protected memory
layout. Format recognition is not proof that an alternative application works.
Original V16 uses a different storage layout: the old935 staging record overlaps
its sequence area. Reject that route before any upload; do not weaken this guard
or claim universal recovery. Keep OEM V15 provenance and separate notices;
V16 patch redistribution rights remain unresolved.

Two-FMER Bluetooth MIDI has a dedicated menu and measured peer tests. Do not
extend that evidence to Bluetooth audio, three-unit groups, every PC or other
firmware. The release target passes the defined menu, mixed-load, USB capture
and physical-cold saved-state checks. Read docs/release/QUALIFICATION_736_R2.md
for exact limits, source pins and retained earlier failures. Do not generalize
one workload, relax the unchanged CPU reserve gate or hide nonzero RX/gain
observations. Radio power/endurance and clock-jitter limits remain open.

V16 migration uses the qualified exact target/source profile and explicit new-FMER
storage confirmation. Its qualification combines the physical V16 migration,
ordinary firmware updates, exact final-writer simulation and final hardware checks;
it is not a direct physical V16-to-final-image write or universal brick-repair claim.
Preserve that distinction and all backup, restart and read-only verification guards.
