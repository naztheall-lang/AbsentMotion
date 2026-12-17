# xoMotion · Android live playback tests

This repository builds a modified Android editor from [AbsentMotion 5.6.3](https://github.com/Comett1225/AbsentMotion/tree/1c01bb3a1b6dc88f4d6a475220108c8c515f114b). The changes cover the mobile interface, video decoding, preview buffering, frame pacing and the timeline. The main test target is the Honor X7a.

**Development branch.** The ARM64 build runs as a compile check. The workflow deliberately withholds phone downloads while frame timing and input response fail the release criteria.

## Live preview

New Android installations use the original clips, the project frame rate and full preview resolution. Full resolution refers to the viewport on the device. The export screen still controls output size and frame rate. Automatic preview copies and background pre-rendering default to off.

Hold **Play** and tap **Use original quality** to switch existing settings in one step. This stops playback, clears the current preview render and requests original media. The button reads **Original quality** with the project rate when these settings are active. The displayed rate is the target. The optional FPS display counts distinct preview times submitted by the renderer.

Manual preview resolution, playback caps and section rendering remain available. The live performance tests disable all three shortcuts. They check source timestamps as well as composition frame times so that an animated layer cannot conceal an outdated video frame.

xoMotion installs separately as `app.xomotion.editor`. Keep earlier installations until you have exported your projects and opened the copies in xoMotion. Use **Import project** for XML or .absproj files. Keep the original media available in case the editor asks to locate it.

## Verification

The [Android workflow](.github/workflows/xomotion.yml) prepares the pinned upstream checkout and applies the X7a scripts followed by `xo_dispatch.py`. That script loads `xo_watch.py`, `xo_pixels.py`, `xo_live.py` and the earlier revisions. It checks the shader hashes before using their sampling equations. The workflow compiles Android x86-64 and ARM64, then runs the x86-64 build on Android 14 emulators with software graphics.

- [First full-quality run](https://github.com/naztheall-lang/AbsentMotion/actions/runs/50095396968) tests live playback with the new decoder and graphics scheduling.
- [Effect and pixel checks](https://github.com/naztheall-lang/AbsentMotion/actions/runs/50096061605) add closer-first Glow distance sampling and tighter bounds for RGB Split, Circular Ripple, Raster Transform and Rays. The five-effect and shake tests also compare two rendered frames per scene against the unmodified effect path on the same device. The comparison happens outside the live timing window.
- The dispatch tests check the source timestamp returned by the hardware decoder and give pending video uploads one turn on the graphics thread before drawing. The interface test delays a separate message queue and verifies that stall detection recovers without requesting a stack from another thread. The cut30 control uses the same video and shapes as edit30 with the five filters removed for measurement only.
- Run `python3 check_live_filters.py source` from the repository root with a patched checkout in `source`, Python 3 and a C++20 compiler. This checks 400,000 distance results and 1,200,000 shader coordinates. It does not need Android or a GPU.

A failed frame test blocks endorsement even if the build compiles. Software emulation cannot measure the frame rate or thermals of a physical Honor X7a. The benchmark media are synthetic. The launcher photo and signing credentials are private and excluded from this repository.

## Attribution

Based on AbsentMotion by the AbsentMotion authors, https://github.com/Comett1225/AbsentMotion

Copyright 2026 The AbsentMotion authors. See [NOTICE](NOTICE), the [upstream license](https://github.com/Comett1225/AbsentMotion/blob/v5.6.3/LICENSE) and [third-party notices](https://github.com/Comett1225/AbsentMotion/blob/v5.6.3/THIRD_PARTY_NOTICES.md).
