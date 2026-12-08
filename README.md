# Furniture Factory — Android-каталог мебели с интерактивным 3D

Нативное приложение на **Kotlin + Jetpack Compose (Material 3)**, архитектура **MVVM** (ViewModel + StateFlow),
3D-движок **Google Filament + gltfio**, модели **GLB/glTF** с настоящими анимационными клипами.

## Что внутри

| Раздел | Что работает |
|---|---|
| Главная | поиск (название, категория, артикул, тип), фильтры в BottomSheet, «Популярные модели», «Все →» |
| Каталог | 6 категорий-кнопок, сетка 2 колонки, сортировка (популярность / цена ↑↓ / новизна), избранное на карточке |
| Карточка товара | плашки «3D-модель», «Интерактивный просмотр», «Есть анимация»; кнопка «Посмотреть в 3D» (полноэкранный просмотрщик этой модели); вращение пальцем на 360°, масштаб двумя пальцами, двойное касание — сброс, «Вращение 360°», «Сброс»; для анимированных моделей — «Показать трансформацию», воспроизведение/пауза/«С начала»/повтор по кругу, ползунок времени, переключение клипов, «Начало»/«Конец»; характеристики, количество, «Добавить в корзину» |
| Корзина | миниатюры, счётчик, удаление, очистка, пересчёт итога, пустое состояние с «Перейти в каталог» |
| Оформление | форма с проверкой полей, список товаров, итог, демо-заказ с уникальным номером «FF-ггммдд-NNNN», экран «Спасибо за заказ!» |
| Профиль | аватар, имя, e-mail, настройки, «Мои заказы», «Избранное», «Сравнение», «Уведомления», «О приложении», «Поддержка», «Выйти», баннер «Вдохновение для вашего дома» |
| Хранение | корзина, избранное, сравнение, заказы, профиль и настройки сохраняются между запусками (DataStore) |

## Коллекция из 30 3D-моделей

Каталог — это 30 реальных моделей из коллекции `FURNITURE_COLLECTION_30_MODELS` (Blender 5.3),
по 5 в каждой категории: диваны, кресла, столы, комоды, шкафы, стулья. Каждая модель — отдельный товар
со своей карточкой, превью (рендер этой же модели) и своим 3D-файлом.

```
FurnitureFactory/                 ← корень Gradle-проекта
├── models/<id>/                  ← 30 папок, по одной на товар
│   ├── model.glb                 ← модель для приложения (glTF Binary, текстуры встроены)
│   ├── model_lite.glb            ← облегчённая версия для слабых телефонов (только у тяжёлых моделей)
│   ├── preview.jpg               ← превью карточки (рендер модели из коллекции)
│   └── export_report.json        ← отчёт экспорта: материалы, запечённый атлас, анимации, проверка
├── catalog/furniture_catalog.json← каталог магазина (30 товаров)
├── source_blend/<КАТЕГОРИЯ>/*.blend ← копии исходников коллекции (оригиналы не изменялись)
└── tools/blender_export/         ← экспорт .blend → GLB, сборка каталога, проверки
```

Папки `models/` и `catalog/` подключены к assets в `app/build.gradle.kts` (`assets.srcDirs`),
поэтому файлы не копируются в `src/main/assets`, а приложение работает без интернета:
путь `sofa_01_lumen/model.glb` из каталога — это файл `models/sofa_01_lumen/model.glb`.

<!-- MODEL_TABLE -->
| № | Товар | Код в коллекции | Файл модели | Формат | Размер | Треугольники | Анимация (клипы) |
|---|---|---|---|---|---|---|---|
| 1 | Диван «Lumen» | Sofa_01 | `models/sofa_01_lumen/model.glb` | GLB | 6.5 МБ | 247 404 | «Раскладывание» 5 с, «Складывание» 5 с |
| 2 | Диван «Dune» | Sofa_02 | `models/sofa_02_dune/model.glb` | GLB | 6.6 МБ | 267 152 | «Раскладывание» 5 с, «Складывание» 5 с |
| 3 | Диван «Clack» | Sofa_03 | `models/sofa_03_clack/model.glb` | GLB | 6.7 МБ | 266 564 | «Раскладывание» 5 с, «Складывание» 5 с |
| 4 | Диван «Mira» | Sofa_04 | `models/sofa_04_mira/model.glb` | GLB | 7.4 МБ | 282 524 | «Раскладывание» 5 с, «Складывание» 5 с |
| 5 | Диван «Nube» | Sofa_05 | `models/sofa_05_nube/model.glb` | GLB | 7.2 МБ | 273 524 | «Раскладывание» 5 с, «Складывание» 5 с |
| 6 | Кресло «Orb» | Armchair_01 | `models/armchair_01_orb/model.glb` | GLB | 2.3 МБ | 64 236 | нет |
| 7 | Кресло «Sled» | Armchair_02 | `models/armchair_02_sled/model.glb` | GLB | 3.4 МБ | 126 472 | нет |
| 8 | Кресло «Cocoon» | Armchair_03 | `models/armchair_03_cocoon/model.glb` | GLB | 3.2 МБ | 127 968 | нет |
| 9 | Кресло «Frame» | Armchair_04 | `models/armchair_04_frame/model.glb` | GLB | 2.3 МБ | 75 888 | нет |
| 10 | Кресло «Slouch» | Armchair_05 | `models/armchair_05_slouch/model.glb` | GLB | 2.3 МБ | 78 448 | нет |
| 11 | Стол «Ellipse» | Table_01 | `models/table_01_ellipse/model.glb` | GLB | 1.1 МБ | 19 248 | нет |
| 12 | Журнальный столик «Pebble» | Table_02 | `models/table_02_pebble/model.glb` | GLB | 0.8 МБ | 10 776 | нет |
| 13 | Письменный стол «Atelier» | Table_03 | `models/table_03_atelier/model.glb` | GLB | 0.8 МБ | 9 080 | нет |
| 14 | Консоль «Arc» | Table_04 | `models/table_04_arc/model.glb` | GLB | 0.8 МБ | 15 308 | нет |
| 15 | Журнальный стол «Lift» | Table_05 | `models/table_05_lift/model.glb` | GLB | 1.1 МБ | 23 280 | «Подъём столешницы» 5 с |
| 16 | Комод «Line» | Dresser_01 | `models/dresser_01_line/model.glb` | GLB | 1.2 МБ | 16 652 | «Открыть и закрыть» 6 с |
| 17 | Комод «Flute» | Dresser_02 | `models/dresser_02_flute/model.glb` | GLB | 1.1 МБ | 28 720 | «Открыть и закрыть» 6 с |
| 18 | Комод «Curve» | Dresser_03 | `models/dresser_03_curve/model.glb` | GLB | 1.2 МБ | 19 828 | «Открыть и закрыть» 6 с |
| 19 | Комод «Rattan» | Dresser_04 | `models/dresser_04_rattan/model.glb` | GLB | 5.2 МБ | 23 364 | «Открыть и закрыть» 6 с |
| 20 | Комод «Stack» | Dresser_05 | `models/dresser_05_stack/model.glb` | GLB | 1.3 МБ | 21 480 | «Открыть и закрыть» 6 с |
| 21 | Шкаф «Duo» | Wardrobe_01 | `models/wardrobe_01_duo/model.glb` | GLB | 3.0 МБ | 97 968 | «Открыть и закрыть» 6 с |
| 22 | Шкаф «Trio» | Wardrobe_02 | `models/wardrobe_02_trio/model.glb` | GLB | 4.4 МБ | 160 552 | «Открыть и закрыть» 6 с |
| 23 | Шкаф «Reflect» | Wardrobe_03 | `models/wardrobe_03_reflect/model.glb` | GLB | 3.3 МБ | 110 520 | «Открыть и закрыть» 6 с |
| 24 | Шкаф «Atelier» | Wardrobe_04 | `models/wardrobe_04_atelier/model.glb` | GLB | 3.5 МБ | 116 276 | «Открыть и закрыть» 6 с |
| 25 | Шкаф «Combo» | Wardrobe_05 | `models/wardrobe_05_combo/model.glb` | GLB | 3.4 МБ | 110 156 | «Открыть и закрыть» 6 с |
| 26 | Стул «Arc» | Chair_01 | `models/chair_01_arc/model.glb` | GLB | 0.9 МБ | 31 104 | нет |
| 27 | Стул «Cantilever» | Chair_02 | `models/chair_02_cantilever/model.glb` | GLB | 1.6 МБ | 60 904 | нет |
| 28 | Стул «Shell» | Chair_03 | `models/chair_03_shell/model.glb` | GLB | 1.4 МБ | 57 772 | нет |
| 29 | Стул «Velour» | Chair_04 | `models/chair_04_velour/model.glb` | GLB | 2.6 МБ | 108 932 | нет |
| 30 | Стул «Perch» | Chair_05 | `models/chair_05_perch/model.glb` | GLB | 0.7 МБ | 19 504 | нет |
<!-- /MODEL_TABLE -->

**Анимации — настоящие keyframe-клипы внутри GLB** (каналы translation/rotation подвижных деталей),
перенесённые из анимаций Blender. Клип покрывает весь таймлайн модели; у диванов дополнительно есть
«Складывание» — те же ключи в обратном порядке. Кресла, стулья и столы 01–04 в исходных файлах
анимаций не содержат, поэтому кнопки анимации у них не показываются.

### Как модели попали из Blender в приложение

Материалы коллекции процедурные (ноды Noise/Voronoi/Wave), а glTF и мобильный движок понимают только
текстуры. Поэтому `tools/blender_export/export_glb.py` для каждой модели:
1. берёт корень `<Code>_ROOT` и всех потомков (студия, свет и камеры не экспортируются);
2. проверяет, двигаются ли детали по таймлайну (это и есть критерий «есть анимация»);
3. строит общую UV-развёртку и запекает в Cycles цвет всех процедурных материалов в один атлас
   (для венской сетки — с альфа-каналом); шероховатость, металл, sheen, стекло и свечение LED
   остаются параметрами материалов glTF;
4. экспортирует GLB (+Y вверх, метры, модификаторы применены), пишет `model_lite.glb` для моделей
   больше 100 тыс. треугольников и реимпортирует результат для проверки.

Повторить экспорт: в Blender (Scripting → Python Console) выполнить `gui_runner.py`
или запустить `tools/blender_export/blender_watcher.bat`, затем положить в `tools/blender_export/queue.txt`
строку `ALL` (или код модели, например `Sofa_01`). После экспорта:
```
python3 tools/blender_export/build_catalog.py      # каталог + превью
python3 tools/blender_export/validate_glb.py       # структурная проверка всех GLB
```

## Запуск

1. Android Studio (Narwhal 2025.1.3 или новее), JDK 17+ (встроенный JBR подходит).
2. **File → Open** → папка `FurnitureFactory`. Studio скачает Gradle 8.14.3 и зависимости.
3. Если Studio предложит установить Android SDK Platform 36 — согласитесь.
4. Запустите конфигурацию **app** на устройстве или эмуляторе с Android 8.0+ (API 26).
   В эмуляторе выберите Graphics: *Hardware* — Filament нужен OpenGL ES 3.0.
5. APK: **Build → Build App Bundle(s) / APK(s) → Build APK(s)**, файл появится в
   `app/build/outputs/apk/debug/app-debug.apk`. Из терминала: `./gradlew assembleDebug`.
6. Юнит-тесты (поиск, фильтры, корзина, валидация, камера, распознавание формата glTF/GLB и
   соответствие всех 30 карточек своим GLB-файлам и клипам): `./gradlew test`.

Версии зафиксированы в `gradle/libs.versions.toml` (AGP 8.13, Kotlin 2.2.20, Compose BOM 2025.09, Filament 1.79.0).
Если Studio предложит обновить AGP — можно согласиться: код от этого не зависит.

## Добавление своей модели из Blender

1. **Масштаб:** 1 единица = 1 метр, пол на Z=0 в Blender (в glTF это Y=0), лицевая сторона — к зрителю (−Y в Blender → +Z в glTF).
2. **Материалы:** Principled BSDF с текстурами-изображениями (PNG/JPEG, лучше 1024–2048 px).
   Процедурные ноды glTF не поддерживает — их нужно запечь (так делает `export_glb.py`).
3. **Анимации:** анимируйте Location/Rotation подвижных частей; последний кадр = конечное положение.
4. **Экспорт:** File → Export → glTF 2.0. Подходят оба варианта:
   * **glTF Binary (.glb)** — один файл, текстуры внутри (рекомендуется);
   * **glTF Separate (.gltf + .bin + текстуры)** — положите все файлы в одну папку как есть:
     просмотрщик сам найдёт `.bin` и текстуры по относительным путям из `.gltf`.
   Draco/WebP не включайте, если не проверили модель в приложении.
5. Положите файлы в `models/<id>/` и превью `models/<id>/preview.jpg`.
6. Добавьте товар в `catalog/furniture_catalog.json` (поле `model.path` — `"<id>/model.glb"` или `"<id>/model.gltf"`,
   `animations` — имена клипов, которые реально есть в файле; это проверяет `./gradlew test`).

Компонент просмотра универсален и не привязан к экрану:

```kotlin
val viewer = rememberFurniture3DViewerState()
Furniture3DViewer(modelPath = "sofa_01_lumen/model.glb", state = viewer)
Button(onClick = { viewer.playTransformation() }) { Text("Показать трансформацию") }
```

`modelPath` может быть путём в assets, абсолютным путём к файлу, `file://`, `content://` или `https://`.
Перед передачей в движок файл проверяется по содержимому (сигнатура GLB / JSON glTF), а не по расширению:
HTML-страница, указатель Git LFS, исходник `.blend`, обрезанный файл, битый JSON, отсутствующая
текстура или неподдерживаемое расширение дают понятное сообщение и кнопку «Повторить».

**Облегчённая версия** для слабых устройств: `model_lite.glb` и поле `model.lite` в каталоге.

## Структура

```
app/src/main/java/com/example/furniturefactory/
  FurnitureApp.kt, MainActivity.kt        — приложение, контейнер зависимостей, AppConfig (название)
  data/model/                              — FurnitureProduct, CartItem, Order, UserProfile
  data/local/                              — CollectionCatalog (каталог из JSON), MiniJson, AppPreferences (DataStore), кодеки, JSON заказов
  data/repository/                         — интерфейсы + локальные реализации (Furniture/Cart/Order/User)
  domain/ProductQuery.kt                   — поиск, фильтры, сортировка (чистый Kotlin)
  presentation/navigation/                 — маршруты, NavHost, нижняя панель
  presentation/components/                 — SearchBar, FilterButton/BottomSheet, ProductCard, BottomNavigationBar,
                                             Furniture3DViewer, ViewerControls (анимация), иконки мебели
  presentation/viewer/                     — FilamentSceneHost (движок), ModelAssetCache (загрузка: assets/файл/content/https),
                                             GltfFormat (проверка формата), OrbitCameraController, состояние
  presentation/screens/                    — home, catalog, product, cart, checkout, profile, favorites, compare
  ui/theme/                                — Color, Type, Theme
models/, catalog/                          — коллекция из 30 моделей и каталог (подключены к assets)
tools/blender_export/                      — экспорт моделей из Blender, сборка каталога, проверки
```

## Подключение сервера фабрики

Экранам не важно, откуда данные: достаточно реализовать интерфейсы `FurnitureRepository`,
`CartRepository`, `OrderRepository`, `UserRepository` (например, через Retrofit) и подменить
реализации в `AppContainer` (`FurnitureApp.kt`). Модели можно загружать по URL в локальный
файл и передавать абсолютный путь в `Furniture3DViewer` — кэш и загрузчик это поддерживают.

## Почему Filament напрямую, а не SceneView

SceneView — Compose-обёртка над тем же Filament. Её API в 2026 году меняется очень быстро
(ветка 4.x требует AGP 9.4, Kotlin 2.4 и compileSdk 37), а точного управления временем glTF-анимации
(перемотка ползунком, пауза, остановка в конечном кадре) в документации SceneView нет.
Поэтому просмотрщик построен на Filament/gltfio напрямую: стабильный API (`AssetLoader`,
`ResourceLoader`, `Animator.applyAnimation`), полный контроль над камерой и анимацией,
меньше зависимостей. Весь 3D-код изолирован в `presentation/viewer` и `Furniture3DViewer.kt`.

## Освещение и производительность

* Студийный свет: направленный ключевой с тенями, заполняющий точечный, ровный рассеянный свет;
  тонмаппинг Filmic, MSAA 4× и SSAO (на слабых устройствах — FXAA и динамическое разрешение).
* Загрузка GLB/glTF — в фоне (чтение файла, проверка формата, внешние ресурсы), текстуры — асинхронно через
  `ResourceLoader`; байты моделей кэшируются в памяти (LRU 64 МБ); на слабых устройствах — `model_lite.glb`.
* Отрисовка ставится на паузу при сворачивании приложения; движок и все нативные ресурсы
  освобождаются при закрытии экрана товара.
* Ошибки (нет файла, битый или обрезанный GLB, некорректный JSON glTF, нет текстуры, ошибка сети, таймаут,
  неподдерживаемое расширение, нет OpenGL ES 3.0) показываются в 3D-области с кнопкой «Повторить» — без падения приложения.
