# Basic smoke test
Blender 5.2.2 LTS, Windows, background factory startup, one CPU thread.
- Register add-on: pass.
- Synthetic grayscale 16 x 16 gradient image, Height input, mesh density 64: FINISHED with 4,096 mesh vertices and the expected height attribute.
- Unregister: pass.
This is a minimal local smoke test, not a speed benchmark or compatibility certification. No artist assets were used.

## English localization (1.1.2)
Re-ran clean-background registration, English RNA labels/tooltips, 64 x 64 relief generation (4,096 vertices), new Depth socket and legacy socket depth update, and unregister on Blender 5.2.2. Passed.
