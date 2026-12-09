---
name: cad-render
description: Make an editable Blender scene from CAD meshes and render PNG images or MP4 video.
---

# CAD render

Use Blender 5.2 LTS or 5.3 and FFmpeg. The scene uses CPU Cycles. The official Blender build can also use OptiX. Select the device in Blender before you save the scene.

Use the paths in this document from the repository root. If you copy this skill, replace `skills/cad-render` with the copied skill directory.

## Make a scene

Export each part as an STL file, or export an assembly as a GLB file. Keep the source coordinates for all parts. Use a different file name for each input. The STL file name becomes the object name. GLB object names come from the file.

Set `--scale` to meters per source unit. For example, use `0.001` for millimeters. The script multiplies root transforms by this value. GLB exporters can change units to meters. Examine the export settings before you set the scale.

```bash
blender --factory-startup -b --python-exit-code 1 --python skills/cad-render/scripts/scene.py -- --scale 0.001 --output scene.blend part-a.stl part-b.stl
```

The script makes a camera, a light and a default material. Use a new file name for each scene. Open the Blend file in Blender. Adjust the camera, materials and lights for the model.

## Animate

Use Blender keyframes or the Blender UI. Use coordinates in meters and angles in radians. This example keeps the imported part transform. It moves a pivot, then turns the pivot about its local Z axis.

Copy this example into `animate.py`. Change the object name, pivot coordinates and movement for your model. The pivot coordinates are in world space. The example saves a new Blend file.

```text
import bpy
import math
from pathlib import Path
from mathutils import Vector

output = Path('animation.blend').resolve()
if output.exists():
    raise FileExistsError('Use a new Blend file for the output.')
part = bpy.data.objects['part-a']
pivot = bpy.data.objects.new('pivot', None)
bpy.context.scene.collection.objects.link(pivot)
pivot.location = Vector((0.02, 0.01, 0.0))
bpy.context.view_layer.update()
world = part.matrix_world.copy()
part.parent = pivot
part.matrix_world = world
start = pivot.location.copy()
for frame, distance, angle in [(1, 0, 0), (24, 0.01, 0), (48, 0.01, 45)]:
    pivot.location = start + Vector((0, 0, distance))
    pivot.rotation_euler.z = math.radians(angle)
    pivot.keyframe_insert(data_path='location', frame=frame)
    pivot.keyframe_insert(data_path='rotation_euler', frame=frame)
bpy.ops.wm.save_as_mainfile(filepath=str(output))
```

Run the example from the directory for the output file:

```bash
blender -b scene.blend --python-exit-code 1 --python animate.py
```

The example keeps the rotation constant until frame 24. The example keeps the location constant from frame 24 to frame 48. Set interpolation to linear for constant speed. For movement in the opposite direction, add the same poses in the opposite sequence at subsequent frames.

## Render

The render tool uses the camera, frame settings, engine and device in the Blend file. It uses a temporary directory for frames. Use a new file name for the output. The output volume must support hard links. Use image dimensions divisible by two for H.264 video.

```bash
uv run skills/cad-render/scripts/render.py scene.blend image.png --frame 1
uv run skills/cad-render/scripts/render.py animation.blend motion.mp4 --start 1 --end 48 --fps 24
```

Set `PATH` to select the installed Blender and FFmpeg executables. The tool disables script execution in the Blend file. Use `--threads 1` to set a Blender thread limit. The tool renders each frame in the range, regardless of the scene frame step. The MP4 frame range includes the start and end frames. The `--fps` value sets the video rate. Set the same frame rate in Blender if the animation uses time-dependent simulation. The tool renders each frame before FFmpeg encodes the video. Keep the Blend file for subsequent changes.
