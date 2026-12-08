"""Подставляет в README.md таблицу 30 моделей из catalog/furniture_catalog.json и logs/inventory.json."""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.abspath(os.path.join(HERE, '..', '..'))
cat = json.load(open(os.path.join(PROJ, 'catalog', 'furniture_catalog.json'), encoding='utf-8'))['products']
inv = {r['id']: r for r in json.load(open(os.path.join(HERE, 'logs', 'inventory.json'), encoding='utf-8'))}
rows = ['| № | Товар | Код в коллекции | Файл модели | Формат | Размер | Треугольники | Анимация (клипы) |',
        '|---|---|---|---|---|---|---|---|']
for i, p in enumerate(cat, 1):
    m = inv[p['id']]['model.glb']
    clips = ', '.join(f"«{c['name']}» {c['duration_sec']:g} с" for c in m['animations']) or 'нет'
    rows.append(f"| {i} | {p['name']} | {p['code']} | `models/{p['model']['path']}` | GLB | "
                f"{m['bytes'] / 1e6:.1f} МБ | {m['triangles']:,}".replace(',', ' ') + f" | {clips} |")
table = '\n'.join(rows)
path = os.path.join(PROJ, 'README.md')
s = open(path, encoding='utf-8').read()
start = s.find('<!-- MODEL_TABLE -->')
if start >= 0:
    end = s.index('<!-- /MODEL_TABLE -->') + len('<!-- /MODEL_TABLE -->')
    s = s[:start] + '<!-- MODEL_TABLE -->\n' + table + '\n<!-- /MODEL_TABLE -->' + s[end:]
else:
    s = s.replace('__MODEL_TABLE__', '<!-- MODEL_TABLE -->\n' + table + '\n<!-- /MODEL_TABLE -->')
open(path, 'w', encoding='utf-8').write(s)
print('README: таблица на', len(cat), 'моделей')
