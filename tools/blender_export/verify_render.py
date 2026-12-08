"""
Визуальная проверка экспортированных GLB: импортирует models/<id>/model.glb в пустую сцену
(тем же путём, что и любой сторонний glTF-загрузчик) и рендерит EEVEE-превью
в начальном кадре и (для анимированных) в середине клипа.

    blender -b --factory-startup -P verify_render.py -- <models_dir> <out_dir> [id ...]
"""
import math
import os
import sys

import bpy
import mathutils

args = sys.argv[sys.argv.index('--') + 1:]
MODELS, OUT = args[0], args[1]
ONLY = set(args[2:])
os.makedirs(OUT, exist_ok=True)


def setup_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    try:
        sc.render.engine = 'BLENDER_EEVEE_NEXT'
    except Exception:
        sc.render.engine = 'BLENDER_EEVEE'
    sc.render.resolution_x = 640
    sc.render.resolution_y = 480
    sc.render.film_transparent = False
    world = bpy.data.worlds.new('W')
    world.use_nodes = True
    bg = world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value = (0.8, 0.78, 0.75, 1)
    bg.inputs[1].default_value = 1.0
    sc.world = world
    sun = bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', 'SUN'))
    sun.data.energy = 3.0
    sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(30))
    sc.collection.objects.link(sun)
    return sc


def frame_camera(sc, objs):
    mn = mathutils.Vector((1e9, 1e9, 1e9))
    mx = -mn
    for o in objs:
        if o.type != 'MESH':
            continue
        for c in o.bound_box:
            w = o.matrix_world @ mathutils.Vector(c)
            mn = mathutils.Vector(map(min, mn, w))
            mx = mathutils.Vector(map(max, mx, w))
    center = (mn + mx) / 2
    radius = (mx - mn).length / 2
    cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
    cam.data.lens = 50
    sc.collection.objects.link(cam)
    d = radius / math.sin(math.radians(17)) * 1.05
    yaw, pitch = math.radians(-30), math.radians(18)
    cam.location = center + mathutils.Vector((math.sin(yaw) * math.cos(pitch) * d * -1,
                                             -math.cos(yaw) * math.cos(pitch) * d,
                                             math.sin(pitch) * d))
    cam.rotation_euler = (center - cam.location).to_track_quat('-Z', 'Y').to_euler()
    sc.camera = cam
    return [round(v, 3) for v in (mx - mn)]


ids = sorted(d for d in os.listdir(MODELS) if os.path.isfile(os.path.join(MODELS, d, 'model.glb')))
for pid in ids:
    if ONLY and pid not in ONLY:
        continue
    sc = setup_scene()
    bpy.ops.import_scene.gltf(filepath=os.path.join(MODELS, pid, 'model.glb'))
    objs = [o for o in sc.objects if o.type == 'MESH']
    dims = frame_camera(sc, objs)
    frames = [sc.frame_start]
    if bpy.data.actions:
        end = max(int(a.frame_range[1]) for a in bpy.data.actions)
        frames.append(max(sc.frame_start, end // 2))
    for i, f in enumerate(frames):
        sc.frame_set(f)
        sc.render.filepath = os.path.join(OUT, f'{pid}_{"start" if i == 0 else "mid"}.png')
        bpy.ops.render.render(write_still=True)
    print('[verify]', pid, 'meshes', len(objs), 'dims', dims, 'actions', len(bpy.data.actions), flush=True)
