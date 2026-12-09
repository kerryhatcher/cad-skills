# CanMod AA tray render

This demo uses the generated AA tray and the original connector. The source files use millimeters. The scene uses meters. The scene script scales the mesh by `0.001`.

## Inputs

Copy the two render inputs from these paths relative to `CAD_models` into `out/canmod/source/`. This output directory is ignored by Git. The source fit test is evidence for the motion. The render scripts do not use the test file.

| File | SHA-256 |
| --- | --- |
| `src/hcprint_cad/canmod/assemblies/trays/aa-tray.xbf` | `2b3bdc0f4f8e6a75fa1629a589b8b2cc140703fdaed510d42b4ce9f9ae7dd087` |
| `build/aa.step` | `85522792d1c82e2293c8fadb503de42b700ec33d239a0e01d9396e04a70e3865` |
| `tests/test_locking_socket.py` | `9d0f7c265a4b0dcc739de8636e1819f533fec9b6d4763f29e0be1c3f7f201f7d` |

The XBF contains two solids. The script selects the solid with the smaller X dimension for the connector. Its longest cylindrical face has an axis at X = 82 mm and Y = 99 mm. The script moves this axis to the scene origin. It moves the connector up by 3.7 mm for the seated pose. The generated tray has its socket axis at the origin. The XBF tray is not used in the render.

## Motion and fit

The source test uses a 3.7 mm seat and a clockwise 45-degree turn. Both source socket tests passed. Separate exact-solid tests against `aa.step` found zero overlap at entry offsets of 25, 6, 3 and 0 mm. The tests found no overlap at clockwise turns of 10, 20, 30, 40 and 45 degrees. At 45 degrees, a 5 mm lift of the connector alone gave 15.6908 mm³ of intersection. This result indicates retention.

The connector starts 25 mm above the seated pose. The locked tray lifts by 25 mm. These distances make the motion clear. The tray and connector move together during the lift. The reverse follows the same path. The scene uses linear interpolation. The render script compares each frame transform with its mirror about frame 85. It stops if a matrix component differs by more than `1e-6`. The sampled fit tests do not prove clearance at each position between samples. The render does not simulate deformation or load.

## Make the render

Use the Blender 5.2.5 release with OptiX and FFmpeg. Run these commands from the repository root. Set `BLENDER` to the path of that Blender executable. Put `aa-tray.xbf` and `aa.step` in `$OUT/source`. The scene uses procedural materials and meshes.

```sh
OUT="$PWD/out/canmod"
BLENDER=/path/to/blender-5.2.5/blender
uv run examples/canmod-render/export.py "$OUT/source" "$OUT" --check-fit
"$BLENDER" --factory-startup -b -t 6 --python-exit-code 1 --python examples/canmod-render/scene.py -- "$OUT"
"$BLENDER" -b "$OUT/canmod.blend" -t 6 --python-exit-code 1 --python examples/canmod-render/render.py -- "$OUT"
uv run examples/canmod-render/encode.py "$OUT"
```

The scene script writes the editable Blend and a 1920 × 1080 still. The Blend contains the meshes and procedural materials. It has no external asset files. The animation script renders frames 1 to 65 at 1280 × 720. The encode script copies frame 65 for the hold. It copies frames 64 to 1 in reverse order. Then it makes an H.264 MP4 at 24 frames per second. The still uses 64 Cycles samples. The animation uses 16 samples and denoising. To resume a stopped render, add the next frame number after `$OUT` in the animation command.
