package com.example.furniturefactory.data.local

import android.content.Context
import android.util.Log
import com.example.furniturefactory.data.model.Dimensions
import com.example.furniturefactory.data.model.FurnitureCategory
import com.example.furniturefactory.data.model.FurnitureProduct

/**
 * Каталог коллекции из 30 моделей мебели.
 *
 * Источник — `FurnitureFactory/catalog/furniture_catalog.json` (в APK: assets `furniture_catalog.json`),
 * модели — `FurnitureFactory/models/<id>/model.glb` (в APK: assets `<id>/model.glb`).
 * Обе папки подключены к assets в `app/build.gradle.kts`, поэтому файлы не дублируются в `src/main/assets`.
 *
 * Данные о 3D (путь, формат, имена анимационных клипов) записаны по результатам экспорта
 * каждой модели из Blender (`models/<id>/export_report.json`), а не придуманы вручную.
 */
object CollectionCatalog {

    const val ASSET_PATH = "furniture_catalog.json"
    private const val TAG = "CollectionCatalog"

    fun load(context: Context): List<FurnitureProduct> = try {
        val text = context.applicationContext.assets.open(ASSET_PATH).use { it.readBytes().toString(Charsets.UTF_8) }
        parse(text).also { Log.i(TAG, "loaded ${it.size} products") }
    } catch (e: Exception) {
        // каталог встроен в APK и проверяется юнит-тестом; при ошибке показываем пустой каталог, а не падаем
        Log.e(TAG, "catalog load failed", e)
        emptyList()
    }

    /** Разбор JSON каталога (чистый Kotlin — используется и в юнит-тестах). */
    fun parse(text: String): List<FurnitureProduct> {
        val root = MiniJson.parse(text).asObj()
        val items = root["products"].asList()
        require(items.isNotEmpty()) { "В каталоге нет товаров" }
        val products = items.mapIndexed { i, raw ->
            val o = raw.asObj()
            fun s(key: String) = o.str(key) ?: throw IllegalArgumentException("Товар #$i: нет поля «$key»")
            val model = o["model"].asObj()
            FurnitureProduct(
                id = s("id"),
                code = o.str("code") ?: "",
                name = s("name"),
                shortDescription = s("shortDescription"),
                description = s("description"),
                price = (o.num("price") ?: throw IllegalArgumentException("Товар #$i: нет цены")).toLong(),
                category = FurnitureCategory.valueOf(s("category")),
                type = s("type"),
                imageUrl = s("preview"),
                model3DPath = model.str("path") ?: throw IllegalArgumentException("Товар #$i: нет пути к 3D-модели"),
                modelLitePath = model.str("lite"),
                animationNames = o["animations"].asList().filterIsInstance<String>(),
                dimensions = dims(o["dimensionsCm"]) ?: throw IllegalArgumentException("Товар #$i: нет габаритов"),
                transformedDimensions = dims(o["transformedDimensionsCm"]),
                transformedLabel = o.str("transformedLabel"),
                weightKg = o.num("weightKg"),
                material = s("material"),
                materialDetails = s("materialDetails"),
                color = s("color"),
                manufacturer = s("manufacturer"),
                articleNumber = s("article"),
                inStock = o.bool("inStock") ?: true,
                popularity = o.num("popularity")?.toInt() ?: 0,
                addedAtEpochDay = o.num("addedAtEpochDay")?.toLong() ?: 0L,
                isPopular = o.bool("isPopular") ?: false,
                features = o["features"].asList().filterIsInstance<String>(),
            )
        }
        val dup = products.groupBy { it.id }.filterValues { it.size > 1 }.keys
        require(dup.isEmpty()) { "Повторяющиеся id товаров: $dup" }
        val dupModels = products.groupBy { it.model3DPath }.filterValues { it.size > 1 }.keys
        require(dupModels.isEmpty()) { "Одна 3D-модель у нескольких товаров: $dupModels" }
        return products
    }

    private fun dims(v: Any?): Dimensions? {
        val l = v.asList().mapNotNull { (it as? Number)?.toInt() }
        return if (l.size == 3) Dimensions(l[0], l[1], l[2]) else null
    }
}
