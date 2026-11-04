"""Draft asset integrity with isolated synthetic archives; no network/hardware."""
import io
import json
from pathlib import Path
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch
import uuid
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
import stage_release_736 as stage
import companion_shelf as shelf
from tests.test_companion import fixture


def packed(files, metadata=None, *, root='bundle/', manifest='manifest.json'):
    data = io.BytesIO()
    metadata = dict(metadata or {}, files={n:stage.digest(v) for n,v in files.items()})
    with zipfile.ZipFile(data, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name, raw in files.items(): archive.writestr(root+name, raw)
        archive.writestr(root+manifest, json.dumps(metadata))
    return data.getvalue()


class ArchiveTests(unittest.TestCase):
    def test_changed_extra_duplicate_and_unsafe_entries_are_rejected(self):
        original = packed({'a':b'one'})
        for name, raw in (('bundle/a', b'two'), ('bundle/extra', b'x'), ('bundle/../secret', b'x'), ('bundle/C:/secret', b'x'), ('bundle/dir\\secret', b'x')):
            with self.subTest(name=name):
                data = io.BytesIO(original)
                with zipfile.ZipFile(data, 'a') as archive: archive.writestr(name, raw)
                with zipfile.ZipFile(io.BytesIO(data.getvalue())) as archive, self.assertRaises(ValueError):
                    stage.CheckedArchive(archive)
        data = io.BytesIO()
        with zipfile.ZipFile(data, 'w') as archive:
            link = zipfile.ZipInfo('bundle/a'); link.create_system = 3; link.external_attr = (stat.S_IFLNK | 0o777) << 16
            archive.writestr(link, 'target')
        with zipfile.ZipFile(io.BytesIO(data.getvalue())) as archive, self.assertRaisesRegex(ValueError, 'Unsafe'):
            stage.CheckedArchive(archive)

    def test_valid_archive_closure_is_read_without_extracting(self):
        with zipfile.ZipFile(io.BytesIO(packed({'folder/a':b'one'}))) as archive:
            checked = stage.CheckedArchive(archive)
            self.assertEqual(checked.read('folder/a'), b'one')


class StageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        source = {'firmware/fm1/ui.h':b'ui', 'firmware/fm1/panel_model.h':b'model', 'tools/feature_capture.cpp':b'capture',
            'tools/build_screen_sheet.py':b'atlas builder', 'host/companion_app.html':b'app',
            'LICENSE':b'license fixture', 'LICENSING.md':b'component terms', 'NOTICE':b'attribution', 'FMER SPLASH.png':b'art',
            'docs/release/INSTALLATION_736.md':b'# Install736', 'docs/release/RELEASE_NOTES_736.md':b'# Release736',
            'docs/release/ARTWORK.md':b'# Owner artwork', 'docs/release/MARKETING_COPY_736.md':b'# Release copy', 'host/help/a.png':b'pixels', 'host/help/a.svg':b'<svg/>'}
        inputs = {n:stage.digest(source[n]) for n in ('firmware/fm1/ui.h','firmware/fm1/panel_model.h','tools/feature_capture.cpp')}
        guide = dict(firmware='FM-1_736', inputs=inputs, source_images={'a.png':stage.digest(b'pixels')},
                     features=[dict(file='a.svg', title='A', summary='Exact screenshot')])
        source['docs/help/feature-plates.json'] = json.dumps(guide).encode()
        self.source_files = source
        self.source = self.write('source.zip', packed(source, dict(firmware=736), root='', manifest='SOURCE_MANIFEST.json'))
        embedded = io.BytesIO()
        with zipfile.ZipFile(embedded, 'w') as archive:
            for name, raw in source.items(): archive.writestr(name, raw)
        stamp = '2026-11-03T00:00:00+00:00'
        items = [dict(id=str(uuid.uuid4()), kind='instrument', title='Sound', collection='Defaults', tags=[], notes='', favorite=False,
            entry=fixture(), dependencies={}, created=stamp, updated=stamp, trashed=False) for _ in range(64)]
        defaults = shelf.envelope(dict(format=shelf.FORMAT, version=1, capacity=shelf.CAPACITY, revision=0, slots=items, undo_slots=None))
        self.firmware = b'firmware fixture'
        self.app = self.write('app.zip', packed({'Corresponding Source.zip':embedded.getvalue(),
            'host/companion_app.html':source['host/companion_app.html'], 'firmware/releases/fmer736-r2.fwsc':self.firmware,
            'Libraries/FMER Default Library.json':json.dumps(defaults).encode()}, dict(product='FMER Companion 736',companion_revision=2,channel='release')))
        self.proof = self.write('proof.json', json.dumps(dict(status='passed', zip_sha256=stage.base.sha(self.app))).encode())
        self.atlas_files = {f'FMER 736 Screen Sheet.{ext}':ext.encode() for ext in ('png','pdf','svg')}
        self.atlas_files['Screens/home.png'] = b'home'
        self.atlas_meta = dict(build=736, edition='release', sources=inputs, browser_errors=[], overflow=[])
        self.atlas = self.write('atlas.zip', packed(self.atlas_files, self.atlas_meta))
        self.media = self.write('media.zip', packed({'SVG/a.svg':b'<svg/>','PNG/a.png':b'png',
            'FMER 736 Visual Guide.pdf':b'guide', 'FMER 736 Shortcuts.pdf':b'shortcuts'}, dict(guide, browser_errors=[], layout_errors=[])))
        self.record = dict(product='FM-1_736', filename='fmer736-r2.fwsc', package_sha256=stage.digest(self.firmware))

    def write(self, name, raw):
        path = self.root/name; path.write_bytes(raw); return path

    def run_stage(self, out):
        with patch.object(stage.base, 'verify_companion', return_value=self.record) as verify:
            result = stage.stage(out, self.app, self.source, self.proof, 'profile736r2', self.atlas, self.media, 2)
            verify.assert_called_once_with(self.app, self.proof, 'profile736r2')
            return result

    def test_qualified_inputs_stage_exact_firmware_and_draft_metadata(self):
        out = self.root/'assets'; result = self.run_stage(out)
        self.assertEqual((out/'fmer736-r2.fwsc').read_bytes(), self.firmware)
        manifest = json.loads((out/'release-manifest.json').read_text())
        self.assertTrue(manifest['draft']); self.assertFalse(manifest['prerelease'])
        self.assertFalse(manifest['publication_authorized']); self.assertEqual(manifest['tag'], 'build-736-r2')
        self.assertEqual(manifest['inputs']['deployment_rehearsal']['sha256'], stage.base.sha(self.proof))
        self.assertFalse(result['network_access']); self.assertFalse(result['hardware_access'])
        sums = dict(line.split('  ',1)[::-1] for line in (out/'SHA256SUMS.txt').read_text().splitlines())
        for name, expected in sums.items(): self.assertEqual(stage.base.sha(out/name), expected)
        with zipfile.ZipFile(out/'FMER-736-Press-Pack.zip') as archive:
            self.assertEqual(archive.read('FMER-736-Press-Pack/LICENSE'), b'license fixture')
            self.assertEqual(archive.read('FMER-736-Press-Pack/Screens/home.png'), b'home')
        before = (out/'release-manifest.json').read_bytes()
        with self.assertRaises(FileExistsError): self.run_stage(out)
        self.assertEqual((out/'release-manifest.json').read_bytes(), before)

    def test_stale_renderer_media_fails_before_output_creation(self):
        stale = dict(self.atlas_meta, sources=dict(self.atlas_meta['sources']))
        stale['sources']['firmware/fm1/ui.h'] = stage.digest(b'old')
        self.atlas.write_bytes(packed(self.atlas_files, stale))
        out = self.root/'assets'
        with self.assertRaisesRegex(ValueError, 'Media/source input mismatch'): self.run_stage(out)
        self.assertFalse(out.exists())

    def test_source_runtime_mismatch_fails_before_output_creation(self):
        changed = dict(self.source_files, **{'host/companion_app.html':b'new app'})
        self.source.write_bytes(packed(changed, dict(firmware=736), root='', manifest='SOURCE_MANIFEST.json'))
        out = self.root/'assets'
        with self.assertRaisesRegex(ValueError, 'corresponding source differs'): self.run_stage(out)
        self.assertFalse(out.exists())

    def test_old_build_and_failed_layout_cannot_be_staged(self):
        self.atlas.write_bytes(packed(self.atlas_files, dict(self.atlas_meta, build=735)))
        with self.assertRaisesRegex(ValueError, 'Media build'): self.run_stage(self.root/'old')
        self.atlas.write_bytes(packed(self.atlas_files, dict(self.atlas_meta, overflow=['caption outside canvas'])))
        with self.assertRaisesRegex(ValueError, 'layout validation'): self.run_stage(self.root/'overflow')
        self.assertFalse((self.root/'old').exists()); self.assertFalse((self.root/'overflow').exists())

    def test_development_labeled_media_cannot_be_promoted(self):
        self.atlas.write_bytes(packed(self.atlas_files, dict(self.atlas_meta, edition='development')))
        with self.assertRaisesRegex(ValueError, 'release labels'): self.run_stage(self.root/'assets')
        self.assertFalse((self.root/'assets').exists())

    def test_nonrelease_companion_cannot_be_promoted(self):
        with zipfile.ZipFile(self.app) as archive:
            checked=stage.CheckedArchive(archive)
            files={name:checked.read(name) for name in checked.files}
        self.app.write_bytes(packed(files,dict(product='FMER Companion 736',companion_revision=2,channel='local-next-release')))
        with self.assertRaisesRegex(ValueError,'product/channel'):self.run_stage(self.root/'assets')
        self.assertFalse((self.root/'assets').exists())


if __name__ == '__main__': unittest.main()
