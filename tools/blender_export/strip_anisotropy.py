"""Убирает KHR_materials_anisotropy из уже экспортированных GLB (то же делает export_glb.py при новом экспорте)."""
import glob, json, os, struct
HERE = os.path.dirname(os.path.abspath(__file__))
n = 0
for path in sorted(glob.glob(os.path.join(HERE, '..', '..', 'models', '*', 'model*.glb'))):
    d = open(path, 'rb').read()
    jl = struct.unpack_from('<I', d, 12)[0]
    js = json.loads(d[20:20 + jl].decode('utf-8'))
    binchunk = d[20 + jl:]
    if 'KHR_materials_anisotropy' not in js.get('extensionsUsed', []):
        continue
    for m in js.get('materials', []):
        m.get('extensions', {}).pop('KHR_materials_anisotropy', None)
        if 'extensions' in m and not m['extensions']:
            del m['extensions']
    js['extensionsUsed'] = [e for e in js['extensionsUsed'] if e != 'KHR_materials_anisotropy']
    j = json.dumps(js, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    while len(j) % 4:
        j += b' '
    total = 12 + 8 + len(j) + len(binchunk)
    with open(path, 'wb') as f:
        f.write(struct.pack('<4sII', b'glTF', 2, total))
        f.write(struct.pack('<II', len(j), 0x4E4F534A))
        f.write(j)
        f.write(binchunk)
    n += 1
print('обновлено файлов:', n)
