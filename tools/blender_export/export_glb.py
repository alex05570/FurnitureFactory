"""
Экспорт одной модели коллекции FURNITURE_COLLECTION_30_MODELS из .blend в GLB для Android-приложения.

Запуск (это делает export_all.bat):
    blender -b --factory-startup <model>.blend -P export_glb.py -- <Code> <product_id> <out_dir>

Что делает скрипт (исходный .blend НЕ сохраняется и не изменяется):
  1. Берёт объекты модели — корень <Code>_ROOT и всех потомков (студия, свет и камеры не экспортируются).
  2. Проверяет, есть ли у модели настоящая анимация: сравнивает мировые матрицы деталей
     в разных кадрах таймлайна (ключи без движения анимацией не считаются).
  3. Кривые (кант, трубки) переводит в полигональные сетки — glTF хранит только меши.
  4. Материалы коллекции процедурные (ноды Voronoi/Noise/Wave), glTF их не поддерживает.
     Поэтому для деталей с процедурными материалами строится общая UV-развёртка
     (Smart UV Project + упаковка островов) и в Cycles запекается цвет (Base Color)
     в один атлас модели; для «венской сетки» дополнительно запекается альфа-канал.
     PBR-параметры (шероховатость, металл, sheen, прозрачность стекла, свечение LED)
     сохраняются как параметры материала glTF.
  5. Экспортирует GLB (+Y вверх, метры, модификаторы применены). Анимации — одним клипом
     на весь таймлайн; для диванов добавляется обратный клип «Складывание»
     (те же ключи в обратном порядке — это не новая анимация, а реальное движение назад).
  6. Для тяжёлых моделей (> 100 тыс. треугольников) дополнительно пишет model_lite.glb
     с уровнем Subdivision Surface на 1 меньше — для слабых телефонов.
  7. Реимпортирует результат в пустую сцену и пишет отчёт export_report.json.
"""
import bpy
import json
import math
import os
import struct
import sys
import time
import traceback

import mathutils

T0 = time.time()
LOG = []


def log(*a):
    s = ' '.join(str(x) for x in a)
    print('[export]', s, flush=True)
    LOG.append(s)


ARGS = sys.argv[sys.argv.index('--') + 1:]
CODE, PRODUCT_ID, OUT_DIR = ARGS[0], ARGS[1], ARGS[2]
os.makedirs(OUT_DIR, exist_ok=True)

CATEGORY = {
    'Sofa': 'SOFAS', 'Armchair': 'ARMCHAIRS', 'Table': 'TABLES',
    'Dresser': 'DRESSERS', 'Wardrobe': 'WARDROBES', 'Chair': 'CHAIRS',
}[CODE.split('_')[0]]

# Имена клипов (показываются в приложении)
CLIP_NAMES = {
    'SOFAS': 'Раскладывание',
    'TABLES': 'Подъём столешницы',
    'DRESSERS': 'Открыть и закрыть',
    'WARDROBES': 'Открыть и закрыть',
    'ARMCHAIRS': 'Трансформация',
    'CHAIRS': 'Трансформация',
}
REVERSE_CLIP_NAME = {'SOFAS': 'Складывание'}

LITE_TRIANGLES = 100_000
HAS_ALPHA = False

report = {
    'code': CODE, 'id': PRODUCT_ID, 'category': CATEGORY,
    'blender': bpy.app.version_string, 'source_blend': bpy.data.filepath,
    'ok': False, 'errors': [], 'warnings': [],
}


# ---------------------------------------------------------------- утилиты

def bsdf_of(mat):
    if mat is None or mat.node_tree is None:
        return None
    nt = mat.node_tree
    out = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output), None) \
        or next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'), None)
    if out and out.inputs['Surface'].is_linked:
        n = out.inputs['Surface'].links[0].from_node
        if n.type == 'BSDF_PRINCIPLED':
            return n
    return next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)


def sock(node, *names):
    for n in names:
        s = node.inputs.get(n)
        if s is not None:
            return s
    return None


def is_procedural_link(s):
    return s is not None and s.is_linked and s.links[0].from_node.type != 'TEX_IMAGE'


def setup_cycles(sc):
    dev = 'CPU'
    if not os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'use_gpu.txt')):
        # по умолчанию — CPU: запекание цвета быстрое, а сбой драйвера видеокарты
        # (CUDA «Illegal address» при занятом GPU) не должен ронять экспорт
        try:
            bpy.context.preferences.addons['cycles'].preferences.compute_device_type = 'NONE'
        except Exception:
            pass
        sc.render.engine = 'CYCLES'
        sc.cycles.device = 'CPU'
        sc.cycles.samples = 8
        try:
            sc.cycles.use_denoising = False
        except Exception:
            pass
        return 'CPU'
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        for t in ('OPTIX', 'CUDA', 'HIP', 'ONEAPI', 'METAL'):
            try:
                prefs.compute_device_type = t
            except Exception:
                continue
            try:
                prefs.refresh_devices()
            except Exception:
                try:
                    prefs.get_devices()
                except Exception:
                    pass
            if [d for d in prefs.devices if d.type == t]:
                for d in prefs.devices:
                    d.use = (d.type == t)
                dev = t
                break
    except Exception as e:
        log('GPU setup failed:', e)
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'GPU' if dev != 'CPU' else 'CPU'
    sc.cycles.samples = 8
    try:
        sc.cycles.use_denoising = False
    except Exception:
        pass
    return dev


def bake(**kw):
    """Запекание с откатом на CPU: при сбое видеокарты (CUDA/OptiX) повторяем на процессоре."""
    sc = bpy.context.scene
    try:
        bpy.ops.object.bake(**kw)
    except RuntimeError as e:
        if sc.cycles.device != 'GPU':
            raise
        msg = str(e).splitlines()[0] if str(e) else type(e).__name__
        report['warnings'].append(f'GPU-запекание не удалось ({msg}) — повтор на CPU')
        log('GPU bake failed, retry on CPU:', msg)
        sc.cycles.device = 'CPU'
        bpy.ops.object.bake(**kw)


def world_bbox(objs, depsgraph):
    mn = [1e9] * 3
    mx = [-1e9] * 3
    for o in objs:
        if o.type != 'MESH':
            continue
        ev = o.evaluated_get(depsgraph)
        for c in ev.bound_box:
            w = ev.matrix_world @ mathutils.Vector(c)
            for i in range(3):
                mn[i] = min(mn[i], w[i])
                mx[i] = max(mx[i], w[i])
    return mn, mx


def select_only(objs, active=None):
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    if objs:
        bpy.context.view_layer.objects.active = active or objs[0]


# ---------------------------------------------------------------- 1. объекты модели

def collect_model_objects():
    root = bpy.data.objects.get(f'{CODE}_ROOT')
    if root is None:
        raise RuntimeError(f'Не найден корневой объект {CODE}_ROOT')
    objs = [root] + list(root.children_recursive)
    keep = []
    for o in objs:
        if o.type not in ('MESH', 'CURVE', 'FONT', 'SURFACE', 'EMPTY'):
            continue
        if o.hide_render:
            continue
        keep.append(o)
    # объекты должны быть видимы в слое просмотра, иначе их нельзя выделить/экспортировать
    for lc in bpy.context.view_layer.layer_collection.children:
        def walk(l):
            l.exclude = False
            l.hide_viewport = False
            for c in l.children:
                walk(c)
        walk(lc)
    for o in keep:
        o.hide_viewport = False
        try:
            o.hide_set(False)
        except Exception:
            pass
    return root, keep


# ---------------------------------------------------------------- 2. проверка анимации

def detect_motion(objs):
    sc = bpy.context.scene
    f0, f1 = sc.frame_start, sc.frame_end
    keyed = [o.name for o in objs if o.animation_data and (o.animation_data.action or o.animation_data.drivers)]
    if f1 <= f0 or not keyed:
        sc.frame_set(f0)
        return {'keyed_objects': keyed, 'moving_parts': [], 'frames': [f0, f1]}
    frames = sorted(set([f0] + [int(f0 + (f1 - f0) * k / 12) for k in range(1, 13)]))
    base = {}
    sc.frame_set(f0)
    for o in objs:
        base[o.name] = o.matrix_world.copy()
    moving = set()
    for f in frames[1:]:
        sc.frame_set(f)
        for o in objs:
            if o.type == 'EMPTY':
                continue
            m0, m1 = base[o.name], o.matrix_world
            dt = (m0.translation - m1.translation).length
            dr = m0.to_quaternion().rotation_difference(m1.to_quaternion()).angle
            if dt > 0.001 or dr > math.radians(0.5):
                moving.add(o.name)
    sc.frame_set(f0)
    return {'keyed_objects': keyed, 'moving_parts': sorted(moving), 'frames': [f0, f1]}


# ---------------------------------------------------------------- 3. кривые -> меши

def curves_to_mesh(objs):
    curves = [o for o in objs if o.type in ('CURVE', 'FONT', 'SURFACE')]
    if not curves:
        return 0
    select_only(curves)
    bpy.ops.object.convert(target='MESH')
    return len(curves)


# ---------------------------------------------------------------- 4. запекание

def prepare_and_bake(meshes):
    mats = []
    for o in meshes:
        for s in o.material_slots:
            if s.material and s.material not in mats:
                mats.append(s.material)

    procedural_color = set()
    procedural_alpha = set()
    for m in mats:
        b = bsdf_of(m)
        if b is None:
            report['warnings'].append(f'Материал {m.name}: нет Principled BSDF')
            continue
        if is_procedural_link(sock(b, 'Base Color')):
            procedural_color.add(m.name)
        if is_procedural_link(sock(b, 'Alpha')):
            procedural_alpha.add(m.name)
    need = procedural_color | procedural_alpha
    bake_objs = [o for o in meshes if o.data.polygons and any(s.material and s.material.name in need for s in o.material_slots)]
    info = {
        'materials': [m.name for m in mats],
        'procedural_materials': sorted(need),
        'alpha_materials': sorted(procedural_alpha),
        'bake_objects': len(bake_objs),
        'atlas': None,
    }
    if not bake_objs:
        cleanup_materials(mats, None, set(), set())
        return info

    # --- UV: одна общая развёртка для всех запекаемых деталей
    seen = set()
    for o in bake_objs:
        me = o.data
        if me.name in seen:
            continue
        seen.add(me.name)
        while len(me.uv_layers):
            me.uv_layers.remove(me.uv_layers[0])
        me.uv_layers.new(name='UVMap')
    select_only(bake_objs)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    try:
        bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.002,
                                 area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    except TypeError:
        bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.002)
    try:
        bpy.ops.uv.select_all(action='SELECT')
    except Exception:
        pass
    try:
        bpy.ops.uv.average_islands_scale()
    except Exception as e:
        report['warnings'].append(f'average_islands_scale: {e}')
    try:
        bpy.ops.uv.pack_islands(rotate=True, margin=0.004)
    except Exception as e:
        report['warnings'].append(f'pack_islands: {e}')
    bpy.ops.object.mode_set(mode='OBJECT')

    # --- размер атласа по площади поверхности
    area = 0.0
    for o in bake_objs:
        sx, sy, sz = o.matrix_world.to_scale()
        k = abs(sx * sy * sz) ** (2.0 / 3.0)
        area += sum(p.area for p in o.data.polygons) * k
    size = 1024 if area < 1.5 else 2048
    info['atlas'] = {'size': size, 'surface_m2': round(area, 2)}

    sc = bpy.context.scene
    info['bake_device'] = setup_cycles(sc)
    bk = sc.render.bake
    bk.margin = 8
    bk.use_clear = True
    try:
        bk.target = 'IMAGE_TEXTURES'
    except Exception:
        pass

    atlas = bpy.data.images.new(f'{PRODUCT_ID}_basecolor', size, size, alpha=bool(procedural_alpha))
    atlas.colorspace_settings.name = 'sRGB'
    bake_mats = []
    for o in bake_objs:
        for s in o.material_slots:
            if s.material and s.material not in bake_mats:
                bake_mats.append(s.material)
    temp_nodes = {}
    for m in bake_mats:
        nt = m.node_tree
        n = nt.nodes.new('ShaderNodeTexImage')
        n.image = atlas
        n.name = n.label = 'GLTF_BAKE'
        n.location = (-200, -700)
        for x in nt.nodes:
            x.select = False
        n.select = True
        nt.nodes.active = n
        temp_nodes[m.name] = n

    select_only(bake_objs)
    t = time.time()
    bake(type='DIFFUSE', pass_filter={'COLOR'}, margin=8, use_clear=True)
    info['bake_color_sec'] = round(time.time() - t, 1)

    if procedural_alpha:
        # альфа «венской сетки»: временно выводим маску через Emission и запекаем EMIT
        alpha_img = bpy.data.images.new(f'{PRODUCT_ID}_alpha', size, size, alpha=False)
        alpha_img.colorspace_settings.name = 'Non-Color'
        saved = []
        for m in bake_mats:
            nt = m.node_tree
            temp_nodes[m.name].image = alpha_img
            out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
            old = out.inputs['Surface'].links[0].from_socket if out.inputs['Surface'].is_linked else None
            em = nt.nodes.new('ShaderNodeEmission')
            b = bsdf_of(m)
            a = sock(b, 'Alpha')
            if a.is_linked:
                nt.links.new(a.links[0].from_socket, em.inputs['Color'])
            else:
                v = a.default_value
                em.inputs['Color'].default_value = (v, v, v, 1)
            nt.links.new(em.outputs[0], out.inputs['Surface'])
            saved.append((m, out, old, em))
        select_only(bake_objs)
        bake(type='EMIT', margin=8, use_clear=True)
        for m, out, old, em in saved:
            nt = m.node_tree
            if old is not None:
                nt.links.new(old, out.inputs['Surface'])
            nt.nodes.remove(em)
            temp_nodes[m.name].image = atlas
        # переносим маску в альфа-канал атласа
        import numpy as np
        px = np.empty(size * size * 4, dtype=np.float32)
        ap = np.empty(size * size * 4, dtype=np.float32)
        atlas.pixels.foreach_get(px)
        alpha_img.pixels.foreach_get(ap)
        px[3::4] = ap[0::4]
        atlas.pixels.foreach_set(px)
        atlas.update()
        bpy.data.images.remove(alpha_img)

    info['bake_device_used'] = sc.cycles.device
    atlas.pack()
    cleanup_materials(mats, atlas, procedural_color, procedural_alpha, temp_nodes)
    return info


def cleanup_materials(mats, atlas, proc_color, proc_alpha, temp_nodes=None):
    """Заменяет процедурные связи на текстуру атласа; удаляет то, что glTF не понимает (bump и т.п.)."""
    temp_nodes = temp_nodes or {}
    for m in mats:
        nt = m.node_tree
        b = bsdf_of(m)
        if b is None:
            continue
        img = temp_nodes.get(m.name)
        uses_atlas = m.name in proc_color or m.name in proc_alpha
        for s in b.inputs:
            for l in list(s.links):
                if l.from_node.type != 'TEX_IMAGE':
                    nt.links.remove(l)
        if img is not None and uses_atlas:
            img.name = img.label = 'Atlas'
            if m.name in proc_color:
                nt.links.new(img.outputs['Color'], sock(b, 'Base Color'))
                sock(b, 'Base Color').default_value = (1, 1, 1, 1)
            # если в атласе есть альфа (венская сетка), подключаем её всем материалам атласа:
            # там, где сетки нет, альфа = 1, а экспортёр запишет один RGBA-атлас вместо двух копий
            if proc_alpha:
                nt.links.new(img.outputs['Alpha'], sock(b, 'Alpha'))
                try:
                    m.blend_method = 'CLIP'
                except Exception:
                    pass
        elif img is not None:
            nt.nodes.remove(img)


# ---------------------------------------------------------------- 5. экспорт GLB

def gltf_props():
    try:
        return {p.identifier for p in bpy.ops.export_scene.gltf.get_rna_type().properties}
    except Exception:
        return set()


def export_glb(path, objs, animated):
    props = gltf_props()
    want = dict(
        filepath=path,
        export_format='GLB',
        use_selection=True,
        use_visible=False,
        export_apply=True,
        export_yup=True,
        export_texcoords=True,
        export_normals=True,
        export_tangents=False,
        export_materials='EXPORT',
        # JPEG — компактнее; PNG — только если в атласе есть альфа-канал (венская сетка)
        export_image_format='AUTO' if HAS_ALPHA else 'JPEG',
        export_jpeg_quality=90,
        export_image_quality=90,
        export_cameras=False,
        export_lights=False,
        export_extras=False,
        export_skins=False,
        export_morph=False,
        export_draco_mesh_compression_enable=False,
        export_animations=bool(animated),
        export_animation_mode='SCENE',
        export_anim_scene_split_object=False,
        export_frame_range=True,
        export_force_sampling=True,
        export_frame_step=1,
        export_optimize_animation_size=False,
        export_anim_single_armature=False,
        export_nla_strips=False,
        export_current_frame=False,
    )
    kw = {k: v for k, v in want.items() if not props or k in props}
    dropped = sorted(set(want) - set(kw))
    if dropped:
        report['warnings'].append('Параметры экспортёра не поддерживаются этой версией: ' + ', '.join(dropped))
    sc = bpy.context.scene
    sc.frame_set(sc.frame_start)
    select_only(objs)
    bpy.ops.export_scene.gltf(**kw)


# ---------------------------------------------------------------- GLB: чтение/запись и пост-обработка

def read_glb(path):
    with open(path, 'rb') as f:
        data = f.read()
    magic, ver, length = struct.unpack_from('<4sII', data, 0)
    if magic != b'glTF' or ver != 2:
        raise RuntimeError('не GLB 2.0')
    jl, jt = struct.unpack_from('<II', data, 12)
    js = json.loads(data[20:20 + jl].decode('utf-8'))
    off = 20 + jl
    binbuf = b''
    if off + 8 <= len(data):
        bl, bt = struct.unpack_from('<II', data, off)
        binbuf = data[off + 8:off + 8 + bl]
    return js, bytearray(binbuf)


def write_glb(path, js, binbuf):
    while len(binbuf) % 4:
        binbuf += b'\x00'
    if js.get('buffers'):
        js['buffers'][0]['byteLength'] = len(binbuf)
    j = json.dumps(js, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    while len(j) % 4:
        j += b' '
    total = 12 + 8 + len(j) + (8 + len(binbuf) if binbuf else 0)
    with open(path, 'wb') as f:
        f.write(struct.pack('<4sII', b'glTF', 2, total))
        f.write(struct.pack('<II', len(j), 0x4E4F534A))
        f.write(j)
        if binbuf:
            f.write(struct.pack('<II', len(binbuf), 0x004E4942))
            f.write(binbuf)


COMP = {5126: ('f', 4), 5125: ('I', 4), 5123: ('H', 2), 5121: ('B', 1), 5122: ('h', 2), 5120: ('b', 1)}
NCOMP = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}


def read_accessor(js, binbuf, idx):
    a = js['accessors'][idx]
    bv = js['bufferViews'][a['bufferView']]
    fmt, size = COMP[a['componentType']]
    n = NCOMP[a['type']]
    stride = bv.get('byteStride') or size * n
    base = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
    out = []
    for i in range(a['count']):
        out.append(list(struct.unpack_from('<' + fmt * n, binbuf, base + i * stride)))
    return out


def append_accessor(js, binbuf, rows, type_, mn=None, mx=None):
    while len(binbuf) % 4:
        binbuf += b'\x00'
    off = len(binbuf)
    for r in rows:
        binbuf += struct.pack('<' + 'f' * len(r), *r)
    js['bufferViews'].append({'buffer': 0, 'byteOffset': off, 'byteLength': len(binbuf) - off})
    acc = {'bufferView': len(js['bufferViews']) - 1, 'componentType': 5126, 'count': len(rows), 'type': type_}
    if mn is not None:
        acc['min'] = mn
        acc['max'] = mx
    js['accessors'].append(acc)
    return len(js['accessors']) - 1


def postprocess(path, animated):
    js, binbuf = read_glb(path)
    anims = js.get('animations', [])
    clip_info = []
    if animated and anims:
        # все анимации таймлайна — в один клип (на случай, если экспортёр разбил их по объектам)
        merged = {'name': CLIP_NAMES[CATEGORY], 'channels': [], 'samplers': []}
        seen = set()
        for an in anims:
            for ch in an['channels']:
                key = (ch['target'].get('node'), ch['target']['path'])
                if key in seen:
                    continue
                seen.add(key)
                merged['samplers'].append(an['samplers'][ch['sampler']])
                merged['channels'].append({'sampler': len(merged['samplers']) - 1, 'target': ch['target']})
        js['animations'] = [merged]

        rev = REVERSE_CLIP_NAME.get(CATEGORY)
        if rev and all(s.get('interpolation', 'LINEAR') in ('LINEAR', 'STEP') for s in merged['samplers']):
            tmin = min(js['accessors'][s['input']]['min'][0] for s in merged['samplers'])
            tmax = max(js['accessors'][s['input']]['max'][0] for s in merged['samplers'])
            back = {'name': rev, 'channels': [], 'samplers': []}
            cache = {}
            for ch in merged['channels']:
                s = merged['samplers'][ch['sampler']]
                if s['input'] not in cache:
                    times = [r[0] for r in read_accessor(js, binbuf, s['input'])]
                    new_t = [[tmin + tmax - t] for t in reversed(times)]
                    cache[s['input']] = append_accessor(js, binbuf, new_t, 'SCALAR',
                                                        [new_t[0][0]], [new_t[-1][0]])
                vals = read_accessor(js, binbuf, s['output'])
                acc = js['accessors'][s['output']]
                out_idx = append_accessor(js, binbuf, list(reversed(vals)), acc['type'])
                back['samplers'].append({'input': cache[s['input']], 'output': out_idx,
                                         'interpolation': s.get('interpolation', 'LINEAR')})
                back['channels'].append({'sampler': len(back['samplers']) - 1, 'target': ch['target']})
            js['animations'].append(back)
    elif not animated:
        js.pop('animations', None)

    for an in js.get('animations', []):
        dur = max(js['accessors'][s['input']]['max'][0] for s in an['samplers'])
        clip_info.append({'name': an['name'], 'duration_sec': round(dur, 3), 'channels': len(an['channels'])})

    # «венская сетка»: маска с жёсткой границей
    for m in js.get('materials', []):
        if m.get('alphaMode') == 'BLEND' and 'baseColorTexture' in m.get('pbrMetallicRoughness', {}):
            m['alphaMode'] = 'MASK'
            m['alphaCutoff'] = 0.5
    # анизотропия (брашированная латунь) требует касательных и в мобильном рендере даёт артефакты —
    # металл остаётся металлом с той же шероховатостью, убираем только это расширение
    for m in js.get('materials', []):
        m.get('extensions', {}).pop('KHR_materials_anisotropy', None)
        if 'extensions' in m and not m['extensions']:
            del m['extensions']
    if 'extensionsUsed' in js:
        js['extensionsUsed'] = [e for e in js['extensionsUsed'] if e != 'KHR_materials_anisotropy']
    js.setdefault('asset', {})['extras'] = {'source': f'FURNITURE_COLLECTION_30_MODELS/{CODE}.blend', 'productId': PRODUCT_ID}
    write_glb(path, js, binbuf)

    tris = 0
    for mesh in js.get('meshes', []):
        for p in mesh['primitives']:
            if 'indices' in p:
                tris += js['accessors'][p['indices']]['count'] // 3
    return {
        'bytes': os.path.getsize(path),
        'meshes': len(js.get('meshes', [])),
        'nodes': len(js.get('nodes', [])),
        'materials': len(js.get('materials', [])),
        'textures': len(js.get('textures', [])),
        'images': [{'mimeType': i.get('mimeType'), 'name': i.get('name')} for i in js.get('images', [])],
        'triangles': tris,
        'animations': clip_info,
        'extensionsUsed': js.get('extensionsUsed', []),
        'extensionsRequired': js.get('extensionsRequired', []),
    }


# ---------------------------------------------------------------- 7. реимпорт

def reimport_check(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    dg = bpy.context.evaluated_depsgraph_get()
    mn, mx = world_bbox(meshes, dg)
    textured = 0
    for m in bpy.data.materials:
        if m.node_tree and any(n.type == 'TEX_IMAGE' and n.image for n in m.node_tree.nodes):
            textured += 1
    return {
        'mesh_objects': len(meshes),
        'materials': len(bpy.data.materials),
        'materials_with_texture': textured,
        'images': len(bpy.data.images),
        'actions': len(bpy.data.actions),
        # Blender Z-up: X — ширина, Y — глубина, Z — высота
        'dims_m': [round(mx[i] - mn[i], 3) for i in range(3)],
        'min_z': round(mn[2], 4),
    }


# ---------------------------------------------------------------- main

def main():
    sc = bpy.context.scene
    root, objs = collect_model_objects()
    names = [o.name for o in objs]
    report['objects'] = len(objs)
    report['frames'] = [sc.frame_start, sc.frame_end]
    report['fps'] = sc.render.fps

    motion = detect_motion(objs)
    animated = len(motion['moving_parts']) > 0
    report['animation_check'] = motion
    report['has_animation'] = animated
    log('animated:', animated, 'moving parts:', len(motion['moving_parts']))

    report['curves_converted'] = curves_to_mesh(objs)
    objs = [bpy.data.objects[n] for n in names if n in bpy.data.objects]
    meshes = [o for o in objs if o.type == 'MESH']
    report['mesh_objects'] = len(meshes)

    t = time.time()
    global HAS_ALPHA
    report['bake'] = prepare_and_bake(meshes)
    HAS_ALPHA = bool(report['bake'].get('alpha_materials'))
    log('bake done in', round(time.time() - t, 1), 's', report['bake'].get('atlas'))

    full = os.path.join(OUT_DIR, 'model.glb')
    export_glb(full, objs, animated)
    report['model'] = postprocess(full, animated)
    log('model.glb', report['model']['bytes'], 'bytes', report['model']['triangles'], 'tris')

    if report['model']['triangles'] > LITE_TRIANGLES:
        changed = 0
        for o in meshes:
            for md in o.modifiers:
                if md.type == 'SUBSURF' and md.levels > 0:
                    md.levels -= 1
                    md.render_levels = max(0, md.render_levels - 1)
                    changed += 1
        if changed:
            lite = os.path.join(OUT_DIR, 'model_lite.glb')
            export_glb(lite, objs, animated)
            report['model_lite'] = postprocess(lite, animated)
            log('model_lite.glb', report['model_lite']['bytes'], 'bytes', report['model_lite']['triangles'], 'tris')
    else:
        stale = os.path.join(OUT_DIR, 'model_lite.glb')
        if os.path.exists(stale):
            os.remove(stale)

    report['reimport'] = reimport_check(full)
    report['ok'] = True


try:
    main()
except Exception as e:
    report['errors'].append(f'{type(e).__name__}: {e}')
    report['traceback'] = traceback.format_exc()
    log('FAILED', e)
finally:
    report['seconds'] = round(time.time() - T0, 1)
    report['log'] = LOG
    with open(os.path.join(OUT_DIR, 'export_report.json'), 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    print('[export] DONE', CODE, 'ok' if report['ok'] else 'FAILED', flush=True)
