# SPDX-License-Identifier: GPL-3.0-only
"""Reviewed, non-staging ROM entry for the pinned official Original V16.

This is a diagnostic prerequisite, not an installer or a firmware-write permit.
The caller must bind the session to one freshly verified physical instrument.
Source qualification and a checksum-valid identity are distinct checks: the
normal V16 protocol does not attest the installed application's complete hash.
No device, file, DLL, or network access occurs on import.
"""
from __future__ import annotations

import hashlib

import fm1_flash_transport as transport
import fm1_package as package

IDENTITY = "FM-1_016"
SOURCE_SHA256 = "d017fb65e70aca97ee29d944470c3515a74581df5c0576bf70de917c7b2b61d5"
SOURCE_BYTES = 718196
FLASH_SHA256 = "078d427cf60f2ff34a7a1f517d4caccd69e22f89b437c7a33c99c15013e261e6"
ROM_KEY = bytes.fromhex("f0 22 24 35 7d f7")

# Facts from an offline disassembly of this exact publisher image. Offsets are
# relative to the decoded application beginning at physical flash 0x4000.
# The reset path sets retained RAM to usb_update_mode, then the PMU reset bit;
# there is no updater record or flash operation on this branch. See the dated
# research record for instruction addresses and evidence limitations.
PROOF_WINDOWS = (
    ("dispatch", 0x25E2C, 0x25E52, "c2f73e4af68813f4bc8380372a5bfc657a7ac508875c137fb3f6eee98e3049e4"),
    ("branch", 0x25F76, 0x25F7E, "3c1ab7237c14681b7ec7fa77c4bea58d3ca0063894b53ba636b635124d84852d"),
    ("ram_copy", 0x1D2, 0x1E4, "70bb54f0a6d158ffce5dc521e4407472a44cd8989f5e34733244cf7b1bd7ce89"),
    ("rom_bridge", 0x7F92C, 0x7F938, "4231e006e4148afac974c00614a3aa2f2cf5f161e1ee33588b999c183ccc3d59"),
    ("boot_reset", 0x1A76E, 0x1A790, "5cf03d792937aba8fb1a1bb38935eec8ac0caa6d87780b022b78dfe761309fd0"),
    ("irq_disable", 0x7DEB6, 0x7DECE, "d0bc3830219c2e86c0fa44219f6f753bce08ac35e2dc872c40fec9afa8c1e3a8"),
    ("reset_register", 0x7DFAE, 0x7DFD6, "901cbd808affe979ae15046bbb169b5d0909fe10cf8bbccc89ed5c3e9de38e09"),
)


def qualify_source(raw: bytes) -> dict:
    """Validate owner-supplied publisher bytes; never redistribute the bytes."""
    if len(raw) != SOURCE_BYTES or hashlib.sha256(raw).hexdigest() != SOURCE_SHA256:
        raise transport.UpdateError("V16 diagnostic entry requires the reviewed official V16 package")
    logical = b"".join(raw[i * 48:i * 48 + 47] for i in range(20)) + raw[960:]
    flash = logical[1024:1024 + 0xA9000]
    if hashlib.sha256(flash).hexdigest() != FLASH_SHA256:
        raise transport.UpdateError("Reviewed V16 flash container differs")
    app = bytearray(flash[0x4000:])
    package.sfc(app, 0, len(app), 0, package.KEY)
    for name, begin, end, expected in PROOF_WINDOWS:
        if hashlib.sha256(app[begin:end]).hexdigest() != expected:
            raise transport.UpdateError(f"Reviewed V16 ROM-entry proof differs: {name}")
    if app[0x401C0:0x401C6] != ROM_KEY or app[0x479A5:0x479B5] != b"usb_update_mode\0":
        raise transport.UpdateError("Reviewed V16 ROM-entry key or RAM marker differs")
    return dict(source_sha256=SOURCE_SHA256, source_bytes=SOURCE_BYTES,
                evidence="exact publisher binary static analysis", flash_writes=False,
                updater_staged=False, installed_code_hash_attested=False)


def enter(session, journal, raw_official_package: bytes) -> dict:
    """Send the reviewed soft key once; ROM enumeration/readback is separate.

    No retry or old935 fallback. Journal.record must be durable before sending.
    Leaving ROM may require a physical power cycle; callers must explain this.
    """
    proof = qualify_source(raw_official_package)
    return _enter(session,journal,proof)


def enter_reviewed(session,journal) -> dict:
    """Product entry using the recorded proof, without bundling stock bytes.

    This authorizes only the documented reset request. The resulting full ROM
    must independently pass source/profile attestation before any write plan.
    A checksum-valid MIDI identity is not an installed-code hash attestation.
    """
    proof=dict(source_sha256=SOURCE_SHA256,source_bytes=SOURCE_BYTES,
               evidence='recorded static proof and exact-unit ROM-entry observation',
               flash_writes=False,updater_staged=False,installed_code_hash_attested=False)
    return _enter(session,journal,proof)


def _enter(session,journal,proof):
    if session.identify() != IDENTITY:
        raise transport.UpdateError("V16 diagnostic ROM entry requires exact checksum-valid FM-1_016")
    journal.record("v16_rom_entry_intent", **proof, reset_requested=True,
                   expected_usb_vid=0x4C4A, expected_usb_pid=0x8057,
                   physical_restart_may_be_required=True)
    session._send(ROM_KEY, "reviewed_stock_v16_nonstaging_rom_entry")
    result = dict(command_sent=True, rom_verified=False, flash_writes=False,
                  update_loader_staged=False, source_sha256=SOURCE_SHA256)
    journal.record("v16_rom_entry_sent", **result)
    return result


def main(argv=None):
    """Private bench CLI: exact physical targeting is mandatory."""
    import argparse
    import json
    from pathlib import Path
    import hardware_bridge as bridge
    import unit_endpoints as endpoints

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--official-package", type=Path, required=True)
    parser.add_argument("--unit-label", required=True)
    parser.add_argument("--location", required=True)
    parser.add_argument("--interface-sha256", required=True)
    parser.add_argument("--journal", type=Path, required=True)
    args = parser.parse_args(argv)
    raw = args.official_package.read_bytes()
    qualify_source(raw)  # fail offline before opening any device
    journal = transport.Journal(args.journal)
    session = None
    result = {}
    outcome = 1
    try:
        api = bridge.WinMM()
        rows = endpoints.filter_location(endpoints.annotate(api, api.enumerate()), args.location)
        if any(len(rows[group]) != 1 for group in ("inputs", "outputs")):
            raise transport.UpdateError("Exactly one MIDI input/output pair at the verified location is required")
        selected = (rows["inputs"][0], rows["outputs"][0])
        if any(row.get("interface_sha256") != args.interface_sha256 for row in selected):
            raise transport.UpdateError("Physical MIDI interface differs; identify the unit again")
        journal.record("v16_rom_entry_start", unit_label=args.unit_label,
                       interface_sha256=args.interface_sha256, location=args.location,
                       source_sha256=SOURCE_SHA256)
        session = transport.MidiSession(api, selected, journal)
        session.__enter__()
        result = enter(session, journal, raw)
        outcome = 0
    except Exception as error:
        result = dict(status="failed", error=f"{type(error).__name__}: {error}")
        journal.record("v16_rom_entry_failed", **result)
    finally:
        try:
            if session is not None:
                errors = session.close()
                if errors:
                    journal.record("cleanup_errors", errors=errors)
                    result["cleanup_errors"] = errors
                    outcome = 1
        finally:
            journal.close()
    print(json.dumps(dict(result, journal=str(args.journal))))
    return outcome


if __name__ == "__main__":
    raise SystemExit(main())
