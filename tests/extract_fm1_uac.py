"""Extract the real pinned/staged USB ring paths, without USB MMIO access."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
import build_fm1_candidate as build
from extract_fm1_storage_board import block

root, destination = map(Path, sys.argv[1:])
destination.mkdir(parents=True, exist_ok=True)
original = (build.FELUCCA/'firmware/src/usb.c').read_bytes()
for name, raw in [('original', original), ('current', build.brand_usb(original))]:
    source = raw.decode('utf8')
    data = source[source.index('#define UA_N '):source.index('\n#endif', source.index('#define UA_N '))]
    data = data.replace('_Static_assert', 'static_assert')
    # Host compiler adaptation only; function bodies and arithmetic are exact.
    data = data.replace('__attribute__((aligned(4)))', '')
    functions = ['static void uac_stream(', 'static __attribute__((noinline)) void uac_render_start(',
                 'static inline int32_t uac_s16(', 'static __attribute__((noinline)) void uac_tap(',
                 'static uint32_t uac_packet(']
    if 'static void uac_pause(' in source:
        functions.append('static void uac_pause(')
    data += '\n'+'\n'.join(block(source, marker) for marker in functions)
    data = data.replace('__attribute__((noinline)) ', '')
    (destination/f'{name}_uac.inc').write_text(data, encoding='utf8')
