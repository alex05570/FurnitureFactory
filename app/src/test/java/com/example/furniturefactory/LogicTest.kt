package com.example.furniturefactory

import com.example.furniturefactory.data.local.CartCodec
import com.example.furniturefactory.data.local.CollectionCatalog
import com.example.furniturefactory.data.local.IdListCodec
import com.example.furniturefactory.data.model.CartItem
import com.example.furniturefactory.data.model.CartSummary
import com.example.furniturefactory.data.model.FurnitureCategory
import com.example.furniturefactory.domain.ProductFilter
import com.example.furniturefactory.domain.ProductQuery
import com.example.furniturefactory.domain.SortOrder
import com.example.furniturefactory.presentation.screens.checkout.CheckoutField
import com.example.furniturefactory.presentation.screens.checkout.CheckoutForm
import com.example.furniturefactory.presentation.screens.checkout.CheckoutValidator
import com.example.furniturefactory.presentation.util.formatPrice
import com.example.furniturefactory.presentation.util.itemsCountText
import com.example.furniturefactory.presentation.viewer.GltfFormat
import com.example.furniturefactory.presentation.viewer.ModelFormat
import com.example.furniturefactory.presentation.viewer.ModelLoadException
import com.example.furniturefactory.presentation.viewer.OrbitCameraController
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test
import java.io.File

/** Корень Gradle-проекта (тесты запускаются из app/). */
private val projectRoot: File = listOf(File(".."), File(".")).first { File(it, "catalog/furniture_catalog.json").exists() }

class LogicTest {

    private val products = CollectionCatalog.parse(File(projectRoot, "catalog/furniture_catalog.json").readText())
    private fun byCode(code: String) = products.first { it.code == code }

    @Test
    fun priceIsFormattedWithSpaces() {
        assertEquals("89 990 ₽", formatPrice(89_990))
        assertEquals("139 980 ₽", formatPrice(139_980))
        assertEquals("990 ₽", formatPrice(990))
    }

    @Test
    fun pluralForms() {
        assertEquals("1 товар", itemsCountText(1))
        assertEquals("3 товара", itemsCountText(3))
        assertEquals("11 товаров", itemsCountText(11))
        assertEquals("22 товара", itemsCountText(22))
    }

    @Test
    fun cartTotalMatchesReference() {
        val sofa = byCode("Sofa_01")
        val chair = byCode("Chair_01")
        val summary = CartSummary(listOf(CartItem(sofa, 1), CartItem(chair, 4)))
        assertEquals(sofa.price + chair.price * 4, summary.totalPrice)
        assertEquals(5, summary.totalQuantity)
    }

    @Test
    fun searchByNameArticleAndCategory() {
        assertEquals(listOf("sofa_01_lumen"), ProductQuery.apply(products, "lumen").map { it.id })
        val table = byCode("Table_05")
        assertEquals(listOf(table.id), ProductQuery.apply(products, table.articleNumber).map { it.id })
        assertTrue(ProductQuery.apply(products, "диваны").all { it.category == FurnitureCategory.SOFAS })
        assertTrue(ProductQuery.apply(products, "клик-кляк").any { it.code == "Sofa_03" })
    }

    @Test
    fun filtersAndSorting() {
        val cheap = ProductQuery.apply(products, filter = ProductFilter(priceTo = 40_000), sort = SortOrder.PRICE_ASC)
        assertTrue(cheap.isNotEmpty())
        assertTrue(cheap.all { it.price <= 40_000 })
        assertEquals(cheap.sortedBy { it.price }, cheap)

        val inStock = ProductQuery.apply(products, filter = ProductFilter(inStockOnly = true))
        assertTrue(inStock.all { it.inStock })

        val desc = ProductQuery.apply(products, sort = SortOrder.PRICE_DESC)
        assertEquals(products.maxOf { it.price }, desc.first().price)

        val sofas = ProductQuery.apply(products, category = FurnitureCategory.SOFAS)
        assertEquals(5, sofas.size)
    }

    @Test
    fun cartCodecRoundTrip() {
        val map = linkedMapOf("sofa_01_lumen" to 2, "chair_01_arc" to 4)
        assertEquals(map, CartCodec.decode(CartCodec.encode(map)))
        assertEquals(emptyMap<String, Int>(), CartCodec.decode("broken;;x:"))
        assertEquals(listOf("a", "b"), IdListCodec.decode(IdListCodec.encode(listOf("a", "b", "a"))))
    }

    @Test
    fun checkoutValidation() {
        val bad = CheckoutValidator.validate(CheckoutForm())
        assertTrue(CheckoutField.NAME in bad && CheckoutField.PHONE in bad && CheckoutField.EMAIL in bad)
        val good = CheckoutValidator.validate(
            CheckoutForm("Петр Петров", "+7 900 123-45-67", "petr@mail.ru", "Москва", "ул. Ленина, 1, кв. 5"),
        )
        assertTrue(good.isEmpty())
    }

    @Test
    fun orbitCameraIsClampedAndResets() {
        val cam = OrbitCameraController()
        cam.setModelBounds(0f, 0.5f, 0f, 1f)
        repeat(50) { cam.onPinch(2f) }       // сильное приближение
        repeat(200) { cam.update(0.016f) }
        assertEquals(OrbitCameraController.MIN_ZOOM, cam.currentZoom, 0.01f)
        cam.onDrag(0f, 100_000f, 1000f)      // попытка уйти «под пол»/«выше зенита»
        repeat(200) { cam.update(0.016f) }
        assertTrue(cam.currentPitchDegrees <= OrbitCameraController.MAX_PITCH + 0.01f)
        // камера всегда вне сферы модели
        val eye = cam.eye(30f, 0.5f)
        val dist = kotlin.math.sqrt(eye[0] * eye[0] + (eye[1] - 0.5f) * (eye[1] - 0.5f) + eye[2] * eye[2])
        assertTrue(dist > 1f)
        cam.reset()
        repeat(300) { cam.update(0.016f) }
        assertEquals(OrbitCameraController.DEFAULT_YAW, cam.currentYawDegrees, 0.1f)
        assertEquals(1f, cam.currentZoom, 0.01f)
    }

    // ------------------------------------------------------------------ коллекция из 30 моделей

    @Test
    fun catalogHas30ProductsWithOwnModels() {
        assertEquals(30, products.size)
        assertEquals(30, products.map { it.id }.toSet().size)
        assertEquals(30, products.map { it.model3DPath }.toSet().size)   // у каждой карточки своя модель
        assertEquals(30, products.map { it.code }.toSet().size)
        FurnitureCategory.entries.forEach { cat -> assertEquals(cat.name, 5, products.count { it.category == cat }) }
        products.forEach { p ->
            // путь к модели и превью ведёт в папку именно этого товара
            assertEquals("${p.id}/model.glb", p.model3DPath)
            assertEquals("${p.id}/preview.jpg", p.imageUrl)
            assertTrue(p.id, p.id.startsWith(p.code.lowercase() + "_"))
            assertTrue(p.price > 0)
        }
    }

    @Test
    fun everyModelFileExistsIsValidGlbAndMatchesCard() {
        products.forEach { p ->
            val file = File(projectRoot, "models/${p.model3DPath}")
            assertTrue("нет файла $file", file.isFile)
            assertTrue("нет превью ${p.imageUrl}", File(projectRoot, "models/${p.imageUrl}").isFile)
            val bytes = file.readBytes()
            val info = GltfFormat.inspect(bytes, file.path)
            assertEquals(ModelFormat.GLB, info.format)
            assertTrue("внешние ресурсы у ${p.id}: ${info.externalUris}", info.externalUris.isEmpty())
            // карточка заявляет ровно те клипы, что реально есть в файле
            assertEquals(p.id, p.animationNames.sorted(), info.animationNames.sorted())
            p.modelLitePath?.let { lite ->
                val liteInfo = GltfFormat.inspect(File(projectRoot, "models/$lite").readBytes(), lite)
                assertEquals(p.id, info.animationNames.sorted(), liteInfo.animationNames.sorted())
            }
        }
    }

    @Test
    fun animatedProductsAreTheMechanisms() {
        val animated = products.filter { it.hasAnimations }.map { it.code }.toSet()
        assertTrue("анимаций меньше 15: $animated", animated.size >= 15)
        (1..5).forEach { n ->
            assertTrue(animated.contains("Sofa_0$n"))
            assertTrue(animated.contains("Dresser_0$n"))
            assertTrue(animated.contains("Wardrobe_0$n"))
            assertFalse(animated.contains("Chair_0$n"))
            assertFalse(animated.contains("Armchair_0$n"))
        }
        products.filter { it.category == FurnitureCategory.SOFAS }.forEach {
            assertEquals(listOf("Раскладывание", "Складывание"), it.animationNames)
        }
    }

    // ------------------------------------------------------------------ формат файлов 3D

    private fun expectError(bytes: ByteArray, titlePart: String) {
        try {
            GltfFormat.inspect(bytes, "test")
            fail("ожидалась ошибка «$titlePart»")
        } catch (e: ModelLoadException) {
            assertTrue("${e.title} / ${e.details}", e.title.contains(titlePart))
        }
    }

    @Test
    fun formatSniffingExplainsTheRealCause() {
        expectError(ByteArray(0), "пуст")
        expectError("<!DOCTYPE html><html><body>404</body></html>".toByteArray(), "веб-страница")
        expectError("version https://git-lfs.github.com/spec/v1\noid sha256:abc\nsize 1\n".toByteArray(), "Git LFS")
        expectError("BLENDER-v405RENDH".toByteArray(), "Blender")
        expectError(byteArrayOf(0x28, 0xB5.toByte(), 0x2F, 0xFD.toByte(), 1, 2, 3), "Blender")
        expectError(byteArrayOf(1, 2, 3, 4, 5, 6, 7, 8), "Формат не распознан")
        expectError("{\"asset\":{\"version\":\"2.0\"},".toByteArray(), "Некорректный JSON")
        expectError("{\"meshes\":[]}".toByteArray(), "не glTF")
        // обрезанный GLB: заголовок обещает больше, чем пришло
        val real = File(projectRoot, "models/${products.first().model3DPath}").readBytes()
        expectError(real.copyOf(real.size / 2), "не полностью")
    }

    @Test
    fun gltfWithExternalResourcesIsRecognized() {
        val json = """
            {"asset":{"version":"2.0"},
             "buffers":[{"uri":"chair%20body.bin","byteLength":8}],
             "images":[{"uri":"textures/oak.png"},{"uri":"data:image/png;base64,AAAA"}],
             "animations":[{"name":"Открыть","channels":[],"samplers":[]}]}
        """.trimIndent()
        val info = GltfFormat.inspect(json.toByteArray(), "chair.gltf")
        assertEquals(ModelFormat.GLTF, info.format)
        assertEquals(listOf("chair%20body.bin", "textures/oak.png"), info.externalUris)
        assertEquals("chair body.bin", GltfFormat.decodeUri("chair%20body.bin"))
        assertEquals(listOf("Открыть"), info.animationNames)
        expectError(
            "{\"asset\":{\"version\":\"2.0\"},\"extensionsRequired\":[\"EXT_texture_webp\"]}".toByteArray(),
            "неподдерживаемые",
        )
    }
}
