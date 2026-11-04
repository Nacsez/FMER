from pathlib import Path
import tempfile
import unittest

from tools import build_fm1_candidate as build


class Fm1BuildTests(unittest.TestCase):
    def test_709_build_includes_factory_presets_and_native_state_provenance(self):
        self.assertEqual(build.WIRE_IDENTITY, "FM-1_736")
        sources = build.local_source_files()
        headers = build.local_header_files()
        self.assertIn(build.ROOT / "core/factory_presets.cpp", sources)
        self.assertIn(build.ROOT / "core/factory_presets.hpp", headers)
        self.assertIn(build.ROOT / "firmware/fm1/native_state.h", headers)
        self.assertIn(build.ROOT / "firmware/fm1/preset_store.h", headers)
        self.assertIn(build.ROOT / "firmware/fm1/onboard_store.h", headers)
        self.assertIn(build.ROOT / "firmware/fm1/memory_layout.h", headers)
        self.assertIn(build.ROOT / "third_party/msfa/src/sin.h", headers)
        self.assertIn(build.ROOT / "third_party/msfa/src/fm_op_kernel.h", headers)
        self.assertEqual(len(sources), len(set(sources)))
        self.assertEqual(len(headers), len(set(headers)))
        self.assertTrue(all(path.is_file() for path in sources + headers))

    def test_hot_dsp_uses_speed_optimization_without_fast_math(self):
        for name in ("core/synth.cpp", "core/effects.cpp", "core/performance.cpp", "firmware/fm1/dsp_adapter.cpp", "third_party/msfa/src/fm_core.cc"):
            self.assertEqual(build.optimization_for_source(name), "-O2")
        for name in ("firmware/fm1/board.c", "core/patch.cpp", "firmware/crt0.S"):
            self.assertEqual(build.optimization_for_source(name), "-Oz")

    def test_rf_script_remains_data_and_renderer_stays_inside_guarded_code(self):
        sections=[dict(name='.data',address=0x1c08000,size=7900,load_address=0x02050000),
                  dict(name='.ram_text',address=0x1c00000,size=24000,load_address=0x02044000)]
        render='_ZN4fmer5Synth4Impl6renderEPS1_PfmS3_hh'
        symbols={'ble_rf_prog':(0x1c08000,5795),render:(0x1c04000,4096)}
        result=build.validate_hot_placements(sections,symbols)
        self.assertEqual(result['rf_script']['section'],'.data')
        self.assertEqual(result['synth_render']['section'],'.ram_text')
        for bad in ({'ble_rf_prog':(0x1c04000,5795)}, {'ble_rf_prog':(0x1c08000,5796)},
                    {render:(0x1c08000,4096)}, {render:(0x1c05b00,4096)}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                build.validate_hot_placements(sections,bad)
        sections[0]['load_address']=None
        with self.assertRaises(ValueError):build.validate_hot_placements(sections,symbols)

    def test_rf_interpreter_data_bytes_match_the_pinned_original(self):
        import hashlib,re
        root=build.ROOT/'third_party/ble_own/chip'
        payloads=[]
        for filename in ('ble_rf_tables.h','ble_rf_tables_v15.h'):
            source=(root/filename).read_text(encoding='utf8')
            array=source.split('ble_rf_prog[5795] = {',1)[1].split('};',1)[0]
            payloads.append(bytes(int(v,16) for v in re.findall(r'0x([0-9a-fA-F]+)',array)))
        self.assertEqual(payloads[0],payloads[1])
        self.assertEqual(len(payloads[0]),5795)
        self.assertEqual(hashlib.sha256(payloads[0]).hexdigest(),
                         'df0b4e689e0e4f46a6cd88b1f75e4749566e736839405bb28faca54b7eea7238')

    def test_regions_accept_expected_xip_ram_and_pool(self):
        build.validate_regions([
            {"name": ".text", "address": build.XIP[0], "size": 1024, "load_address": build.XIP[0]},
            {"name": ".data", "address": 0x1C08000, "size": 32, "load_address": build.XIP[0] + 1024},
            {"name": ".pool", "address": 0x1C20000, "size": 288 * 1024}], build.XIP[0])

    def test_pool_cannot_cross_stack_guard(self):
        with self.assertRaises(ValueError):
            build.validate_regions([{"name": ".pool", "address": 0x1C20000, "size": 0x54001}], build.XIP[0])

    def test_workspace_fits_between_fixed_arena_and_stack_guard(self):
        build.validate_regions([
            {"name": ".pool", "address": 0x1C20000, "size": 288 * 1024},
            {"name": ".workspace", "address": 0x1C68000, "size": 48 * 1024}], build.XIP[0])

    def test_arena_and_workspace_cannot_borrow_each_others_or_stack_memory(self):
        for section in [
            {"name": ".pool", "address": 0x1C20000, "size": 288 * 1024 + 16},
            {"name": ".workspace", "address": 0x1C67FF0, "size": 32},
            {"name": ".workspace", "address": 0x1C68000, "size": 48 * 1024 + 16}]:
            with self.subTest(section=section), self.assertRaises(ValueError):
                build.validate_regions([section], build.XIP[0])

    def test_noinit_cannot_reach_boot_identity_and_vector_area(self):
        with self.assertRaises(ValueError):
            build.validate_regions([{"name": ".noinit", "address": 0x1C7C000, "size": 0x3D51}], build.XIP[0])

    def test_overlap_unexpected_section_and_wrong_entry_refused(self):
        for sections, entry in [
            ([{"name": ".bss", "address": 0x1C08000, "size": 64},
              {"name": ".data", "address": 0x1C08020, "size": 64}], build.XIP[0]),
            ([{"name": ".init_array", "address": build.XIP[0], "size": 4}], build.XIP[0]),
            ([], build.XIP[0] + 4)]:
            with self.assertRaises(ValueError):
                build.validate_regions(sections, entry)

    def test_ram_payload_requires_xip_load_address(self):
        with self.assertRaises(ValueError):
            build.validate_regions([{"name": ".data", "address": 0x1C08000, "size": 32,
                                     "load_address": 0x1C08000}], build.XIP[0])

    def test_load_overlap_and_misalignment_refused(self):
        for load in [build.XIP[0] + 16, build.XIP[0] + 33]:
            with self.assertRaises(ValueError):
                build.validate_regions([
                    {"name": ".text", "address": build.XIP[0], "size": 32, "load_address": build.XIP[0]},
                    {"name": ".data", "address": 0x1C08000, "size": 16, "load_address": load}], build.XIP[0])

    def test_usb_descriptor_length_is_byte_count_and_round_trips(self):
        values = [int(value) for value in build.usb_descriptor("FMER Test01").strip("{}").split(", ")]
        self.assertEqual(values[:2], [24, 3])
        self.assertEqual(bytes(values[2:]).decode("utf-16-le"), "FMER Test01")
        with self.assertRaises(ValueError):
            build.usb_descriptor("A" * 127)

    def test_usb_patch_preserves_unrelated_code_and_loader_descriptor(self):
        path=build.FELUCCA/'firmware/src/usb.c'
        source=path.read_bytes();original=source.decode()
        changed=build.brand_usb(source).decode()
        self.assertTrue(changed.startswith(original[:original.index('#include')]))
        loader=original.split('#ifdef FELUCCA_LOADER',1)[1].split('#else',1)[0]
        self.assertIn(loader,changed)
        self.assertEqual(path.read_bytes(),source,"upstream source is never modified in place")
        self.assertIn(build.usb_descriptor("FMER"), changed)
        self.assertIn(build.usb_descriptor("FMER Test01"), changed)
        self.assertIn('cin == 3u && st == 0xF2u',changed)
        self.assertIn('st == 0xFEu || st == 0xFFu',changed)

    def test_unpinned_usb_and_upstream_metadata_refused(self):
        with self.assertRaises(ValueError):
            build.brand_usb(b"altered")
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "tree.json").write_text("{}")
            with self.assertRaises(ValueError):
                build.verify_upstream(root / "source")

    def test_existing_output_preserves_evidence(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "report.json").write_text("previous evidence")
            with self.assertRaises(FileExistsError):
                build.build_candidate(root, root, root, root)
            self.assertEqual((root / "report.json").read_text(), "previous evidence")

    def test_non_target_and_truncated_elf_refused(self):
        for data in [b"", b"MZ" + bytes(100), b"\x7fELF\x01\x01\x01" + bytes(45)]:
            with self.assertRaises(ValueError):
                build.inspect_elf(data)


if __name__ == "__main__":
    unittest.main()
