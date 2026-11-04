"""Build the offline Windows x64 companion from pinned inputs.
No device, network, installed Python dependency or owner library is packaged.
"""
from pathlib import Path
import argparse,ast,hashlib,json,shutil,subprocess,zipfile,os,uuid
import companion_bank as bank
import companion_shelf as shelf
import library,release_firmware,companion_soundpacks,companion_loadouts
ROOT=Path(__file__).resolve().parents[1]

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def runtime_modules():
    # Local import closure plus child-process entrypoints and fingerprint inputs.
    wanted={'portable_companion','launch_companion','companion','fm1_session','companion_shelf','companion_archive','companion_jobs','companion_recovery_worker','fm1_native_bridge_v25','fm1_native_state_v8','fm1_native_state_v9','fm1_native_state_v10','fm1_native_state_v11'}
    done=set()
    while wanted-done:
        name=sorted(wanted-done)[0];path=ROOT/'tools'/(name+'.py');done.add(name)
        for node in ast.walk(ast.parse(path.read_text(encoding='utf-8-sig'))):
            imports=[a.name for a in node.names] if isinstance(node,ast.Import) else ([node.module] if node.module else [a.name for a in node.names]) if isinstance(node,ast.ImportFrom) else []
            for item in imports:
                module=item.split('.')[0]
                if (ROOT/'tools'/(module+'.py')).is_file():wanted.add(module)
    return [ROOT/'tools'/(name+'.py') for name in sorted(done)]

def defaults(out,executable):
    entries=bank.profile(executable)
    state=dict(format='FMER-SOUNDBANK',version=1,profile=bank.PROFILE,capacity=128,revision=0,slots=entries+entries,undo_slots=None)
    folder=out/'Libraries';folder.mkdir()
    (folder/'FMER Default and User Banks.json').write_bytes(library.canonical(bank.BankLibrary._envelope(state)))
    items=[];stamp='2026-10-16T00:00:00+00:00'
    for i,entry in enumerate(entries):
        item=dict(id=str(uuid.uuid5(uuid.NAMESPACE_URL,'fmer-default-726.1-'+str(i))),kind='instrument',title=entry['name'],collection='FMER Defaults',tags=[entry['category']],notes='Original FMER default instrument; independently editable catalog copy.',favorite=False,entry=entry,dependencies={},created=stamp,updated=stamp,trashed=False)
        shelf.Catalog.validate_item(item);items.append(item)
    catalog=dict(format=shelf.FORMAT,version=1,capacity=shelf.CAPACITY,revision=0,slots=items,undo_slots=None)
    (folder/'FMER Default Library.json').write_bytes(library.canonical(shelf.envelope(catalog)))
    oem=companion_soundpacks.prepare('oem-v15',entries,library.PatchCodec(executable,lambda *a,**k:None))
    (folder/'OEM Patches - V15.json').write_bytes(library.canonical(oem['catalog']))
    profiles,sounds=companion_loadouts.included(entries)
    profile_dir=folder/'Loadout Profiles';profile_dir.mkdir()
    for profile in profiles:
        (profile_dir/(profile['title']+'.fmer-loadout.json')).write_bytes(library.canonical(companion_loadouts.seal(profile)))
    expressions=[]
    for index,sound in enumerate(sounds):
        item=dict(id=str(uuid.uuid5(uuid.NAMESPACE_URL,'fmer-expressions-native-'+hashlib.sha256(sound['entry']['native'].encode()).hexdigest())),kind='instrument',title=sound['title'],collection='FMER Expressions 3',tags=[sound['entry']['category']],notes=sound['notes'],favorite=False,entry=sound['entry'],dependencies={},created='2026-10-30T00:00:00+00:00',updated='2026-10-30T00:00:00+00:00',trashed=False)
        shelf.Catalog.validate_item(item);expressions.append(item)
    expression_catalog=dict(format=shelf.FORMAT,version=1,capacity=shelf.CAPACITY,revision=0,slots=expressions,undo_slots=None)
    (folder/'FMER Expressions 3.json').write_bytes(library.canonical(shelf.envelope(expression_catalog)))
    (folder/'README.txt').write_text('OEM Patches - V15.json contains all 128 original V15 FM voices from the public M-VAVE recovery resource (Apache-2.0). Original data and notices are in third_party/oem_v15. Eleven imports are range-normalized, with changes listed in Notes. This is a separate sound pack, not an FMER bank replacement.\n\nAll 64 original FMER defaults, licensed GPL-3.0-only. These are original FMER instruments, not stock/proprietary banks. Editable source recipes are tools/sound_collections.py, tools/sound_collection_fm.py, tools/sound_collection_va.py and tools/sound_collection_revision2.py and tools/sound_collection_revision3.py in Corresponding Source.zip; see LICENSE and LICENSING.md. Recording music with FMER does not by itself place your music under GPL. Import the Library file to merge catalog copies. Import the Banks file from Library to merge copies, or use Restore PC banks only when you intend to replace both PC banks. Fresh installations already initialize both banks with these sounds. No unit is modified by importing local files.\n',encoding='utf8')
    with (folder/'README.txt').open('a',encoding='utf8') as readme:
        readme.write('\nFMER Expressions 3.json contains all 224 original sounds (160 FM, 64 VA). Import it from Library. Loadout Profiles contains 64-slot snapshots: Balanced, Leads and Bass, Pads and Ambient, Drums and Percussion, Arps and Textures, plus the older Classic bank. Import these from Instrument loadouts. They are already available as included choices; copying a profile preserves its exact instrument order. When choosing two included flavors, Companion can propose replacements for shared sounds and shows the exact bank/slot/name changes before you confirm. Custom snapshots remain exact.\n')

def source_archive(out):
    paths=[]
    for name in ('core','host','tools','tests','ui','hal','firmware/fm1','third_party/msfa','third_party/runtime','third_party/fm1_resources','third_party/ble_own','packaging','docs/help','docs/release'):
        paths += [p for p in (ROOT/name).rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.suffix.lower() in ('.c','.cc','.cpp','.h','.hpp','.s','.ld','.inc','.in','.py','.html','.htm','.css','.js','.json','.cmake','.patch','.cs','.md','.txt') and not p.name.endswith('QUALIFICATION.json') and 'qualifications' not in p.parts]
    paths += [ROOT/name for name in ('CMakeLists.txt','LICENSE','LICENSING.md','NOTICE','CONTRIBUTING.md','DEPENDENCIES.md','docs/SOURCE_BUILD.md','docs/DESIGN.md','docs/COMPANION_PRODUCT.md','docs/COMPANION_RELEASE_733.md','evidence/target-toolchain.json','evidence/msfa-source.json','evidence/python-portable-runtime.json')]
    paths += [ROOT/name for name in ('docs/research/2026-10-18-community-interoperability.md','evidence/community-20261018.json')]
    paths += [ROOT/'docs/research/FM1_EMULATOR_COMPATIBILITY_2026-10-22.md']
    paths += [ROOT/'evidence/companion-community-20261020.json']
    paths += [ROOT/'evidence/companion-qa-20261021.json']
    paths += [ROOT/'third_party/runtime/newlib/COPYING.NEWLIB']
    paths += [ROOT/'third_party/ble_own'/name for name in ('NOTICE','UPSTREAM-BSP-NOTICE')]
    paths += [p for p in (ROOT/'third_party/m_bootloader').rglob('*') if p.is_file()]
    paths += [p for p in (ROOT/'third_party/oem_v15').iterdir() if p.is_file()]
    paths += [ROOT/'packaging/PUBLIC.gitignore',ROOT/'packaging/PUBLIC.gitattributes']
    # Explicit owner GPL-3.0-only grant, 2026-10-19; see docs/release/ARTWORK.md.
    # Include the original raster source, not only its generated firmware header.
    paths += [ROOT/'FMER SPLASH.png']
    # Reviewed first-party press images and printable documentation.
    paths += [p for p in (ROOT/'docs/release/media').glob('*') if p.is_file() and p.suffix.lower() in ('.png','.svg','.pdf')]
    for folder in ('core','host','firmware/fm1','firmware/fm1/loader','firmware/fm1/loader/tests','third_party/msfa'):
        for name in ('CMakeLists.txt','COPYING','LICENSE','README.md'):
            if (ROOT/folder/name).is_file():paths.append(ROOT/folder/name)
    # Keep the illustrated help usable from the source tree too. These are the
    # same reviewed FMER figures distributed beside the executable, not images
    # from the research corpus or imported patch libraries.
    paths += [p for p in (ROOT/'host/help').iterdir() if p.is_file() and p.suffix.lower() in ('.png','.svg')]
    # Ship the reviewed incorporated platform, not unrelated upstream engines,
    # samples or assets. The tree metadata is required by verify_upstream.
    import build_fm1_candidate as target
    upstream=ROOT/'third_party/acquired/fm1-target-review/community/felucca/source'
    paths += [upstream/item['path'] for item in target.verify_upstream(upstream)]
    paths += [upstream/'LICENSE',upstream/'README.md',upstream.parent/'tree.json']
    with zipfile.ZipFile(out/'Corresponding Source.zip','w',zipfile.ZIP_DEFLATED) as archive:
        for p in sorted(set(paths)):
            if p.is_file():archive.write(p,p.relative_to(ROOT).as_posix())

def build(out,host=None,recovery_helper=None):
    import fm1_rom_source
    recovery_helper=(recovery_helper or ROOT/'recovery/rom-source-loader.bin').resolve()
    helper_raw=recovery_helper.read_bytes()
    fm1_rom_source.wire_image(helper_raw) # fixed licensed RAM helper, never a private/vendor image
    out=out.resolve();out.mkdir(parents=True,exist_ok=False)
    pin=json.loads((ROOT/'evidence/python-portable-runtime.json').read_text())
    acquired=ROOT/'third_party/acquired/python-3.13.16-embed-amd64'
    runtime=out/'runtime';runtime.mkdir()
    for item in pin['files']:
        path=acquired/item['path']
        if sha(path)!=item['sha256']:raise ValueError('Python runtime changed: '+item['path'])
        shutil.copy2(path,runtime/item['path'])
    (runtime/'python313._pth').write_text('python313.zip\n.\n../tools\n',encoding='ascii')
    (out/'tools').mkdir()
    for p in runtime_modules():shutil.copy2(p,out/'tools'/p.name)
    (out/'host').mkdir()
    for p in (ROOT/'host').iterdir():
        if p.is_file() and p.suffix in ('.html','.js','.css','.json'):shutil.copy2(p,out/'host'/p.name)
    shutil.copytree(ROOT/'host/help',out/'host/help')
    shutil.copytree(ROOT/'third_party/oem_v15',out/'third_party/oem_v15')
    (out/'recovery').mkdir()
    (out/'recovery/rom-source-loader.bin').write_bytes(helper_raw)
    (out/'Help.html').write_text('<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0;url=host/help/index.htm"><title>FMER Handbook</title><a href="host/help/index.htm">Open the offline handbook</a>',encoding='utf8')
    (out/'bin').mkdir();host=(host or ROOT/'artifacts/build/host/host/Release/fmer_host.exe').resolve();shutil.copy2(host,out/'bin/fmer_host.exe')
    defaults(out,host)
    firmware=out/'firmware/releases';firmware.mkdir(parents=True)
    shutil.copy2(ROOT/release_firmware.CATALOG,firmware/'catalog.json')
    for record in release_firmware.catalog():
        raw=release_firmware.bundled(record['id']);release_firmware.inspect_bytes(raw)
        (firmware/record['filename']).write_bytes(raw)
    notices=out/'notices';notices.mkdir()
    shutil.copy2(ROOT/'third_party/m_bootloader/LICENSE',notices/'Recovery-helper-MIT-LICENSE.txt')
    shutil.copy2(ROOT/'third_party/m_bootloader/PROVENANCE.json',notices/'Recovery-helper-provenance.json')
    shutil.copy2(acquired/'LICENSE.txt',notices/'Python-LICENSE.txt')
    shutil.copy2(ROOT/'evidence/python-portable-runtime.json',notices/'Python-runtime-provenance.json')
    shutil.copy2(ROOT/'third_party/msfa/COPYING',notices/'MSFA-Apache-2.0.txt')
    shutil.copy2(ROOT/'third_party/msfa/README.md',notices/'MSFA-provenance.md')
    shutil.copy2(ROOT/'third_party/runtime/newlib/COPYING.NEWLIB',notices/'Newlib-LICENSE.txt')
    shutil.copy2(ROOT/'third_party/runtime/compiler-rt/LICENSE.TXT',notices/'LLVM-runtime-LICENSE.txt')
    shutil.copy2(ROOT/'third_party/runtime/compiler-rt/CREDITS.TXT',notices/'LLVM-runtime-CREDITS.txt')
    shutil.copy2(ROOT/'third_party/runtime/PROVENANCE.json',notices/'Firmware-runtime-provenance.json')
    shutil.copy2(ROOT/'third_party/fm1_resources/UPSTREAM-NOTICES.md',notices/'Configuration-UPSTREAM-NOTICES.md')
    shutil.copy2(ROOT/'third_party/fm1_resources/LICENSE-APACHE-2.0.txt',notices/'Configuration-Apache-2.0.txt')
    shutil.copy2(ROOT/'third_party/fm1_resources/README.md',notices/'Configuration-provenance.md')
    for name in ('NOTICE','LICENSE-GPL-3.0.txt','LICENSE-MPL-2.0.txt','UPSTREAM-BSP-NOTICE','UPSTREAM-LICENSING.md','PROVENANCE.json'):
        shutil.copy2(ROOT/'third_party/ble_own'/name,notices/('BLE-'+name))
    shutil.copy2(ROOT/'third_party/ble_own/LICENSES/Apache-2.0.txt',notices/'BLE-RF-tables-Apache-2.0.txt')
    shutil.copy2(ROOT/'firmware/fm1/loader/LICENSE',notices/'GPL-3.0.txt')
    for name in ('LICENSE','LICENSING.md','NOTICE'):
        shutil.copy2(ROOT/name,out/name)
    shutil.copy2(ROOT/'NOTICE',notices/'FMER-NOTICE.txt')
    shutil.copy2(ROOT/'LICENSING.md',notices/'FMER-LICENSING.md')
    shutil.copy2(ROOT/'docs/SOURCE_BUILD.md',notices/'SOURCE_BUILD.md')
    shutil.copy2(ROOT/'DEPENDENCIES.md',notices/'DEPENDENCIES.md')
    (notices/'Runtime changes.txt').write_text('Python 3.13.16 Windows x64 embeddable distribution, verified against the official manifest. Binaries are unmodified. Only python313._pth is changed to add the application tools directory; site-package discovery remains disabled. No pip or machine Python installation is used. Microsoft runtime DLLs shipped in that official distribution are retained. See Python-LICENSE.txt for bundled component notices.\n',encoding='utf8')
    source_archive(out)
    csc=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    subprocess.run([str(csc),'/nologo','/target:winexe','/reference:System.Windows.Forms.dll','/out:'+str(out/'FMER Companion.exe'),str(ROOT/'packaging/Launcher.cs')],check=True)
    (out/'READ ME FIRST.txt').write_text("""FMER Companion 736 revision 2 - Windows x64

GET STARTED
Extract ALL files, then double-click FMER Companion.exe. Keep the folder together. No separate Python installation, account or internet connection is required. The interface opens in your browser on this computer. Use Quit to stop the local service when finished.

Connect one powered-on FM-1 with a data cable and close other apps using its MIDI ports. Use Check connection at the top right. Confirm the detected unit before opening Firmware. Back up existing FMER instruments and projects before updating. Review the package, starting firmware and selected Bank A/B profiles before confirming.

Keep USB and power connected and controls untouched while the progress banner is active. A failed transfer is not completion: follow the readable instruction and export diagnostics through Feedback & support. Help.html opens the offline handbook, including installation, recovery and MIDI workflows.

INSTALLATION AND RECOVERY
The installer checks compatible hardware, updater, memory layout and calibration. An unknown or incompatible layout stops before application writing. Original V16 needs its own migration path; the old updater must not be sent to it. Read the included installation guide for the current support boundary. Stock instrument export and complete firmware backups are different operations.

A recognized FMER updater can resume the included firmware only while its record and layout remain verifiable. An unknown update mode or a damaged bootloader needs a separate recovery procedure. Compatible file recognition is not universal installation support. Never restore a complete ROM from another unit. Original firmware executables and private unit dumps are not bundled.

LIBRARIES AND YOUR INSTRUMENTS
My instruments stores named setups with independent Bank A/B assignments and library collections. Names are local labels, not unique hardware identification. Connect one intended unit for managed operations.

Instrument loadouts includes five 64-slot Expressions profiles drawn from 224 original sounds, plus 64 Classic instruments. Save custom profiles and choose either bank independently during installation or later. Balanced can adapt to another included flavor to avoid shared sounds; review exact replacements or turn pairing off to retain the original choices. Custom profiles remain exact. Library includes 128 separately labeled OEM V15 voices with their own notices.

Your library and logs live separately under %LOCALAPPDATA%/FMER/Companion. To update, use the GitHub link, extract the newer package into a new folder, quit the old application and launch the new one. Do not delete your user-data folder to update. Downloads and installations are explicit actions.

PLATFORM AND LICENSE
Windows 10/11 x64, Intel/AMD. This is an unsigned application; Windows may display a reputation warning. Verify the release checksum and source. Original FMER firmware, Companion and original instruments are GPL-3.0-only. Retain LICENSE, LICENSING.md, NOTICE, dependency notices and Corresponding Source.zip. OEM data keeps its separate attribution and license.
""", encoding='utf8')
    manifest=dict(product='FMER Companion 736',companion_revision=2,channel='release',scope='Windows x64 portable companion',python=pin['version'],firmware_included=True,source_archive=True,files={p.relative_to(out).as_posix():sha(p) for p in sorted(out.rglob('*')) if p.is_file()})
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf8')
    zip_path=out.parent/(out.name+'.zip')
    with zipfile.ZipFile(zip_path,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
        for p in sorted(out.rglob('*')):
            if p.is_file():archive.write(p,out.name+'/'+p.relative_to(out).as_posix())
    report=dict(path=str(out),zip=str(zip_path),files=len(manifest['files']),bytes=zip_path.stat().st_size,sha256=sha(zip_path))
    zip_path.with_suffix('.sha256.txt').write_text(report['sha256']+'  '+zip_path.name+'\n',encoding='ascii')
    print(json.dumps(report,indent=2));return report
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--host',type=Path,help='Exact qualified host renderer to include');p.add_argument('--recovery-helper',type=Path,help='Pinned source-built MIT RAM helper; compiled offline with tools/build_rom_source.py');a=p.parse_args();build(a.out,a.host,a.recovery_helper)
