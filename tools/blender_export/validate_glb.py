"""
Независимая структурная проверка всех GLB коллекции (без Blender и без 3D-движка).

    python3 tools/blender_export/validate_glb.py

Для каждого models/<id>/model.glb (и model_lite.glb) проверяет по спецификации glTF 2.0:
  * заголовок GLB, длины и выравнивание чанков JSON/BIN, корректный UTF-8 JSON;
  * asset.version = 2.0, отсутствие внешних URI (модель самодостаточна) и обязательных расширений;
  * bufferView/accessor не выходят за пределы буфера, типы и количество компонентов;
  * индексы треугольников меньше числа вершин, POSITION имеет min/max, нормали и UV есть;
  * текстуры: изображение встроено (bufferView + mimeType PNG/JPEG), сигнатура PNG/JPEG верна;
  * материалы, меши, узлы, сэмплеры анимаций ссылаются на существующие объекты; время ключей растёт;
  * сверяет клипы с каталогом и пишет инвентаризацию в tools/blender_export/logs/inventory.json.
"""
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.abspath(os.path.join(HERE, '..', '..'))
COMP_SIZE = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}
NCOMP = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT2': 4, 'MAT3': 9, 'MAT4': 16}
FMT = {5121: 'B', 5123: 'H', 5125: 'I', 5126: 'f'}


def check(path):
    errs, warns = [], []
    data = open(path, 'rb').read()
    if len(data) < 20 or data[:4] != b'glTF':
        return {'errors': ['нет сигнатуры glTF']}
    ver, length = struct.unpack_from('<II', data, 4)
    if ver != 2:
        errs.append(f'версия GLB {ver}')
    if length != len(data):
        errs.append(f'длина в заголовке {length} != размер файла {len(data)}')
    jl, jt = struct.unpack_from('<II', data, 12)
    if jt != 0x4E4F534A:
        errs.append('первый чанк не JSON')
    if jl % 4:
        errs.append('JSON-чанк не выровнен на 4 байта')
    try:
        js = json.loads(data[20:20 + jl].decode('utf-8'))
    except Exception as e:
        return {'errors': errs + [f'JSON: {e}']}
    off = 20 + jl
    binbuf = b''
    if off < len(data):
        bl, bt = struct.unpack_from('<II', data, off)
        if bt != 0x004E4942:
            errs.append('второй чанк не BIN')
        binbuf = data[off + 8:off + 8 + bl]
        if len(binbuf) != bl:
            errs.append('BIN-чанк обрезан')
    if js.get('asset', {}).get('version') != '2.0':
        errs.append('asset.version != 2.0')
    if js.get('extensionsRequired'):
        errs.append(f"обязательные расширения: {js['extensionsRequired']}")
    for b in js.get('buffers', []):
        if 'uri' in b:
            errs.append(f"внешний буфер {b['uri']}")
        elif b['byteLength'] > len(binbuf):
            errs.append('buffer.byteLength больше BIN-чанка')
    for i, bv in enumerate(js.get('bufferViews', [])):
        if bv.get('byteOffset', 0) + bv['byteLength'] > len(binbuf):
            errs.append(f'bufferView {i} за пределами буфера')
    acc = js.get('accessors', [])
    for i, a in enumerate(acc):
        if a.get('componentType') not in COMP_SIZE or a.get('type') not in NCOMP:
            errs.append(f'accessor {i}: неверный тип')
            continue
        if 'bufferView' not in a:
            continue
        bv = js['bufferViews'][a['bufferView']]
        elem = COMP_SIZE[a['componentType']] * NCOMP[a['type']]
        stride = bv.get('byteStride') or elem
        need = a.get('byteOffset', 0) + stride * (a['count'] - 1) + elem
        if need > bv['byteLength']:
            errs.append(f'accessor {i} выходит за bufferView')

    def read(i):
        a = acc[i]
        bv = js['bufferViews'][a['bufferView']]
        n = NCOMP[a['type']]
        f = FMT[a['componentType']]
        size = COMP_SIZE[a['componentType']]
        stride = bv.get('byteStride') or size * n
        base = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
        return [struct.unpack_from('<' + f * n, binbuf, base + k * stride) for k in range(a['count'])]

    tris = 0
    has_uv = has_normal = 0
    prims = 0
    mats = js.get('materials', [])
    for mi, m in enumerate(js.get('meshes', [])):
        for p in m['primitives']:
            prims += 1
            at = p['attributes']
            if 'POSITION' not in at:
                errs.append(f'mesh {mi}: нет POSITION')
                continue
            pa = acc[at['POSITION']]
            if 'min' not in pa or 'max' not in pa:
                errs.append(f'mesh {mi}: у POSITION нет min/max')
            has_normal += 'NORMAL' in at
            has_uv += 'TEXCOORD_0' in at
            if 'material' in p and p['material'] >= len(mats):
                errs.append(f'mesh {mi}: ссылка на несуществующий материал')
            if 'indices' in p:
                ia = acc[p['indices']]
                tris += ia['count'] // 3
                idx = read(p['indices'])
                mx = max(v[0] for v in idx) if idx else 0
                if mx >= pa['count']:
                    errs.append(f'mesh {mi}: индекс {mx} >= числа вершин {pa["count"]}')
    if prims and has_normal < prims:
        warns.append(f'нормали есть у {has_normal}/{prims} примитивов')

    imgs = js.get('images', [])
    for i, im in enumerate(imgs):
        if 'uri' in im:
            errs.append(f'внешнее изображение {im["uri"]}')
            continue
        bv = js['bufferViews'][im['bufferView']]
        head = binbuf[bv.get('byteOffset', 0):bv.get('byteOffset', 0) + 4]
        mt = im.get('mimeType')
        if mt == 'image/png' and head != b'\x89PNG':
            errs.append(f'image {i}: не PNG')
        elif mt == 'image/jpeg' and head[:2] != b'\xff\xd8':
            errs.append(f'image {i}: не JPEG')
        elif mt not in ('image/png', 'image/jpeg'):
            errs.append(f'image {i}: неподдерживаемый mimeType {mt}')
    for t in js.get('textures', []):
        if t.get('source', 0) >= len(imgs):
            errs.append('texture ссылается на несуществующее изображение')
    textured = sum(1 for m in mats if 'baseColorTexture' in m.get('pbrMetallicRoughness', {}))
    if textured and prims and has_uv == 0:
        errs.append('есть текстуры, но нет UV')

    nodes = js.get('nodes', [])
    for n in nodes:
        if 'mesh' in n and n['mesh'] >= len(js.get('meshes', [])):
            errs.append('узел ссылается на несуществующий меш')
        for c in n.get('children', []):
            if c >= len(nodes):
                errs.append('несуществующий дочерний узел')
    clips = []
    for an in js.get('animations', []):
        dur = 0.0
        for ch in an['channels']:
            if ch['target'].get('node', 0) >= len(nodes):
                errs.append(f'клип {an.get("name")}: несуществующий узел')
        for s in an['samplers']:
            times = [t[0] for t in read(s['input'])]
            if any(b < a for a, b in zip(times, times[1:])):
                errs.append(f'клип {an.get("name")}: время ключей не возрастает')
            if acc[s['output']]['count'] != len(times) * (3 if s.get('interpolation') == 'CUBICSPLINE' else 1):
                errs.append(f'клип {an.get("name")}: число значений не совпадает с числом ключей')
            dur = max(dur, times[-1] if times else 0)
        clips.append({'name': an.get('name', ''), 'duration_sec': round(dur, 2), 'channels': len(an['channels'])})

    pos = [acc[p['attributes']['POSITION']] for m in js.get('meshes', []) for p in m['primitives'] if 'POSITION' in p['attributes']]
    return {
        'errors': errs, 'warnings': warns,
        'bytes': len(data), 'meshes': len(js.get('meshes', [])), 'nodes': len(nodes),
        'materials': len(mats), 'materials_textured': textured,
        'images': [im.get('mimeType') for im in imgs], 'triangles': tris,
        'uv_primitives': f'{has_uv}/{prims}', 'animations': clips,
        'extensionsUsed': js.get('extensionsUsed', []),
        'has_position_bounds': all('min' in p for p in pos),
    }


def main():
    models = []
    with open(os.path.join(HERE, 'models.txt'), encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#'):
                models.append(line.split())
    catalog = {}
    cat_path = os.path.join(PROJ, 'catalog', 'furniture_catalog.json')
    if os.path.exists(cat_path):
        catalog = {p['id']: p for p in json.load(open(cat_path, encoding='utf-8'))['products']}
    inv, bad = [], 0
    for code, pid, cat in models:
        row = {'code': code, 'id': pid}
        for name in ('model.glb', 'model_lite.glb'):
            path = os.path.join(PROJ, 'models', pid, name)
            if not os.path.exists(path):
                if name == 'model.glb':
                    row['model.glb'] = {'errors': ['файл отсутствует']}
                continue
            row[name] = check(path)
        m = row['model.glb']
        if pid in catalog:
            want = catalog[pid]['animations']
            got = [c['name'] for c in m.get('animations', [])]
            if sorted(want) != sorted(got):
                m.setdefault('errors', []).append(f'каталог заявляет клипы {want}, в файле {got}')
            if catalog[pid]['model']['path'] != f'{pid}/model.glb':
                m.setdefault('errors', []).append('путь к модели в каталоге не совпадает с папкой товара')
        elif catalog:
            m.setdefault('errors', []).append('товара нет в каталоге')
        errs = m.get('errors', []) + row.get('model_lite.glb', {}).get('errors', [])
        bad += bool(errs)
        inv.append(row)
        clips = ', '.join(f"{c['name']} {c['duration_sec']}с" for c in m.get('animations', [])) or '—'
        print(f"{'OK ' if not errs else 'ERR'} {code:12s} {m.get('bytes', 0) / 1e6:6.2f} МБ  tris={m.get('triangles', 0):7d}  "
              f"mat={m.get('materials', 0):2d} tex={m.get('materials_textured', 0):2d} img={len(m.get('images', []))} "
              f"uv={m.get('uv_primitives', '')}  клипы: {clips}" + (f"  !! {errs}" if errs else ''))
    os.makedirs(os.path.join(HERE, 'logs'), exist_ok=True)
    with open(os.path.join(HERE, 'logs', 'inventory.json'), 'w', encoding='utf-8') as f:
        json.dump(inv, f, ensure_ascii=False, indent=1)
    print(f'\nпроверено: {len(inv)}, с ошибками: {bad}')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
