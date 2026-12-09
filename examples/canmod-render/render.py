import bpy
import os
import sys

args = sys.argv[sys.argv.index('--') + 1:]
root = args[0]
scene = bpy.context.scene
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'OPTIX'
prefs.get_devices()
for device in prefs.devices:
    device.use = device.type == 'OPTIX'
scene.cycles.device = 'GPU'
scene.cycles.samples = 16
for frame in range(1, 86):
    scene.frame_set(frame)
    first = [obj.matrix_world.copy() for obj in (bpy.data.objects['Tray'], bpy.data.objects['Connector'])]
    scene.frame_set(170-frame)
    second = [obj.matrix_world.copy() for obj in (bpy.data.objects['Tray'], bpy.data.objects['Connector'])]
    error = max(abs(a[i][j] - b[i][j]) for a,b in zip(first,second) for i in range(4) for j in range(4))
    if error > 1e-6:
        raise ValueError(f'The mirrored frame {frame} has an error of {error}.')
print('Mirrored transforms: maximum error less than 1e-6', flush=True)
os.makedirs(os.path.join(root, 'frames'), exist_ok=True)
scene.frame_start = int(args[1]) if len(args) > 1 else 1
scene.frame_end = 65
scene.render.filepath = os.path.join(root, 'frames', 'frame_')
bpy.ops.render.render(animation=True)
