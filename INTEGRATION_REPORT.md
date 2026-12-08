# Отчёт: интеграция 30 3D-моделей, исправление 3D-просмотрщика, очистка проекта

## 1. Исправление ошибки «Формат не распознан как glTF/GLB»

**Где:** `presentation/components/Furniture3DViewer.kt`, блок загрузки (в исходной версии — строки 143–157:
`if (!h.loadModel(bytes, animationOrder)) state.onError("Файл 3D-модели повреждён", "Формат не распознан как glTF/GLB: $path")`).

**Первопричина.** Цепочка «карточка → файл → движок» была рассчитана только на самодостаточный GLB:

1. `ModelAssetCache.load()` читал байты одного файла и передавал их в `FilamentSceneHost.loadModel()`.
2. `loadModel()` вызывал `assetLoader.createAsset(buffer)` и сразу `resourceLoader.asyncBeginLoad(asset)`,
   **ни разу не вызвав `resourceLoader.addResourceData(uri, buffer)`** для ресурсов, перечисленных в
   `FilamentAsset.getResourceUris()`. gltfio сам файлы с диска не читает, поэтому для любого `.gltf`
   (JSON + `.bin` + текстуры) и для GLB со ссылками на внешние текстуры `asyncBeginLoad` возвращал `false`.
3. Любой `false` (и от `createAsset`, и от `asyncBeginLoad`) превращался в одно и то же сообщение
   «Формат не распознан как glTF/GLB». Содержимое файла не проверялось, поэтому HTML-страница вместо модели,
   указатель Git LFS, исходник `.blend` с расширением `.glb` или обрезанный файл давали ту же ошибку.
4. Пути `https://`, `file://`, `content://` не поддерживались: всё, что не начиналось с `/`, открывалось
   через `AssetManager` и падало с «модель не найдена».

Вдобавок реальная коллекция хранилась только в `.blend`. Это исходник Blender, а не glTF, и движок его
загрузить не может: при подключении «как есть» ошибка была бы гарантирована.

**Что изменено.**

* `presentation/viewer/GltfFormat.kt` (новый): проверка **содержимого**, а не расширения. Сигнатура GLB
  (`glTF`, версия 2, длина из заголовка ≤ размера файла, первый чанк JSON) или JSON glTF (`asset.version` 2.x).
  Отдельно распознаются пустой файл, HTML, Git LFS, `.blend` (в том числе zstd-сжатый), ZIP, битый JSON,
  обрезанный GLB, отсутствующий BIN-чанк и обязательные расширения, которые gltfio не поддерживает.
  Извлекаются внешние URI буферов и изображений и имена анимационных клипов.
* `presentation/viewer/ModelAssetCache.kt` (переписан): `ModelLocation` для путей в assets, файлов,
  `file://`, `content://`, `https://`. Внешние ресурсы `.gltf` ищутся **относительно файла модели**
  (с percent-decoding URI, нормализацией `.`/`..`). Сеть: таймауты подключения и чтения, проверка HTTP-кода,
  отказ на `text/html`, сверка `Content-Length`. Лимит размера, LRU-кэш 64 МБ.
* `presentation/viewer/FilamentSceneHost.kt`: `loadModel(LoadedModel)` передаёт каждый ресурс из
  `asset.resourceUris` в `ResourceLoader.addResourceData()` до `asyncBeginLoad` и держит буферы живыми до
  конца загрузки. Возвращает `LoadResult` с конкретной причиной: структура не разобрана / нет ресурса /
  ресурсы повреждены.
* `presentation/components/Furniture3DViewer.kt`: общий таймаут 90 с, понятные сообщения для каждой ошибки
  (`ModelLoadException`), отдельная обработка нехватки памяти, кнопка «Повторить» сохранена.
* Коллекция экспортирована из Blender в настоящие GLB (раздел 3), так что приложение получает именно glTF.

**Как работает загрузка теперь:** путь из карточки → `ModelLocation` → байты (assets/файл/content/сеть)
→ `GltfFormat.inspect` (формат, ресурсы, расширения) → чтение `.bin` и текстур рядом с файлом
→ `FilamentSceneHost.loadModel` → `ResourceLoader.addResourceData` → `asyncBeginLoad` → кадрирование
камеры по габаритам модели во **всех фазах анимации** → отображение.

## 2. Очистка проекта

| Найдено | Что это | Решение |
|---|---|---|
| `tools/model_generator/generate.py` | генератор демо-GLB и миниатюр | удалён |
| `tools/model_generator/glb_lib.py` | библиотека записи GLB из примитивов | удалён |
| `tools/model_generator/models.py` | описания 8 процедурных демо-моделей (кубы, цилиндры) | удалён |
| `tools/model_generator/render_preview.py` | программный растеризатор миниатюр | удалён |
| `tools/model_generator/last_report.json` | отчёт генератора | удалён |
| `app/src/main/assets/models/*.glb` (8 шт.) | временные модели: sofa_komfort, sofa_skandi, table_elegant, armchair_relax, armchair_loft, chair_nord, dresser_praktik, wardrobe_classic | удалены вместе с папкой |
| `app/src/main/assets/images/<те же 8>.png` | миниатюры временных моделей | удалены |
| `data/local/DemoCatalog.kt` | демо-каталог из 8 товаров, ссылавшийся только на эти модели | удалён; каталог теперь `CollectionCatalog` + JSON |
| `app/src/main/assets/images/banner_interior.jpg` | баннер профиля, нарисованный тем же генератором | **оставлен файл** (его использует `ProfileScreen`), содержимое заменено кадром реального рендера коллекции `RENDERS/COLLECTION/Zone_SOFAS.png` |

Перед удалением проверено: на модели, миниатюры и `DemoCatalog` ссылались только `DemoCatalog.kt`,
`FurnitureRepository.kt` (значение по умолчанию) и `LogicTest.kt`. Все три места переведены на новый каталог.
Поиск по проекту `DemoCatalog|sofa_komfort|table_elegant|chair_nord|armchair_loft|armchair_relax|sofa_skandi|wardrobe_classic|dresser_praktik|model_generator`
в коде, ресурсах и Gradle-файлах больше ничего не находит. Корзина и избранное хранят id: записи со старыми
id просто не показываются (так было и раньше: `LocalCartRepository` пропускает неизвестные товары).

**Оставлено:** механизм загрузки и отображения (Filament/gltfio, камера, состояние, кэш), все экраны,
корзина, избранное, сравнение, заказы, навигация, тема. Коллекция `FURNITURE_COLLECTION_30_MODELS` не изменялась.
Новые инструменты собраны в `tools/blender_export/` (экспорт, каталог, проверки) и описаны в README.

## 3. Коллекция в FurnitureFactory

* Папка: корень Gradle-проекта `FurnitureFactory/FurnitureFactory/` (рядом с `README.md`).
* `models/<id>/model.glb`: 30 моделей в формате **GLB (glTF 2.0 Binary)**, текстуры встроены, внешних
  ресурсов нет. `models/<id>/model_lite.glb`: 12 облегчённых версий для тяжёлых моделей
  (Subdivision на уровень ниже). `models/<id>/preview.jpg`: превью карточки, рендер этой же модели из
  `RENDERS`. `models/<id>/export_report.json`: отчёт экспорта.
* `catalog/furniture_catalog.json`: каталог магазина на 30 товаров.
* `source_blend/<КАТЕГОРИЯ>/<Code>.blend`: копии исходников. Целостность проверена SHA-256 (30/30 совпадений).
  Оригиналы в `FURNITURE_COLLECTION_30_MODELS` **не перемещались и не изменялись**: они служат резервной копией.
  При экспорте `.blend` открывается в фоне и не сохраняется.
* **Доступ из приложения:** `app/build.gradle.kts` → `sourceSets.main.assets.srcDirs("src/main/assets", rootProject.file("models"), rootProject.file("catalog"))`.
  Файлы попадают в APK без копирования в `src/main/assets`; путь из каталога `sofa_01_lumen/model.glb` — это
  `models/sofa_01_lumen/model.glb`. Всё работает офлайн. Общий объём: моделей 87 МБ,
  lite-версий 22 МБ.
* **Почему GLB, а не исходные .blend:** Filament/gltfio (и любой мобильный 3D-движок) читает только glTF.
  Материалы коллекции процедурные: они запечены в атлас цвета модели (Cycles, 1024/2048 px, у «венской
  сетки» с альфа-каналом). Шероховатость, металл, sheen (букле, велюр), прозрачность стекла и свечение LED
  сохранены параметрами материалов glTF. Геометрия экспортирована с применёнными модификаторами
  (Bevel, Subdivision, Weighted Normal), кривые (кант, трубки) переведены в сетки. Ориентация +Y вверх,
  единицы — метры.

## 4. Каталог товаров

| № | Название товара | Категория | Файл модели | Формат | Размер | Анимация | Клипы |
|---|---|---|---|---|---|---|---|
| 1 | Диван «Lumen» | Диваны | `models/sofa_01_lumen/model.glb` | GLB | 6.5 МБ | Да | «Раскладывание» (5 с), «Складывание» (5 с) |
| 2 | Диван «Dune» | Диваны | `models/sofa_02_dune/model.glb` | GLB | 6.6 МБ | Да | «Раскладывание» (5 с), «Складывание» (5 с) |
| 3 | Диван «Clack» | Диваны | `models/sofa_03_clack/model.glb` | GLB | 6.7 МБ | Да | «Раскладывание» (5 с), «Складывание» (5 с) |
| 4 | Диван «Mira» | Диваны | `models/sofa_04_mira/model.glb` | GLB | 7.4 МБ | Да | «Раскладывание» (5 с), «Складывание» (5 с) |
| 5 | Диван «Nube» | Диваны | `models/sofa_05_nube/model.glb` | GLB | 7.2 МБ | Да | «Раскладывание» (5 с), «Складывание» (5 с) |
| 6 | Кресло «Orb» | Кресла | `models/armchair_01_orb/model.glb` | GLB | 2.3 МБ | Нет | — |
| 7 | Кресло «Sled» | Кресла | `models/armchair_02_sled/model.glb` | GLB | 3.4 МБ | Нет | — |
| 8 | Кресло «Cocoon» | Кресла | `models/armchair_03_cocoon/model.glb` | GLB | 3.2 МБ | Нет | — |
| 9 | Кресло «Frame» | Кресла | `models/armchair_04_frame/model.glb` | GLB | 2.3 МБ | Нет | — |
| 10 | Кресло «Slouch» | Кресла | `models/armchair_05_slouch/model.glb` | GLB | 2.3 МБ | Нет | — |
| 11 | Стол «Ellipse» | Столы | `models/table_01_ellipse/model.glb` | GLB | 1.1 МБ | Нет | — |
| 12 | Журнальный столик «Pebble» | Столы | `models/table_02_pebble/model.glb` | GLB | 0.8 МБ | Нет | — |
| 13 | Письменный стол «Atelier» | Столы | `models/table_03_atelier/model.glb` | GLB | 0.8 МБ | Нет | — |
| 14 | Консоль «Arc» | Столы | `models/table_04_arc/model.glb` | GLB | 0.8 МБ | Нет | — |
| 15 | Журнальный стол «Lift» | Столы | `models/table_05_lift/model.glb` | GLB | 1.1 МБ | Да | «Подъём столешницы» (5 с) |
| 16 | Комод «Line» | Комоды | `models/dresser_01_line/model.glb` | GLB | 1.2 МБ | Да | «Открыть и закрыть» (6 с) |
| 17 | Комод «Flute» | Комоды | `models/dresser_02_flute/model.glb` | GLB | 1.1 МБ | Да | «Открыть и закрыть» (6 с) |
| 18 | Комод «Curve» | Комоды | `models/dresser_03_curve/model.glb` | GLB | 1.2 МБ | Да | «Открыть и закрыть» (6 с) |
| 19 | Комод «Rattan» | Комоды | `models/dresser_04_rattan/model.glb` | GLB | 5.2 МБ | Да | «Открыть и закрыть» (6 с) |
| 20 | Комод «Stack» | Комоды | `models/dresser_05_stack/model.glb` | GLB | 1.3 МБ | Да | «Открыть и закрыть» (6 с) |
| 21 | Шкаф «Duo» | Шкафы | `models/wardrobe_01_duo/model.glb` | GLB | 3.0 МБ | Да | «Открыть и закрыть» (6 с) |
| 22 | Шкаф «Trio» | Шкафы | `models/wardrobe_02_trio/model.glb` | GLB | 4.4 МБ | Да | «Открыть и закрыть» (6 с) |
| 23 | Шкаф «Reflect» | Шкафы | `models/wardrobe_03_reflect/model.glb` | GLB | 3.3 МБ | Да | «Открыть и закрыть» (6 с) |
| 24 | Шкаф «Atelier» | Шкафы | `models/wardrobe_04_atelier/model.glb` | GLB | 3.5 МБ | Да | «Открыть и закрыть» (6 с) |
| 25 | Шкаф «Combo» | Шкафы | `models/wardrobe_05_combo/model.glb` | GLB | 3.4 МБ | Да | «Открыть и закрыть» (6 с) |
| 26 | Стул «Arc» | Стулья | `models/chair_01_arc/model.glb` | GLB | 0.9 МБ | Нет | — |
| 27 | Стул «Cantilever» | Стулья | `models/chair_02_cantilever/model.glb` | GLB | 1.6 МБ | Нет | — |
| 28 | Стул «Shell» | Стулья | `models/chair_03_shell/model.glb` | GLB | 1.4 МБ | Нет | — |
| 29 | Стул «Velour» | Стулья | `models/chair_04_velour/model.glb` | GLB | 2.6 МБ | Нет | — |
| 30 | Стул «Perch» | Стулья | `models/chair_05_perch/model.glb` | GLB | 0.7 МБ | Нет | — |

Итого: 30 карточек, у **16** настоящая анимация (Sofa_01, Sofa_02, Sofa_03, Sofa_04, Sofa_05, Table_05, Dresser_01, Dresser_02, Dresser_03, Dresser_04, Dresser_05, Wardrobe_01, Wardrobe_02, Wardrobe_03, Wardrobe_04, Wardrobe_05).

**Почему 16, а не 15.** Проверка экспорта сравнивает положение каждой детали в 13 точках таймлайна. Реально
двигающиеся детали нашлись у всех 5 диванов, 5 комодов, 5 шкафов и у журнального стола `Table_05 Lift`
(подъёмная столешница). У `Table_03` есть объекты-контроллеры ящиков, но ключевых кадров нет, поэтому
анимация не заявлена. Скрыть настоящую анимацию `Table_05`, чтобы получилось ровно 15, значило бы ввести
покупателя в заблуждение. Поэтому требование «не меньше 15 моделей с реальной анимацией» выполнено с запасом.
Кресла, стулья и столы 01–04 анимаций в исходниках не содержат. Добавлять им придуманные движения
(например, «вращение» статичного стула) я не стал: это была бы фиктивная анимация, а вращение со всех
сторон и так даёт 3D-просмотр. У диванов два клипа: «Раскладывание» и «Складывание» (те же ключи в
обратном порядке), у остальных — один клип на весь таймлайн.

**Карточка в приложении:** название, превью, цена, краткое и полное описание (концепция модели из
документации коллекции), категория, уникальный id и артикул, путь к модели (строка «3D-модель» в
характеристиках), габариты из документации модели, для анимированных — габариты в разложенном/открытом
виде, плашки «3D-модель», «Интерактивный просмотр» и только у анимированных «Есть анимация», бейдж «3D · анимация» на
карточке в сетке, кнопка **«Посмотреть в 3D»** (полноэкранный `Furniture3DViewer` с моделью этого товара).
Цены, цвета и состав для покупателя заданы в `tools/blender_export/build_catalog.py`. Вес не указан:
по 3D-модели его определить нельзя (`weightKg` стал необязательным, строка «Вес» скрывается).

## 5. Изменённые, созданные и удалённые файлы

Пути от `FurnitureFactory/FurnitureFactory/`.

**Изменены**
* `app/build.gradle.kts`: подключение `models/` и `catalog/` к assets, `noCompress` для `bin`.
* `app/src/main/AndroidManifest.xml`: разрешение `INTERNET` для моделей по https (каталог работает офлайн).
* `app/src/main/java/.../FurnitureApp.kt`: репозиторий получает товары из `CollectionCatalog.load()`.
* `.../data/model/FurnitureProduct.kt`: поле `code`, `weightKg` необязателен, `has3DModel`, `modelFormat`.
* `.../data/repository/FurnitureRepository.kt`: без демо-каталога по умолчанию.
* `.../presentation/viewer/ModelAssetCache.kt`: переписан (источники, ресурсы `.gltf`, сеть, таймауты, ошибки).
* `.../presentation/viewer/FilamentSceneHost.kt`: передача внешних ресурсов в `ResourceLoader`, `LoadResult`,
  кадрирование по всем фазам анимации, таймаут текстур.
* `.../presentation/viewer/Furniture3DViewerState.kt`: режим «повтор по кругу».
* `.../presentation/components/Furniture3DViewer.kt`: новая цепочка загрузки и обработка ошибок.
* `.../presentation/components/ViewerControls.kt`: кнопка повтора, «Начало/Конец» под ползунком.
* `.../presentation/components/CommonUi.kt`: `Badge3D(animated)`, `ProductCapabilityTags`.
* `.../presentation/components/ProductCard.kt`: бейдж «3D · анимация» у анимированных товаров.
* `.../presentation/screens/product/ProductScreen.kt`: плашки, кнопка «Посмотреть в 3D», строка «3D-модель», вес только если известен.
* `.../presentation/screens/compare/CompareScreen.kt`: строка «3D-анимация», вес «—», если неизвестен.
* `app/src/test/java/.../LogicTest.kt`: тесты на реальном каталоге, соответствие 30 карточек своим GLB и клипам, распознавание форматов.
* `app/src/main/assets/images/banner_interior.jpg`: кадр реального рендера коллекции вместо сгенерированного.
* `README.md`: коллекция, хранение, экспорт, добавление моделей `.glb`/`.gltf`, структура.

**Созданы**
* `.../data/local/CollectionCatalog.kt`: разбор каталога, проверка уникальности id и моделей.
* `.../data/local/MiniJson.kt`: JSON-парсер на чистом Kotlin (каталог и проверка glTF работают и в JVM-тестах).
* `.../presentation/viewer/GltfFormat.kt`: распознавание формата и разбор JSON glTF.
* `models/<id>/{model.glb, preview.jpg, export_report.json}` × 30 и `model_lite.glb` × 12.
* `catalog/furniture_catalog.json`.
* `source_blend/{SOFAS,ARMCHAIRS,TABLES,DRESSERS,WARDROBES,CHAIRS}/*.blend` (30 копий).
* `tools/blender_export/`: `export_glb.py` (экспорт и запекание), `export_all.bat`, `blender_watcher.bat`,
  `gui_runner.py` (запуск из открытого Blender), `models.txt`, `build_catalog.py`, `validate_glb.py`,
  `verify_render.py`, `readme_table.py`, `strip_anisotropy.py`, `logs/` (журналы, `inventory.json`,
  рендеры проверки `verify/` и сводные листы `_contact_sheet_*.jpg`).
* `INTEGRATION_REPORT.md`: этот отчёт.

**Удалены:** `tools/model_generator/` (5 файлов), `app/src/main/assets/models/` (8 GLB),
8 миниатюр в `app/src/main/assets/images/`, `.../data/local/DemoCatalog.kt`.

## 6. Результаты проверки

| Проверка | Как | Результат |
|---|---|---|
| Экспорт из Blender | `export_glb.py` для каждой модели, отчёт `export_report.json` | 30/30 `ok` |
| Структура GLB | `validate_glb.py`: заголовки, чанки, границы буферов и аксессоров, индексы < вершин, встроенные PNG/JPEG, UV при текстурах, ссылки узлов/материалов, монотонность ключей | **30/30 без ошибок** (и все lite-версии) |
| Реимпорт | GLB импортирован обратно в пустую сцену Blender: меши, материалы с текстурой, клипы, габариты | 30/30, габариты совпадают с документацией модели |
| Визуально | `verify_render.py`: рендер каждого реимпортированного GLB в начале и в середине клипа (`logs/verify/_contact_sheet_*.jpg`) | 30/30 с текстурами и правильной ориентацией, 16/16 анимаций двигают нужные детали |
| Карточки ↔ модели | `validate_glb.py` + `LogicTest`: путь `<id>/model.glb`, превью `<id>/preview.jpg`, клипы в карточке = клипы в файле, уникальность моделей | 30/30 соответствуют |
| Ссылки на удалённое | поиск по коду, ресурсам, Gradle | не найдено |

Найдено и исправлено во время проверки: латунь экспортировалась с `KHR_materials_anisotropy`. Без
касательных это давало цветные точки на пуговицах и петлях (`Sofa_03`, `Wardrobe_03`, `Wardrobe_05`).
Расширение убрано из всех 38 файлов и из экспортёра, после перепроверки артефактов нет.
Сбой драйвера видеокарты (CUDA «Illegal address») при запекании: экспортёр переведён на запекание на CPU.

**Что не проводилось и почему.** На этом компьютере нет Android SDK и Android Studio (путь `sdk.dir` в
`local.properties` указывает на другой ПК), а у среды, где я работал, нет доступа в интернет для загрузки
Gradle-зависимостей. Поэтому **Gradle Sync, сборка Debug, компиляция Kotlin, `./gradlew test` и запуск на
устройстве или эмуляторе я не выполнял**. Логику тестов и форматов я проверил теми же данными на Python
(`validate_glb.py`). Код Kotlin сверен вручную. Чтобы проверить сборку:

```
File → Open → FurnitureFactory/FurnitureFactory   (Studio сама обновит sdk.dir)
./gradlew test assembleDebug
```

В Logcat по тегу `Furniture3D` видно `model accepted: … (GLB, … B, resources=0, …)` и
`model ready: N renderables, M clips` для каждой открытой модели.

Размер APK вырастет примерно на 110 МБ: модели, lite-версии и превью.
