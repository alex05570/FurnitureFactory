"""
Сборка каталога магазина из коллекции FURNITURE_COLLECTION_30_MODELS.

    python3 tools/blender_export/build_catalog.py <путь к FURNITURE_COLLECTION_30_MODELS>

Берёт:
  * models.txt                         — код модели → id товара;
  * models/<id>/export_report.json     — результат экспорта из Blender: файл, формат, РЕАЛЬНЫЕ анимационные клипы;
  * <коллекция>/_meta/<Code>.json      — название, тип, концепция, габариты из документации модели;
  * <коллекция>/RENDERS/<CAT>/<Code>_hero.png — рендер модели → превью карточки models/<id>/preview.jpg;
  * таблица COMMERCE ниже               — то, чего нет в модели: цена, цвет, состав для покупателя, наличие.

Пишет catalog/furniture_catalog.json. Вес не указывается: по 3D-модели его определить нельзя.
"""
import json
import os
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.abspath(os.path.join(HERE, '..', '..'))
COLL = sys.argv[1] if len(sys.argv) > 1 else os.path.join(PROJ, '..', '..', 'FURNITURE_COLLECTION_30_MODELS', 'FURNITURE_COLLECTION_30_MODELS')

CAT_ART = {'SOFAS': 'SF', 'ARMCHAIRS': 'AC', 'TABLES': 'TB', 'DRESSERS': 'DR', 'WARDROBES': 'WR', 'CHAIRS': 'CH'}
MANUFACTURER = 'Furniture Factory, Россия'

# Коммерческие данные (цена, цвет, состав для покупателя, короткое описание, наличие, популярность).
# Материалы перечислены по описанию материалов самой модели (_meta/<Code>.json → materials).
COMMERCE = {
    'Sofa_01': dict(price=124990, color='Молочный', material='Ткань', short='Мягкий трёхместный диван-еврокнижка в молочном букле',
                    details='Букле молочное с бежевым кантом, ножки — натуральный дуб с латунной вставкой', pop=99, popular=True,
                    features=['Механизм «еврокнижка»', 'Спальное место', 'Букле']),
    'Sofa_02': dict(price=149990, color='Карамельный', material='Велюр', short='Низкий диван с выкатным механизмом в карамельном велюре',
                    details='Велюр карамельный и песочный, накладки из тёмного ореха, латунные детали', pop=93, popular=True,
                    features=['Выкатной механизм', 'Подъёмная платформа', 'Велюр']),
    'Sofa_03': dict(price=89990, color='Песочный', material='Велюр', short='Компактный диван-кровать клик-кляк без подлокотников',
                    details='Велюр песочный, каретная стяжка, рама и ножки — тёмный орех, латунные наконечники', pop=88,
                    features=['Механизм «клик-кляк»', 'Каретная стяжка', 'Компактный']),
    'Sofa_04': dict(price=134990, color='Кремовый', material='Ткань', short='Скандинавский диван-кровать «тик-так» на дубовой раме',
                    details='Рогожка/лён кремовый, открытая рама из натурального дуба, кожаные детали', pop=90, popular=True,
                    features=['Механизм «тик-так»', 'Не царапает пол', 'Массив дуба']),
    'Sofa_05': dict(price=159990, color='Кремовый', material='Ткань', short='Глубокий «облачный» диван с механизмом «пума»',
                    details='Букле кремовое крупной петли, утопленный цоколь — сталь с чёрным покрытием', pop=95, popular=True,
                    features=['Механизм «пума»', 'Глубокое сиденье', 'Букле']),
    'Armchair_01': dict(price=54990, color='Молочный', material='Ткань', short='Поворотное кресло-бочонок в молочном букле',
                        details='Букле молочное и бежевое, поворотная опора — брашированная латунь', pop=86, popular=True,
                        features=['Поворотная опора', 'Букле']),
    'Armchair_02': dict(price=74990, color='Коньяк', material='Кожа', short='Лаунж-кресло на гнутых ореховых полозьях',
                        details='Кожа «коньяк» со стёжкой, рама — гнутый тёмный орех', pop=79,
                        features=['Натуральная кожа', 'Гнутый орех']),
    'Armchair_03': dict(price=69990, color='Графит', material='Велюр', short='Современное каминное кресло с «ушами»',
                        details='Велюр графитовый и кремовый кант, ножки — тёмный орех', pop=82,
                        features=['Высокая спинка', 'Поясничная подушка']),
    'Armchair_04': dict(price=59990, color='Натуральный дуб', material='Массив дерева', short='Скандинавское кресло на дубовой раме с ремнями',
                        details='Каркас — массив дуба, кожаные ремни, съёмные подушки из молочного льна', pop=77, in_stock=False,
                        features=['Массив дуба', 'Съёмные подушки']),
    'Armchair_05': dict(price=49990, color='Бежевый', material='Ткань', short='Низкое лаунж-кресло на трубчатой раме',
                        details='Букле бежевое на кожаных гамаках, рама — сталь графит', pop=74,
                        features=['Стальная рама', 'Букле']),
    'Table_01': dict(price=99990, color='Натуральный дуб', material='Массив дерева', short='Обеденный стол-суперэллипс на 6–8 персон',
                     details='Столешница и пьедесталы — натуральный дуб, латунные кольца', pop=91, popular=True,
                     features=['На 6–8 персон', 'Два пьедестала']),
    'Table_02': dict(price=44990, color='Травертин', material='Камень', short='Журнальный столик-«галька» из травертина',
                     details='Столешница — травертин, рифлёный барабан из тёмного ореха, латунный поясок', pop=84,
                     features=['Травертин', 'Рифлёное основание']),
    'Table_03': dict(price=52990, color='Орех и дуб', material='Массив дерева', short='Письменный стол с подвесной тумбой на два ящика',
                     details='Столешница — орех, подстолье — светлый дуб, кожаный бювар, латунный кабель-канал', pop=80,
                     features=['Подвесная тумба', 'Кабель-канал']),
    'Table_04': dict(price=84990, color='Дуб и мрамор', material='Массив дерева', short='Дизайнерская консоль на арочных дубовых опорах',
                     details='Арочные опоры из массива дуба с латунной инкрустацией, столешница — светлый мрамор', pop=72, in_stock=False,
                     features=['Мрамор', 'Латунная инкрустация']),
    'Table_05': dict(price=39990, color='Орех', material='МДФ и шпон', short='Журнальный стол-трансформер с подъёмной столешницей',
                     details='Столешница — орех, подъёмные рычаги — сталь с чёрным покрытием, ниша для хранения', pop=89, popular=True,
                     features=['Подъёмная столешница', 'Ниша для хранения']),
    'Dresser_01': dict(price=64990, color='Тёмный орех', material='Шпон', short='Комод на шесть ящиков без ручек',
                       details='Корпус — тёмный орех, профили-ручки из светлого дуба, латунные башмачки ножек', pop=83,
                       features=['6 ящиков', 'Без ручек']),
    'Dresser_02': dict(price=78990, color='Кремовый', material='МДФ', short='Комод-буфет с рифлёными фасадами',
                       details='Матовая кремовая эмаль с рифлением, столешница — травертин, цоколь — орех', pop=87, popular=True,
                       features=['2 дверцы и 3 ящика', 'Травертин']),
    'Dresser_03': dict(price=58990, color='Натуральный дуб', material='Массив дерева', short='Высокий комод на пять ящиков',
                       details='Светлый дуб, скруглённые колонны, кожаные ручки-язычки на латунных заклёпках', pop=78,
                       features=['5 ящиков', 'Кожаные ручки']),
    'Dresser_04': dict(price=82990, color='Натуральный дуб', material='Массив дерева', short='Комод с дверцами из венской сетки',
                       details='Светлый дуб, вставки из ротанга, ножки — сталь с чёрным покрытием', pop=85,
                       features=['Венская сетка', '2 дверцы и 3 ящика']),
    'Dresser_05': dict(price=89990, color='Орех и крем', material='Шпон', short='Широкий комод на восемь ящиков',
                       details='Корпус — тёмный орех, фасады — кремовая эмаль, латунные скобы, графитовый цоколь', pop=81,
                       features=['8 ящиков', 'Латунные скобы']),
    'Wardrobe_01': dict(price=104990, color='Натуральный дуб', material='Массив дерева', short='Двухдверный платяной шкаф из дуба',
                        details='Натуральный дуб, ручки — сталь графит, карниз со свесом', pop=80,
                        features=['2 двери', 'Штанга для одежды']),
    'Wardrobe_02': dict(price=129990, color='Кремовый', material='МДФ', short='Трёхдверный шкаф с филёнками на ножках',
                        details='Кремовая матовая эмаль, конические ножки из ореха, латунные скобы', pop=84,
                        features=['3 двери', 'Двойная секция со штангой']),
    'Wardrobe_03': dict(price=139990, color='Бронза', material='Зеркало', short='Шкаф с зеркальными фасадами и подсветкой',
                        details='Тонированное зеркало «бронза» в ореховой рамке, LED-подсветка 2700K', pop=86, popular=True,
                        features=['Зеркальные двери', 'LED-подсветка']),
    'Wardrobe_04': dict(price=149990, color='Графит', material='МДФ', short='Шкаф-«ателье» с открытым стеллажом',
                        details='Графитовая матовая эмаль, дубовые полки и ручки-рёбра, внутренние ящики', pop=79, in_stock=False,
                        features=['Открытый стеллаж', 'Внутренние ящики']),
    'Wardrobe_05': dict(price=189990, color='Орех, крем, стекло', material='Шпон', short='Четырёхдверный шкаф с витриной из рифлёного стекла',
                        details='Орех, кремовая эмаль, рифлёное стекло, подсвеченная витрина со стеклянными полками', pop=88,
                        features=['4 двери', 'Витрина с подсветкой', 'Внутренние ящики']),
    'Chair_01': dict(price=18990, color='Натуральный дуб', material='Массив дерева', short='Обеденный стул из дуба с плетёным сиденьем',
                     details='Массив дуба, сиденье из бумажного шнура, льняная подушка', pop=87, popular=True,
                     features=['Массив дуба', 'Плетёное сиденье']),
    'Chair_02': dict(price=21990, color='Молочный', material='Металл', short='Консольный стул на гнутой стальной трубе',
                     details='Сталь с чёрным покрытием, подушки из молочного букле с коньячным кантом', pop=76,
                     features=['Консольная рама', 'Букле']),
    'Chair_03': dict(price=16990, color='Орех', material='Фанера', short='Стул с формованной ореховой оболочкой',
                     details='Формованная ореховая фанера, стальные ножки с латунными наконечниками', pop=83,
                     features=['Цельная оболочка', 'Кожаная накладка']),
    'Chair_04': dict(price=23990, color='Карамельный', material='Велюр', short='Мягкий обеденный стул в карамельном велюре',
                     details='Велюр карамельный, рамка спинки и ножки — тёмный орех, латунные колпачки', pop=81,
                     features=['Мягкое сиденье', 'Велюр']),
    'Chair_05': dict(price=19990, color='Дуб и коньяк', material='Массив дерева', short='Полубарный стул для кухонного острова',
                     details='Массив дуба, кожаное сиденье «коньяк», латунная подножка', pop=75,
                     features=['Полубарная высота', 'Латунная подножка']),
}


def cm(v_m):
    return [int(round(x * 100)) for x in v_m]


def main():
    models = []
    with open(os.path.join(HERE, 'models.txt'), encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#'):
                models.append(line.split())
    products, problems = [], []
    for n, (code, pid, cat) in enumerate(models, 1):
        meta_all = json.load(open(os.path.join(COLL, '_meta', f'{code}.json'), encoding='utf-8'))
        meta = meta_all['meta']
        mdir = os.path.join(PROJ, 'models', pid)
        rep_path = os.path.join(mdir, 'export_report.json')
        if not os.path.exists(rep_path):
            problems.append(f'{code}: нет export_report.json')
            continue
        rep = json.load(open(rep_path, encoding='utf-8'))
        if not rep.get('ok'):
            problems.append(f'{code}: экспорт с ошибкой {rep.get("errors")}')
            continue
        c = COMMERCE[code]
        clips = [a['name'] for a in rep['model'].get('animations', [])]

        # превью — рендер этой же модели из коллекции
        src = os.path.join(COLL, 'RENDERS', cat, f'{code}_hero.png')
        im = Image.open(src).convert('RGB')
        im.thumbnail((800, 800), Image.LANCZOS)
        im.save(os.path.join(mdir, 'preview.jpg'), quality=86, optimize=True, progressive=True)

        desc = meta['concept']
        if clips:
            desc += ' В 3D-просмотре можно запустить анимацию механизма: ' + ', '.join(f'«{c}»' for c in clips) + '.'
        open_dims = meta_all['stats'].get('dims_open_mm')
        has_lite = os.path.exists(os.path.join(mdir, 'model_lite.glb'))
        products.append({
            'id': pid,
            'code': code,
            'name': meta['title_ru'],
            'type': meta['type_ru'],
            'category': cat,
            'shortDescription': c['short'],
            'description': desc,
            'price': c['price'],
            'preview': f'{pid}/preview.jpg',
            'model': {
                'path': f'{pid}/model.glb',
                'lite': f'{pid}/model_lite.glb' if has_lite else None,
                'format': 'GLB',
                'bytes': rep['model']['bytes'],
                'triangles': rep['model']['triangles'],
                'textures': rep['model']['textures'],
            },
            'animations': clips,
            'dimensionsCm': cm(meta['dims']),
            'transformedDimensionsCm': [int(round(x / 10)) for x in open_dims] if (clips and open_dims) else None,
            'transformedLabel': meta.get('open_title') if clips else None,
            'material': c['material'],
            'materialDetails': c['details'],
            'color': c['color'],
            'manufacturer': MANUFACTURER,
            'article': f'FF-{CAT_ART[cat]}-{n:03d}',
            'inStock': c.get('in_stock', True),
            'popularity': c['pop'],
            'addedAtEpochDay': 20_400 + n,
            'isPopular': c.get('popular', False),
            'features': c['features'],
        })
    out_dir = os.path.join(PROJ, 'catalog')
    os.makedirs(out_dir, exist_ok=True)
    cat_json = {
        'version': 1,
        'source': 'FURNITURE_COLLECTION_30_MODELS',
        'note': 'Сгенерировано tools/blender_export/build_catalog.py. Анимации — по факту экспорта (export_report.json).',
        'products': products,
    }
    with open(os.path.join(out_dir, 'furniture_catalog.json'), 'w', encoding='utf-8') as f:
        json.dump(cat_json, f, ensure_ascii=False, indent=2)
    print(f'products: {len(products)}, with animation: {sum(1 for p in products if p["animations"])}')
    for p in problems:
        print('PROBLEM', p)
    return 0 if not problems else 1


if __name__ == '__main__':
    sys.exit(main())
