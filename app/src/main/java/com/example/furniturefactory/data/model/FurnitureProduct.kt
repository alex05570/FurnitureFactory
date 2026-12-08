package com.example.furniturefactory.data.model

enum class FurnitureCategory(val title: String) {
    SOFAS("Диваны"),
    ARMCHAIRS("Кресла"),
    TABLES("Столы"),
    CHAIRS("Стулья"),
    WARDROBES("Шкафы"),
    DRESSERS("Комоды"),
}

/** Габариты в сантиметрах: ширина × глубина × высота. */
data class Dimensions(val widthCm: Int, val depthCm: Int, val heightCm: Int) {
    val formatted: String get() = "$widthCm × $depthCm × $heightCm см"
}

/**
 * Товар каталога. Загружается из `catalog/furniture_catalog.json` (см. [com.example.furniturefactory.data.local.CollectionCatalog]).
 *
 * @param code код исходной модели в коллекции FURNITURE_COLLECTION_30_MODELS (например, «Sofa_01»).
 * @param imageUrl путь к превью в assets («sofa_01_lumen/preview.jpg») или URL.
 * @param model3DPath путь к 3D-модели: `.glb` или `.gltf` в assets («sofa_01_lumen/model.glb»),
 *   абсолютный путь к файлу, content:// или https://.
 * @param modelLitePath облегчённая версия модели для слабых устройств (необязательно).
 * @param animationNames имена анимационных клипов, которые реально есть внутри файла модели, —
 *   в том порядке, в котором их показывает приложение. Пустой список — у товара нет анимации.
 * @param weightKg вес, если известен (по 3D-модели его определить нельзя — тогда null).
 */
data class FurnitureProduct(
    val id: String,
    val code: String = "",
    val name: String,
    val shortDescription: String,
    val description: String,
    val price: Long,
    val category: FurnitureCategory,
    val type: String,
    val imageUrl: String,
    val model3DPath: String,
    val modelLitePath: String? = null,
    val animationNames: List<String> = emptyList(),
    val dimensions: Dimensions,
    val transformedDimensions: Dimensions? = null,
    val transformedLabel: String? = null,
    val weightKg: Double? = null,
    val material: String,
    val materialDetails: String,
    val color: String,
    val manufacturer: String,
    val articleNumber: String,
    val inStock: Boolean = true,
    val popularity: Int = 0,
    val addedAtEpochDay: Long = 0,
    val isPopular: Boolean = false,
    val features: List<String> = emptyList(),
) {
    val hasAnimations: Boolean get() = animationNames.isNotEmpty()
    val has3DModel: Boolean get() = model3DPath.isNotBlank()
    /** «GLB» или «glTF» — по расширению файла модели. */
    val modelFormat: String get() = if (model3DPath.substringBefore('?').endsWith(".gltf", ignoreCase = true)) "glTF" else "GLB"
}
