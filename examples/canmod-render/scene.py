import bpy
import math
import os
import sys
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:]
root = args[0]
preview = 'preview' in args
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'GPU'
scene.cycles.samples = 12 if preview else 32
scene.cycles.use_denoising = True
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'OPTIX'
prefs.get_devices()
for device in prefs.devices:
    device.use = device.type == 'OPTIX'
scene.render.resolution_x = 640 if preview else 1280
scene.render.resolution_y = 360 if preview else 720
scene.render.resolution_percentage = 100
scene.render.fps = 24
scene.frame_start = 1
scene.frame_end = 169
scene.world.color = (0.17, 0.17, 0.17)
scene.view_settings.view_transform = 'AgX'

def material(name, color, roughness=0.4, metallic=0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = (*color, 1)
    shader.inputs['Roughness'].default_value = roughness
    shader.inputs['Metallic'].default_value = metallic
    return mat

def mesh(name, mat):
    bpy.ops.wm.stl_import(filepath=os.path.join(root, name + '.stl'))
    obj = bpy.context.object
    obj.name = name.capitalize()
    for vertex in obj.data.vertices:
        vertex.co *= 0.001
    obj.data.materials.append(mat)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj

green = material('Tray | forest green', (0.075, 0.16, 0.105), .32)
cream = material('Connector | warm ivory', (0.7, 0.59, 0.42), .32)
tray = mesh('tray', green)
connector = mesh('connector', cream)

# Each pose after frame 85 mirrors the pose before frame 85.
bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'
poses = [(1,.025,0,0), (25,0,0,0), (45,0,-45,0), (65,0,-45,.025), (85,0,-45,.025), (105,0,-45,.025), (125,0,-45,0), (145,0,0,0), (169,.025,0,0)]
for frame, gap, angle, lift in poses:
    tray.location.z = lift
    tray.keyframe_insert(data_path='location', frame=frame)
    connector.location.z = gap + lift
    connector.rotation_euler.z = math.radians(angle)
    connector.keyframe_insert(data_path='location', frame=frame)
    connector.keyframe_insert(data_path='rotation_euler', frame=frame)

wood = material('Table | oak', (.32,.17,.075), .52)
nodes = wood.node_tree.nodes
links = wood.node_tree.links
shader = nodes.get('Principled BSDF')
tex = nodes.new('ShaderNodeTexNoise')
tex.inputs['Scale'].default_value = 3.5
tex.inputs['Detail'].default_value = 3
tex.inputs['Roughness'].default_value = .65
mapping = nodes.new('ShaderNodeVectorMath')
mapping.operation = 'MULTIPLY'
mapping.inputs[1].default_value = (4, 120, 5)
coord = nodes.new('ShaderNodeTexCoord')
links.new(coord.outputs['Generated'], mapping.inputs[0])
links.new(mapping.outputs[0], tex.inputs['Vector'])
ramp = nodes.new('ShaderNodeValToRGB')
ramp.color_ramp.elements[0].color = (.16,.069,.025,1)
ramp.color_ramp.elements[1].color = (.43,.24,.105,1)
links.new(tex.outputs['Fac'], ramp.inputs[0])
links.new(ramp.outputs[0], shader.inputs['Base Color'])
bump = nodes.new('ShaderNodeBump')
bump.inputs['Strength'].default_value = .13
bump.inputs['Distance'].default_value = .0003
links.new(tex.outputs['Fac'], bump.inputs['Height'])
links.new(bump.outputs[0], shader.inputs['Normal'])
bpy.ops.mesh.primitive_cube_add(size=1, location=(0,0,-.012))
table = bpy.context.object
table.name = 'Oak table'
table.dimensions = (1.5,1.5,.024)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
table.data.materials.append(wood)

# A ceramic cup gives scale and a quiet background.
ceramic = material('Cup | clay', (.58,.32,.19), .5)
vertices = []
faces = []
segments = 64
for radius, z in ((.023, .002), (.023, .045), (.019, .045), (.019, .006)):
    for i in range(segments):
        angle = 2 * math.pi * i / segments
        vertices.append((-.13 + radius * math.cos(angle), .10 + radius * math.sin(angle), z))
for ring in range(3):
    for i in range(segments):
        j = (i + 1) % segments
        faces.append((ring*segments+i, ring*segments+j, (ring+1)*segments+j, (ring+1)*segments+i))
faces.append(tuple(reversed(range(3*segments, 4*segments))))
mesh_data = bpy.data.meshes.new('Cup mesh')
mesh_data.from_pydata(vertices, [], faces)
mesh_data.update()
cup = bpy.data.objects.new('Ceramic cup', mesh_data)
bpy.context.collection.objects.link(cup)
cup.data.materials.append(ceramic)
for polygon in cup.data.polygons:
    polygon.use_smooth = True
bev = cup.modifiers.new('Soft rim', 'BEVEL')
bev.width = .001
bev.segments = 3
bpy.ops.mesh.primitive_torus_add(major_segments=48, minor_segments=12, location=(-.157,.10,.025), major_radius=.012, minor_radius=.003, rotation=(math.pi/2,0,0))
bpy.context.object.name = 'Cup handle'
bpy.context.object.data.materials.append(ceramic)
for polygon in bpy.context.object.data.polygons:
    polygon.use_smooth = True

def point(obj, target):
    obj.rotation_euler = (Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()

def light(name, loc, energy, dimension, target):
    bpy.ops.object.light_add(type='AREA', location=loc)
    obj = bpy.context.object
    obj.name = name
    obj.data.energy = energy
    obj.data.shape = 'DISK'
    obj.data.size = dimension
    point(obj,target)
light('Window light', (-.22,-.28,.45), 8, .38, (0,0,0))
light('Soft fill', (.3,.18,.32), 4, .3, (0,0,.02))
bpy.ops.object.camera_add(location=(.26,-.36,.25))
camera = bpy.context.object
camera.name = 'Camera'
point(camera,(0,0,.045))
camera.data.type = 'ORTHO'
camera.data.ortho_scale = .28
scene.camera = camera
scene.render.image_settings.file_format = 'PNG'
scene.frame_set(85)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(root, 'canmod.blend'))
if not preview:
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.cycles.samples = 64
scene.render.filepath = os.path.join(root, 'preview.png' if preview else 'canmod.png')
bpy.ops.render.render(write_still=True)
