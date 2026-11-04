#!/usr/bin/env python3
"""Compile pinned source-only BLE host regressions; no radio or device access.

The imported shell runner is never executed. On MSVC, only fake-driver tests'
empty GNU compiler barriers are adapted to _ReadWriteBarrier in an isolated
copy. Tests simulate RF and are not physical interoperability evidence.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'third_party/ble_own'
CASES = (
    ('primitives', 'ble_prim_test.c', []),
    ('stack', 'ble_stack_test.c', []),
    ('stack_minimal', 'ble_stack_test.c', ['BLE_CENTRAL=3']),
    ('central_minimal', 'ble_central_test.c', ['BLE_CENTRAL=3']),
    ('central_pairing', 'ble_central_test.c', []),
    ('midi', 'ble_midi_test.c', []),
    ('scan', 'ble_scan_test.c', []),
    ('driver', 'ble_driver_test.c', []),
    ('driver_minimal', 'ble_driver_test.c', ['BLE_CENTRAL=3', 'BLE_DIAG=0']),
    ('driver_arena', 'fmer_ble_driver_arena_test.c', ['BLE_CENTRAL=3', 'BLE_DIAG=0', 'BLE_BB_EXTERNAL=1']),
    ('central_driver', 'ble_central_driver_test.c', []),
    ('scan_driver', 'ble_scan_driver_test.c', []),
)


def board_function(source: str, signature: str) -> str:
    """Extract actual C control flow for hardware-failure simulation."""
    start = source.index(signature)
    opened = source.index('{', start)
    depth = 1
    end = opened + 1
    while depth and end < len(source):
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    if depth:
        raise ValueError('Unclosed board helper: ' + signature)
    return source[start:end] + '\n'


def run(output: Path, cmake: str, ctest: str) -> dict:
    output.mkdir(parents=True, exist_ok=False)
    report = dict(schema=1, scope='Offline simulated source-only BLE; no device access', success=False, commands=[])
    try:
        manifest = json.loads((SOURCE / 'PROVENANCE.json').read_text(encoding='utf8'))
        for item in manifest['files']:
            path = SOURCE / item['path']
            if hashlib.sha256(path.read_bytes()).hexdigest() != item['sha256']:
                raise ValueError('Radio source pin mismatch: ' + item['path'])
        stage = output / 'source'
        shutil.copytree(SOURCE, stage)
        shutil.copyfile(ROOT / 'firmware/fm1/ble_bridge_queue.h', stage / 'ble_bridge_queue.h')
        shutil.copyfile(ROOT / 'firmware/fm1/ble_connect_guard.h', stage / 'ble_connect_guard.h')
        shutil.copyfile(ROOT / 'firmware/fm1/ble_establishment.h', stage / 'ble_establishment.h')
        shutil.copyfile(ROOT / 'tools/tests/ble_establishment_test.c', stage / 'ble_establishment_test.c')
        shutil.copyfile(ROOT / 'tools/tests/ble_bridge_queue_test.c', stage / 'ble_bridge_queue_test.c')
        adapted = []
        for path in (stage / 'tests/bt').glob('*driver_test.c'):
            text = path.read_text(encoding='utf8')
            needle = '#define RING_PUBLISH() __asm__ volatile("" ::: "memory")'
            if needle in text:
                path.write_text(text.replace(needle, '#ifdef _MSC_VER\n#define RING_PUBLISH() _ReadWriteBarrier()\n#else\n' + needle + '\n#endif'), encoding='utf8')
                adapted.append(path.relative_to(stage).as_posix())
        # Exercise the documented DMA-storage adaptation with the same fake
        # baseband contracts; this is not a target DMA/cache qualification.
        arena_test = (stage / 'tests/bt/ble_driver_test.c').read_text(encoding='utf8')
        entry = 'int main(void)\n{'
        if arena_test.count(entry) != 1:
            raise ValueError('Pinned driver test entry changed')
        arena_test = arena_test.replace(entry, entry + '\n    static struct ble_bb arena;\n    ble_bb_external = &arena;')
        (stage / 'tests/bt/fmer_ble_driver_arena_test.c').write_text(arena_test, encoding='utf8')
        (stage / 'msvc_compat.h').write_text('#include <stddef.h>\n#ifdef _MSC_VER\n#include <intrin.h>\n#define __builtin_offsetof offsetof\n#define __attribute__(x)\n#define BLE_BARRIER() _ReadWriteBarrier()\n#endif\n', encoding='utf8')
        lines = ['cmake_minimum_required(VERSION 3.20)', 'project(FMER_own_ble_tests LANGUAGES C)', 'enable_testing()',
                 'if(MSVC)', 'add_compile_options(/std:c11 /FI${CMAKE_CURRENT_SOURCE_DIR}/msvc_compat.h)', 'endif()']
        for name, file, definitions in CASES:
            lines += [f'add_executable({name} tests/bt/{file})', f'target_include_directories({name} PRIVATE tests/bt/ble_fake)',
                      f'add_test(NAME {name} COMMAND {name})']
            if definitions:
                lines += [f'target_compile_definitions({name} PRIVATE ' + ' '.join(definitions) + ')']
        for unit, definitions in [('a', 'F2F_U=a BLE_CENTRAL=3'), ('b', 'F2F_U=b'), ('c', 'F2F_U=c BLE_MIDI_NEED_ENC=1')]:
            lines += [f'add_library(unit_{unit} OBJECT tests/bt/ble_f2f_unit.c)', f'target_compile_definitions(unit_{unit} PRIVATE {definitions})']
        lines += ['add_executable(pair tests/bt/ble_f2f_test.c $<TARGET_OBJECTS:unit_a> $<TARGET_OBJECTS:unit_b> $<TARGET_OBJECTS:unit_c>)',
                  'target_compile_definitions(pair PRIVATE F2F_A_LEVEL=3)', 'add_test(NAME pair COMMAND pair)']
        lines += ['add_executable(fmer_queue ble_bridge_queue_test.c)', 'add_test(NAME fmer_queue COMMAND fmer_queue)']
        lines += ['add_executable(fmer_establishment ble_establishment_test.c)',
                  'target_include_directories(fmer_establishment PRIVATE tests/bt/ble_fake)',
                  'target_compile_definitions(fmer_establishment PRIVATE BLE_CENTRAL=3 BLE_DIAG=0)',
                  'add_test(NAME fmer_establishment COMMAND fmer_establishment)']
        bridge = (ROOT / 'firmware/fm1/ble_radio_board.h').read_text(encoding='utf8')
        bridge_signatures = ['BLE_API void ble_app_state(', 'BLE_API void ble_app_midi_in(', 'static int fmer_ble_send(',
                             'static int fmer_ble_set_enabled(',
                             'static void fmer_ble_clear_scan(', 'static int fmer_ble_set_scan(',
                             'static int fmer_ble_disconnect(', 'static int fmer_ble_discoverable(',
                             'static int fmer_ble_find(', 'static int fmer_ble_connect_peer(']
        actual_bridge = '\n'.join(board_function(bridge, signature) for signature in bridge_signatures)
        template = (ROOT / 'tools/tests/ble_pairing_runtime_test.c.in').read_text(encoding='utf8')
        if template.count('@FMER_ACTUAL_HELPERS@') != 1:
            raise ValueError('BLE pairing helper fixture marker changed')
        (stage / 'fmer_pairing.c').write_text(template.replace('@FMER_ACTUAL_HELPERS@', actual_bridge), encoding='utf8')
        report['pairing_helpers'] = {'actual_sha256': hashlib.sha256(actual_bridge.encode()).hexdigest()}
        lines += ['add_executable(fmer_pairing fmer_pairing.c)', 'add_test(NAME fmer_pairing COMMAND fmer_pairing)']
        share = (SOURCE / 'bt/ble/rf_share.h').read_text(encoding='utf8')
        actual_hash = board_function(share, 'static __attribute__((section(".ram_text.rf_probe"),noinline)) uint32_t rf_probe_hash(void) {')
        hash_template = (ROOT / 'tools/tests/ble_rf_integrity_test.c.in').read_text(encoding='utf8')
        if hash_template.count('@FMER_ACTUAL_HASH@') != 1:
            raise ValueError('RF integrity fixture marker changed')
        (stage / 'fmer_rf_integrity.c').write_text(hash_template.replace('@FMER_ACTUAL_HASH@', actual_hash), encoding='utf8')
        report['rf_integrity_helper'] = {'actual_sha256': hashlib.sha256(actual_hash.encode()).hexdigest()}
        lines += ['add_executable(fmer_rf_integrity fmer_rf_integrity.c)', 'add_test(NAME fmer_rf_integrity COMMAND fmer_rf_integrity)',
                  'if(MSVC)', 'target_compile_options(fmer_rf_integrity PRIVATE /UNDEBUG)', 'else()',
                  'target_compile_options(fmer_rf_integrity PRIVATE -UNDEBUG)', 'endif()']
        board = (ROOT / 'firmware/fm1/board.c').read_text(encoding='utf8')
        helper_cases = {
            'power': ['static uint32_t rf_power_raise(', 'static void rf_power_prepare('],
            'dcdc': ['static uint32_t rf_dc_read(', 'static int rf_dc_write(', 'static void rf_dc_prepare('],
        }
        report['power_helpers'] = {}
        for name, signatures in helper_cases.items():
            actual = '\n'.join(board_function(board, signature) for signature in signatures)
            # csync orders target stores; the sequential fake-register host
            # fixture needs no target assembly. All control flow is unchanged.
            host = actual.replace('__asm__ volatile("csync" ::: "memory");', '/* target csync: host fixture */')
            template = (ROOT / f'tools/tests/ble_{name}_test.c.in').read_text(encoding='utf8')
            if template.count('@FMER_ACTUAL_HELPERS@') != 1:
                raise ValueError('Power helper fixture marker changed')
            (stage / f'fmer_{name}.c').write_text(template.replace('@FMER_ACTUAL_HELPERS@', host), encoding='utf8')
            report['power_helpers'][name] = {'actual_sha256': hashlib.sha256(actual.encode()).hexdigest()}
            lines += [f'add_executable(fmer_{name} fmer_{name}.c)', f'add_test(NAME fmer_{name} COMMAND fmer_{name})']
            # Assertions exercise bad readbacks/timeouts and must run in Release.
            lines += ['if(MSVC)', f'target_compile_options(fmer_{name} PRIVATE /UNDEBUG)', 'else()',
                      f'target_compile_options(fmer_{name} PRIVATE -UNDEBUG)', 'endif()']
        (stage / 'CMakeLists.txt').write_text('\n'.join(lines) + '\n', encoding='utf8')
        report['host_only_adaptations'] = adapted
        for name, command in [('configure', [cmake, '-S', str(stage), '-B', str(output / 'build')]),
                              ('build', [cmake, '--build', str(output / 'build'), '--config', 'Release', '-j', '4']),
                              ('test', [ctest, '--test-dir', str(output / 'build'), '-C', 'Release', '--output-on-failure'])]:
            result = subprocess.run(command, capture_output=True, text=True, errors='replace', timeout=300)
            rec = dict(command=command, exit_code=result.returncode, stdout=result.stdout, stderr=result.stderr)
            (output / (name + '.json')).write_text(json.dumps(rec, indent=2) + '\n', encoding='utf8')
            report['commands'].append(dict(name=name, exit_code=result.returncode))
            if result.returncode:
                raise RuntimeError(name + ' failed; inspect ' + str(output / (name + '.json')))
        report['success'] = True
        report['cases'] = len(CASES) + 7
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        report['error'] = str(exc)
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf8')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--cmake', default='cmake')
    parser.add_argument('--ctest', default='ctest')
    args = parser.parse_args()
    result = run(args.out.resolve(), args.cmake, args.ctest)
    print(json.dumps(result))
    raise SystemExit(0 if result['success'] else 1)
