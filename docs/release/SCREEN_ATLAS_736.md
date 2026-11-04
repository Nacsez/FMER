# FMER 736 screen atlas

The [PNG overview](media/fmer736-screen-sheet.png) and
[PDF overview](media/fmer736-screen-sheet.pdf) show 62 views from the actual
FMER736 renderer, including six Bluetooth states. Values and musical contents
are illustrative fixtures. These are software captures, not photographs of the
instrument or evidence of audio, radio, power or hardware qualification.

The complete atlas includes the overview, individual screens and ten readable
topic sheets. The reviewed atlas archive is
`FMER-736-r2-Screen-Atlas-E.zip`, SHA-256:

```text
3b1d5c737176b8258daea1b94d284989307b2c0025de1769f4f91c542f69ea31
```

The release attachment may use a shorter distribution filename; the manifest
inside retains the captured file hashes and renderer-source pins. The PNG and
PDF here are byte-for-byte copies from that atlas. Earlier 734/735 images remain
separate historical material.

`tools/feature_capture.cpp` and `tests/fm1_ui_tests.cpp` generate the 240-pixel
frames; `tools/build_screen_sheet.py` arranges the labeled sheets without
redrawing the firmware interface. The atlas manifest pins those generators,
`firmware/fm1/ui.h` and `firmware/fm1/panel_model.h`. Source hashes match the final
736 revision 2 interface. Browser checks found no text overflow or script errors.

Original FMER artwork and documentation are GPL-3.0-only. See
[Artwork](ARTWORK.md) and the repository license/notices for attribution.
