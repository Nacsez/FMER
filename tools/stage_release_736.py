"""Prepare a verified FMER736 draft asset set. No network or device access.

Every input is explicit. Existing directories and published asset sets are never
replaced. The portable rehearsal, source, firmware, screen atlas and visual kit
must describe the same frozen source before any release files are written.
"""
# SPDX-License-Identifier: GPL-3.0-only
from __future__ import annotations
import argparse
from contextlib import ExitStack
import hashlib
import html
import io
import json
from pathlib import Path, PurePosixPath
import shutil
import stat
import zipfile

import stage_github_release as base
from export_release_media import prose_html

R = Path(__file__).resolve().parents[1]
BUILD = 736


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class CheckedArchive:
    """Strict manifest closure; no archive extraction or path traversal."""
    def __init__(self, archive, *, rooted=True, manifest='manifest.json'):
        self.zip = archive
        infos = archive.infolist()
        names = [i.filename for i in infos]
        if len(names) != len(set(names)):
            raise ValueError('Duplicate archive entry')
        for info in infos:
            name = info.filename
            parts = PurePosixPath(name).parts
            if (not name or '\\' in name or name.startswith('/') or '..' in parts
                    or any(':' in part for part in parts) or stat.S_ISLNK(info.external_attr >> 16)):
                raise ValueError('Unsafe archive path: '+name)
        if rooted:
            roots = {n.split('/')[0] for n in names}
            if len(roots) != 1:
                raise ValueError('One archive root required')
            self.prefix = next(iter(roots))+'/'
        else:
            self.prefix = ''
        self.manifest = json.loads(archive.read(self.prefix+manifest))
        files = self.manifest['files']
        if not isinstance(files, dict):
            raise ValueError('Manifest files must be a dictionary')
        actual = {n[len(self.prefix):] for n in names if not n.endswith('/')}
        if actual != set(files) | {manifest}:
            raise ValueError('Archive manifest closure differs')
        self.files = files
        for name, expected in files.items():
            if not isinstance(expected, str) or digest(self.read(name)) != expected:
                raise ValueError('Archive file hash differs: '+name)

    def read(self, name):
        return self.zip.read(self.prefix+name)


def verify_media(archive, source, *, atlas=False):
    manifest = archive.manifest
    if (manifest.get('build') if atlas else manifest.get('firmware')) != (BUILD if atlas else 'FM-1_736'):
        raise ValueError('Media build does not match firmware736')
    if atlas and manifest.get('edition') != 'release':
        raise ValueError('Regenerate the screen atlas with release labels')
    if manifest.get('browser_errors') or manifest.get('overflow') or manifest.get('layout_errors'):
        raise ValueError('Media browser/layout validation failed')
    inputs = manifest.get('sources' if atlas else 'inputs')
    if not inputs or not {'firmware/fm1/ui.h', 'firmware/fm1/panel_model.h', 'tools/feature_capture.cpp'}.issubset(inputs):
        raise ValueError('Media is missing renderer provenance')
    for name, expected in inputs.items():
        if name not in source.files or digest(source.read(name)) != expected:
            raise ValueError('Media/source input mismatch: '+name)
    if not atlas:
        guide = json.loads(source.read('docs/help/feature-plates.json'))
        for key in ('firmware', 'inputs', 'source_images', 'features'):
            if manifest.get(key) != guide.get(key):
                raise ValueError('Visual kit/Help metadata mismatch: '+key)
        for name, expected in guide['source_images'].items():
            if digest(source.read('host/help/'+name)) != expected:
                raise ValueError('Help screenshot source differs: '+name)
        for entry in guide['features']:
            if archive.read('SVG/'+entry['file']) != source.read('host/help/'+entry['file']):
                raise ValueError('Visual sheet differs from Help: '+entry['file'])
            archive.read('PNG/'+Path(entry['file']).with_suffix('.png').name)


def zip_bytes(path, entries):
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name, value in sorted(entries.items()):
            archive.writestr(name, value)


def make_press(source, media, atlas):
    """Only current verified screens, selected current copy and licensed art."""
    entries = {}
    for name in ('LICENSE', 'LICENSING.md', 'NOTICE'):
        entries[name] = source.read(name)
    entries['Logo/FMER SPLASH.png'] = source.read('FMER SPLASH.png')
    for name in ('INSTALLATION_736.md', 'RELEASE_NOTES_736.md', 'MARKETING_COPY_736.md', 'ARTWORK.md'):
        raw = source.read('docs/release/'+name)
        entries['Copy/'+name] = raw
        entries['Copy/'+Path(name).with_suffix('.html').name] = prose_html(raw.decode('utf8')).encode('utf8')
    for name in media.files:
        if name.startswith(('SVG/', 'PNG/')) or (name.endswith('.pdf') and '/' not in name):
            entries['Infographics/'+name] = media.read(name)
    for name in atlas.files:
        if name.startswith('Screens/'):
            entries[name] = atlas.read(name)
    for extension in ('png', 'pdf', 'svg'):
        name = f'FMER {BUILD} Screen Sheet.{extension}'
        entries[name] = atlas.read(name)
    guide = media.manifest
    cards = ''.join('<article><h2>'+html.escape(x['title'])+'</h2><a href="Infographics/SVG/'+html.escape(x['file'])+'"><img loading="lazy" alt="'+html.escape(x['title'])+'" src="Infographics/PNG/'+html.escape(Path(x['file']).with_suffix('.png').name)+'"></a><p>'+html.escape(x['summary'])+'</p></article>' for x in guide['features'])
    entries['START HERE.html'] = ('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>FMER 736 press pack</title><style>body{margin:32px;background:#070709;color:#f5f7fa;font:18px/1.5 system-ui}main{max-width:1400px;margin:auto}a,h1,h2{color:#76ff53}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:24px}article{padding:18px;background:#101014}img{max-width:100%}</style><main><h1>FMER / 736</h1><p>Logo, exact software screens, feature sheets and release information. These are renderer captures with illustrative musical state, not photographs of the LCD.</p><p><a href="FMER 736 Screen Sheet.pdf">Screen overview PDF</a> · <a href="Copy/RELEASE_NOTES_736.html">Release notes</a> · <a href="Copy/INSTALLATION_736.html">Installation</a> · <a href="Copy/ARTWORK.html">Artwork and attribution</a></p><section>'+cards+'</section></main></html>').encode('utf8')
    entries['README.txt'] = b'Open START HERE.html. All content works offline. Original FMER code, artwork and writing: GPL-3.0-only; included components retain their notices. Source and generators accompany the matching release. No private photographs, recordings, ROM backups or unlicensed patch banks are included.\n'
    entries['manifest.json'] = json.dumps(dict(firmware=BUILD, source='Matching verified public-source archive', files={n:digest(v) for n,v in entries.items()}), indent=2).encode('utf8')
    return {'FMER-736-Press-Pack/'+name:raw for name,raw in entries.items()}


def stage(out, companion, source_path, rehearsal, profile, atlas_path, media_path, revision=2):
    if type(revision) is not int or revision < 2:
        raise ValueError('736 release revision must be at least2; never replace736r1')
    out = out.resolve()
    if out.exists():
        raise FileExistsError('Use a fresh output directory; existing release files are immutable')
    record = base.verify_companion(companion, rehearsal, profile)
    if record.get('product') != 'FM-1_736' or base.companion_revision(companion) != revision:
        raise ValueError('Companion/firmware build or revision differs')
    filename = record.get('filename', '')
    if not filename or PurePosixPath(filename).name != filename or '\\' in filename or not filename.endswith('.fwsc'):
        raise ValueError('Standalone firmware needs a safe .fwsc filename')
    with ExitStack() as stack:
        def checked(path, **kwargs):
            return CheckedArchive(stack.enter_context(zipfile.ZipFile(path)), **kwargs)
        source = checked(source_path, rooted=False, manifest='SOURCE_MANIFEST.json')
        app = checked(companion)
        if app.manifest.get('product') != 'FMER Companion 736' or app.manifest.get('channel') != 'release':
            raise ValueError('Companion must carry the reviewed release product/channel')
        atlas, media = checked(atlas_path), checked(media_path)
        if source.manifest.get('firmware') != BUILD:
            raise ValueError('Source build differs')
        import prepare_public_source
        for name in source.files:
            if not prepare_public_source.allowed(name):
                raise ValueError('Public source contains excluded material: '+name)
        embedded = stack.enter_context(zipfile.ZipFile(io.BytesIO(app.read('Corresponding Source.zip'))))
        if len(embedded.namelist()) != len(set(embedded.namelist())):
            raise ValueError('Duplicate corresponding-source entry')
        # Public metadata is additive; every embedded corresponding-source file
        # must remain byte-identical in the public source snapshot.
        for name in embedded.namelist():
            if name.endswith('/'): continue
            if name not in source.files or source.read(name) != embedded.read(name):
                raise ValueError('Public/embedded corresponding source differs: '+name)
        for name in app.files:
            if name.startswith(('tools/', 'host/', 'third_party/oem_v15/')) and app.read(name) != source.read(name):
                raise ValueError('Distributed runtime/source differs: '+name)
        verify_media(atlas, source, atlas=True)
        verify_media(media, source)
        firmware = app.read('firmware/releases/'+record['filename'])
        if digest(firmware) != record['package_sha256']:
            raise ValueError('Standalone firmware checksum differs')
        from companion_shelf import Catalog
        defaults = app.read('Libraries/FMER Default Library.json')
        default_catalog = Catalog.__new__(Catalog)._unpack(json.loads(defaults))
        if len(default_catalog['slots']) != 64 or any(x['kind'] != 'instrument' for x in default_catalog['slots']):
            raise ValueError('Default catalog must match64 included instruments')
        press = make_press(source, media, atlas)
        # Read/validate every requested input before creating the output tree.
        standalone = {
            record['filename']: firmware,
            'FMER-736-Default-Sounds.fmer-catalog.json': defaults,
            'FMER-736-Screen-Sheet.png': atlas.read('FMER 736 Screen Sheet.png'),
            'FMER-736-Screen-Sheet.pdf': atlas.read('FMER 736 Screen Sheet.pdf'),
            'FMER-736-Visual-Guide.pdf': media.read('FMER 736 Visual Guide.pdf'),
            'FMER-736-Shortcuts.pdf': media.read('FMER 736 Shortcuts.pdf'),
            'INSTALLATION.md': source.read('docs/release/INSTALLATION_736.md'),
            'RELEASE_NOTES.md': source.read('docs/release/RELEASE_NOTES_736.md'),
        }
        libraries = {name:app.read(name) for name in app.files if name.startswith(('Libraries/', 'third_party/oem_v15/'))}
        libraries.update({name:source.read(name) for name in ('LICENSE', 'LICENSING.md', 'NOTICE')})
        out.mkdir(parents=True, exist_ok=False)
        for path, name in ((companion, 'FMER-Companion-736-Windows-x64.zip'), (source_path, 'FMER-736-Source.zip'), (atlas_path, 'FMER-736-Screen-Atlas.zip')):
            shutil.copy2(path, out/name)
        for name, raw in standalone.items(): (out/name).write_bytes(raw)
        zip_bytes(out/'FMER-736-Instrument-Library.zip', libraries)
        zip_bytes(out/'FMER-736-Press-Pack.zip', press)
        files = {p.name:dict(sha256=base.sha(p), bytes=p.stat().st_size) for p in sorted(out.iterdir()) if p.is_file()}
        base.dump(out/'release-manifest.json', dict(firmware=BUILD, companion_revision=revision,
            tag=f'build-736-r{revision}', repository='Nacsez/FMER', draft=True, prerelease=False,
            publication_authorized=False, firmware_profile=profile, firmware_package_sha256=record['package_sha256'],
            inputs={key:dict(sha256=base.sha(path)) for key,path in (('companion',companion),('public_source',source_path),('deployment_rehearsal',rehearsal),('screen_atlas',atlas_path),('visual_media',media_path))},
            files=files, limitations='See INSTALLATION.md and RELEASE_NOTES.md. Staging does not change hardware or release qualification.'))
        (out/'SHA256SUMS.txt').write_text(''.join(base.sha(p)+'  '+p.name+'\n' for p in sorted(out.iterdir()) if p.is_file()), encoding='ascii')
    result = dict(output=str(out), assets=len(files)+2, firmware=BUILD, revision=revision, network_access=False, hardware_access=False, draft=True, prerelease=False)
    print(json.dumps(result))
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('out', 'companion', 'source', 'rehearsal', 'atlas', 'media'):
        p.add_argument('--'+name, type=Path, required=True)
    p.add_argument('--profile', required=True)
    p.add_argument('--revision', type=int, default=2)
    a = p.parse_args()
    stage(a.out, a.companion, a.source, a.rehearsal, a.profile, a.atlas, a.media, a.revision)


if __name__ == '__main__': main()
