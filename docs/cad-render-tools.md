# CAD render tools

Use Blender in background mode. Use its Python API to add parts, materials, a camera, lights, and keyframes to the scene. Save the scene as a Blender file. Use the same scene for a PNG image and an animation.

| Option | Use in cad-skills |
| --- | --- |
| Blender and Cycles | Use for product images and video frames. Cycles works on the CPU and on supported GPUs. |
| Blender and EEVEE | Use for previews if a test frame renders correctly. |
| The `bpy` wheel | Use when a Python program must load Blender as a module. The wheel works with specified Python versions. |
| Blendify and shader tools | Use when many scenes use the same setup. The skill uses the Blender Python API directly. |
| OpenUSD | Use for scene interchange with other programs. Use a renderer to make images from the USD stage. |
| Mitsuba 3 | Use for Python or XML scene files. The project must supply its own animation and video tools. |
| MoonRay and LuisaRender | Use when a project must have a different path tracer. These tools add scene conversion and animation setup to the process. |

Use GLB for an assembly with named parts. Move the parts independently in Blender. For STL, export one mesh for each part. Specify the unit. Keep the source CAD files for dimensions and fit. Measure a known dimension in Blender because the exporter can change the scale.

Use STEP or XBF as the CAD source when it includes the necessary solids. Export the meshes from the CAD software. Then import the meshes into Blender. Use materials, a camera angle, and lights that show the parts that move.

Use FFmpeg to make an H.264 MP4 from numbered PNG files. Use the same frame rate in Blender and FFmpeg. Save the PNG sequence to a permanent folder if you must keep complete frames after a render stops.

The system Blender 5.3.0 rendered a test image with Cycles on the CPU. It gave errors in the GPU and EEVEE tests. The Blender 5.2.5 LTS release from blender.org rendered the test image with Cycles and OptiX on the RTX 3060.

## Sources

- [Blender command-line arguments](https://docs.blender.org/manual/en/5.2/advanced/command_line/arguments.html)
- [Blender as a Python module](https://docs.blender.org/api/main/info_advanced_blender_as_bpy.html)
- [Cycles render settings](https://docs.blender.org/manual/en/5.2/render/cycles/render_settings/index.html)
- [CadQuery import and export](https://cadquery.readthedocs.io/en/latest/importexport.html)
- [FFmpeg image sequence format](https://ffmpeg.org/ffmpeg-formats.html#image2)
- [Blendify](https://github.com/ptrvilya/blendify)
- [OpenUSD linear units](https://openusd.org/release/api/group___usd_geom_linear_units__group.html)
- [Mitsuba scene format](https://mitsuba.readthedocs.io/en/stable/src/key_topics/scene_format.html)
- [MoonRay](https://github.com/OpenMoonRay/openmoonray)
- [LuisaRender](https://github.com/LuisaGroup/LuisaRender)
- [glTF coordinate system and units](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#coordinate-system-and-units)
