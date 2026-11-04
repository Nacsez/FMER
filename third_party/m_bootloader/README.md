# Source-built recovery helper

This is the unchanged RAM flash-loader subset from
[`jvitkauskas/m-bootloader`](https://github.com/jvitkauskas/m-bootloader/tree/64b74d009e6d21fe85ca60754b7c01d438214804),
commit `64b74d009e6d21fe85ca60754b7c01d438214804`, by Julius Vitkauskas.
It retains its MIT license. `PROVENANCE.json` pins every source file by SHA256,
Git blob and length. No stock firmware, private dump, vendor RAM executable,
bootloader replacement or upstream build script is included.

FMER compiles only `core.c`, `platform.c`, `display.c`, `runtime.c`, `loader.c`
and `loader_target.c` with the pinned external pi32v2 compiler. Unused bootloader
functions are discarded. The resulting helper executes in RAM at `0x01C20000`,
using the ROM's existing USB-storage callbacks and stack. No runtime archives
are linked. Source and notices accompany any distributed helper.

Build offline with:

```
python tools/build_rom_source.py --toolchain <pinned-pi32-directory> --out <new-directory>
```

For a source-tree Companion run, copy that build's `loader.bin` to
`recovery/rom-source-loader.bin`. The generated binary is not checked into the
source repository. The expected SHA256 is
`7286e044586ba693d0c3bacd4a05aa44cee090dd30c085caebe0db8421000794`;
Companion refuses a different reader before entering recovery.

To build a portable package, pass
`--recovery-helper <new-directory>/loader.bin` to
`tools/build_companion_portable.py`. It checks the same pin and includes the
reader, this corresponding source, provenance and MIT notice. End users of the
portable ZIP do not install Python, a compiler or a separate recovery helper.

The source helper implements writes. FMER's reader profile remains strictly
read-only; a separate migration writer permits only an immutable, reviewed
sector sequence after checking the entire live flash against its double backup.
Neither profile exposes efuse, arbitrary RAM or display commands. The helper
initializes single-bit flash access and changes
the recognized ROM clock to 96 MHz; this is not a production audio power test.
Do not install or upload it through an unknown running RAM program. Qualification
requires fresh ROM entry, complete code verification, exact device identity,
bounded commands and independent full-read comparisons.

An uploaded helper is not a firmware installation. Readback qualification does
not establish write, interrupted-update recovery, or general V16 compatibility.
See `docs/release/INSTALLATION_736.md` for the current product boundary and the
guided migration/backup workflow. Hardware investigation records remain in the
maintainer's private workspace.
