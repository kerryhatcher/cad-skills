# Run with Blender: blender -b -t 1 --python scene.py -- <arguments>
import argparse
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def arguments():
    parser = argparse.ArgumentParser()
    parser.add_argument('--scale', type=float, required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('inputs', nargs='+')
    return parser.parse_args(sys.argv[sys.argv.index('--') + 1:])


def import_part(path, scale):
    before = set(bpy.data.objects)
    stl = path.suffix.lower() == '.stl'
    if stl:
        bpy.ops.wm.stl_import(filepath=str(path))
    else:
        bpy.ops.import_scene.gltf(filepath=str(path))
    imported = set(bpy.data.objects) - before
    roots = [obj for obj in imported if obj.parent not in imported]
    meshes = [obj for obj in imported if obj.type == 'MESH']
    if not meshes:
        raise ValueError(f'No mesh in {path.name}. Use a file with a mesh.')
    if stl and len(meshes) == 1:
        meshes[0].name = path.stem
    for root in roots:
        root.location *= scale
        root.scale *= scale
    return meshes


def part_bounds(parts):
    bpy.context.view_layer.update()
    corners = [obj.matrix_world @ Vector(corner) for obj in parts for corner in obj.bound_box]
    low = Vector(tuple(min(v[i] for v in corners) for i in range(3)))
    high = Vector(tuple(max(v[i] for v in corners) for i in range(3)))
    center = (low + high) / 2
    span = max(high - low)
    if not math.isfinite(span) or span <= 0:
        raise ValueError('The mesh has no dimensions. Use a mesh with dimensions.')
    return center, span


def main():
    args = arguments()
    if not math.isfinite(args.scale) or args.scale <= 0:
        raise ValueError('Use a scale greater than zero.')
    inputs = [Path(p).resolve(strict=True) for p in args.inputs]
    if any(p.suffix.lower() not in ('.stl', '.glb') for p in inputs):
        raise ValueError('Use STL or GLB files.')
    if len({p.stem for p in inputs}) != len(inputs):
        raise ValueError('Use a different file name for each part.')
    output = Path(args.output).resolve()
    if output.suffix.lower() != '.blend' or output in inputs or output.exists():
        raise ValueError('Use a new Blend file for the output.')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    parts = [obj for path in inputs for obj in import_part(path, args.scale)]
    center, span = part_bounds(parts)
    material = bpy.data.materials.new('Part material')
    material.diffuse_color = (0.34, 0.48, 0.62, 1)
    material.use_nodes = True
    material.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value = material.diffuse_color
    for obj in parts:
        if not obj.data.materials:
            obj.data.materials.append(material)
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 32
    scene.render.resolution_x = 960
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.world.color = (0.25, 0.25, 0.25)
    bpy.ops.object.camera_add(location=center + Vector((1.8, -2.4, 1.6)) * span)
    camera = bpy.context.object
    camera.name = 'Camera'
    camera.rotation_euler = (center - camera.location).to_track_quat('-Z', 'Y').to_euler()
    camera.data.type = 'ORTHO'
    camera.data.ortho_scale = span * 2.2
    camera.data.clip_start = span * 0.01
    camera.data.clip_end = span * 100
    scene.camera = camera
    bpy.ops.object.light_add(type='AREA', location=center + Vector((1, -1, 2)) * span)
    light = bpy.context.object
    light.name = 'Key light'
    light.rotation_euler = (center - light.location).to_track_quat('-Z', 'Y').to_euler()
    light.data.energy = 500 * span * span
    light.data.shape = 'DISK'
    light.data.size = 2 * span
    output.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output))


if __name__ == '__main__':
    main()
