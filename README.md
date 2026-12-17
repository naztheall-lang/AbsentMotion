# xoMotion for Android

This repository builds a modified Android editor from [AbsentMotion 5.6.3](https://github.com/Comett1225/AbsentMotion/tree/1c01bb3a1b6dc88f4d6a475220108c8c515f114b). The changes cover the mobile interface, video decoding, preview buffering, frame pacing and the timeline. The main test target is the Honor X7a.

## Editing

xoMotion installs separately as `app.xomotion.editor`. Keep earlier installations until you have exported your projects and opened the copies in xoMotion. Use **Import project** for XML or .absproj files. Keep the original media available in case the editor asks to locate it.

Hold **Play** to open Playback, or use the frame-rate button in the preview panel.

- **Live frame rate** limits live preview requests. Keeping a 60 fps project at 60 fps and previewing at 30 fps preserves its project timing. Choose the output rate independently on the export screen.
- **Preview resolution** controls detail while moving. On the X7a the default is Half. The editor requests a full-size view and original video detail after you stop. Use Full if you prefer a sharper moving preview. This costs more GPU time.
- **Buffer next 2s** and **Buffer next 5s** render from the playhead. If the live rate divides the project rate evenly, the buffer uses that rate. For a 60 fps edit the 30 fps setting prepares 60 frames for a two-second section. Choose **Project** to buffer every frame. The number of seconds describes the span of the edit. Preparation time depends on the hardware and the effects. Play the buffered section again to use the prepared frames.
- **Show preview FPS** counts distinct preview timestamps displayed by the editor. It is an estimate and cannot measure the phone's physical display refresh rate.

## Builds and checks

The [Android workflow](.github/workflows/xomotion.yml) checks the upstream commit, applies the X7a scripts in order, then applies `xo_cadence.py`. That script loads `xo_timeline.py`, `xo_studio.py`, `xo_buffer.py` and `xomotion.py` in dependency order. The older X7a workflows produce earlier builds.

The ARM64 artifact is an unsigned build template with a placeholder launcher image. Set `XO_PHOTO` to a local WebP file before applying the scripts to use a custom icon. Keep the image and private signing keys outside the repository. Build with `-PamTest=true` for the xoMotion package and label. The workflow contains the complete SDK, native build, Gradle and alignment commands.

The x86-64 emulator uses generated media. The suite measures live playback, cache preparation, cached playback, scrubbing and property changes. Each report records measured frame misses separately from render calls. Inspect the job results and logs even when compilation succeeds. These emulators use software graphics and cannot certify frame timing on a physical handset. Heavy effects can still drop frames.

## Attribution

Based on AbsentMotion by the AbsentMotion authors, https://github.com/Comett1225/AbsentMotion

Copyright 2026 The AbsentMotion authors. See [NOTICE](NOTICE), the [upstream license](https://github.com/Comett1225/AbsentMotion/blob/v5.6.3/LICENSE) and [third-party notices](https://github.com/Comett1225/AbsentMotion/blob/v5.6.3/THIRD_PARTY_NOTICES.md).
