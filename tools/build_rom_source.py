# SPDX-License-Identifier: GPL-3.0-only
"""Build the pinned MIT RAM recovery helper offline. Never opens a device."""
from pathlib import Path
import argparse
import hashlib
import json
import struct
import target_probe as probe

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'third_party/m_bootloader'

def verify_source():
    record=json.loads((SOURCE/'PROVENANCE.json').read_text(encoding='utf8'))
    for item in record['files']:
        raw=(SOURCE/item['path']).read_bytes()
        blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
        if len(raw)!=item['bytes'] or hashlib.sha256(raw).hexdigest()!=item['sha256'] or blob!=item['git_blob']:
            raise ValueError('Pinned recovery source changed: '+item['path'])
    return record

def build(toolchain,out):
    record=verify_source()
    lock=json.loads(probe.LOCK.read_text(encoding='utf8'))
    probe.verify_files(toolchain,lock['toolchain']['files'])
    out.mkdir(parents=True,exist_ok=False)
    def run(name,cmd):
        result=probe.run_logged([str(x) for x in cmd],out/(name+'.json'))
        if result['exit_code']!=0:raise RuntimeError(name+': '+result['stderr'])
        return result
    cc=toolchain/'bin/clang.exe'
    base=[cc,'-target','pi32v2','-mcpu=r3','-std=c99','-Oz','-ffreestanding','-fno-builtin','-fno-common',
          '-ffunction-sections','-fdata-sections','-D__GCC_PI32V2__','-DLOADER_ADDRESS=0x1c20000',
          '-resource-dir',toolchain/'lib/clang/4.0.1','-isystem',toolchain/'pi32v2-include','-I',SOURCE/'include']
    objects=[]
    for name in ['core','platform','display','runtime','loader','loader_target']:
        obj=out/(name+'.o');run(name,base+['-c',SOURCE/'src'/(name+'.c'),'-o',obj]);objects.append(obj)
    script=out/'target.ld'
    run('preprocess-ld',[cc,'-E','-P','-x','c','-DENTRY_SYMBOL=loader_entry','-DRAM_ORIGIN=0x1c20000',
                         '-DRAM_LENGTH=0x8000','-DLOADER_BUILD',SOURCE/'tools/target.ld.S','-o',script])
    elf=out/'loader.elf'
    run('link',[toolchain/'bin/pi32v2-ld.exe','-m','elf32pi32v2','--gc-sections','-T',script,
                '-Map',out/'loader.map','-o',elf]+objects)
    if run('undefined',[toolchain/'bin/llvm-nm.exe','--undefined-only',elf])['stdout'].strip():
        raise ValueError('Recovery helper has unresolved runtime symbols')
    run('elf-details',[toolchain/'bin/llvm-readobj.exe','--file-headers','--sections','--program-headers',elf])
    run('disassembly',[toolchain/'bin/llvm-objdump.exe','-d',elf])
    raw=elf.read_bytes()
    if probe.elf_identity(raw,2)['entry']!=0x1c20000:raise ValueError('Incorrect recovery RAM entry')
    shoff=struct.unpack_from('<I',raw,32)[0]
    shsize,shnum,shstrings=struct.unpack_from('<HHH',raw,46)
    sections=[struct.unpack_from('<10I',raw,shoff+i*shsize) for i in range(shnum)]
    strings=sections[shstrings];names=raw[strings[4]:strings[4]+strings[5]]
    byname={names[s[0]:].split(b'\0',1)[0]:s for s in sections}
    text,bss=byname[b'.text'],byname[b'.bss']
    if text[3]!=0x1c20000 or bss[3]+bss[5]>0x1c28000:raise ValueError('Recovery helper exceeds reviewed RAM slot')
    body=raw[text[4]:text[4]+text[5]]
    # No automatic pin update: source or compiler changes require new review.
    import fm1_rom_source as profile
    profile.wire_image(body)
    (out/'loader.bin').write_bytes(body)
    report=dict(schema=1,kind='FMER-source-ROM-helper-build',commit=record['commit'],license='MIT',
                binary_sha256=hashlib.sha256(body).hexdigest(),binary_bytes=len(body),
                elf_sha256=hashlib.sha256(raw).hexdigest(),entry=0x1c20000,
                bss_start=bss[3],bss_bytes=bss[5],ram_end=bss[3]+bss[5],
                source_manifest_sha256=probe.sha256(SOURCE/'PROVENANCE.json'),
                target_executed=False,vendor_payload_included=False,upstream_scripts_executed=False)
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--toolchain',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    print(json.dumps(build(args.toolchain.resolve(),args.out.resolve()),indent=2))

if __name__=='__main__':main()
