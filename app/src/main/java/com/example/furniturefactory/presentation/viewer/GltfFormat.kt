package com.example.furniturefactory.presentation.viewer

import com.example.furniturefactory.data.local.MiniJson
import com.example.furniturefactory.data.local.asList
import com.example.furniturefactory.data.local.asObj
import com.example.furniturefactory.data.local.str
import java.net.URLDecoder

/** Ошибка загрузки модели с понятным пользователю заголовком и техническими подробностями. */
class ModelLoadException(
    val title: String,
    val details: String? = null,
    cause: Throwable? = null,
) : Exception(details ?: title, cause)

enum class ModelFormat { GLB, GLTF }

/** Что известно о файле до передачи в Filament: формат, внешние ресурсы, обязательные расширения. */
data class GltfInfo(
    val format: ModelFormat,
    /** URI внешних буферов и изображений (кроме встроенных data:-URI) — в том виде, как они записаны в JSON. */
    val externalUris: List<String>,
    val extensionsRequired: List<String>,
    /** Имена анимационных клипов в файле (пустая строка — клип без имени). */
    val animationNames: List<String>,
) {
    val animationCount: Int get() = animationNames.size
}

/**
 * Проверка содержимого файла модели по сигнатуре, а не по расширению имени.
 *
 * Раньше в загрузчик без проверки уходили любые байты, и всё, что gltfio не смог принять
 * (`.gltf` без своих .bin/текстур, HTML-страница вместо файла, указатель Git LFS,
 * исходник .blend с расширением .glb), заканчивалось одним сообщением
 * «Формат не распознан как glTF/GLB». Теперь причина определяется до загрузки в движок.
 * Чистый Kotlin — покрыт юнит-тестами.
 */
object GltfFormat {

    const val GLB_MAGIC = 0x46546C67      // "glTF"
    private const val CHUNK_JSON = 0x4E4F534A
    private const val CHUNK_BIN = 0x004E4942

    /** Расширения glTF, которые поддерживает gltfio (Filament 1.5x+). */
    val SUPPORTED_EXTENSIONS = setOf(
        "KHR_draco_mesh_compression",
        "KHR_lights_punctual",
        "KHR_materials_clearcoat",
        "KHR_materials_emissive_strength",
        "KHR_materials_ior",
        "KHR_materials_pbrSpecularGlossiness",
        "KHR_materials_sheen",
        "KHR_materials_specular",
        "KHR_materials_transmission",
        "KHR_materials_unlit",
        "KHR_materials_variants",
        "KHR_materials_volume",
        "KHR_mesh_quantization",
        "KHR_texture_basisu",
        "KHR_texture_transform",
        "EXT_meshopt_compression",
    )

    fun detect(bytes: ByteArray, source: String): ModelFormat {
        if (bytes.isEmpty()) throw ModelLoadException("Файл 3D-модели пуст", source)
        if (bytes.size >= 4 && le32(bytes, 0) == GLB_MAGIC) {
            if (bytes.size < 20) throw ModelLoadException("Файл 3D-модели повреждён", "GLB обрезан (${bytes.size} байт): $source")
            val version = le32(bytes, 4)
            if (version != 2) throw ModelLoadException("Неподдерживаемая версия glTF", "GLB версии $version, нужна 2.0: $source")
            val declared = le32(bytes, 8).toLong() and 0xFFFFFFFFL
            if (declared > bytes.size) {
                throw ModelLoadException(
                    "Файл 3D-модели загружен не полностью",
                    "В заголовке GLB $declared байт, получено ${bytes.size}: $source",
                )
            }
            if (le32(bytes, 16) != CHUNK_JSON) throw ModelLoadException("Файл 3D-модели повреждён", "В GLB нет JSON-блока: $source")
            return ModelFormat.GLB
        }
        if (startsWith(bytes, byteArrayOf('B'.code.toByte(), 'L'.code.toByte(), 'E'.code.toByte(), 'N'.code.toByte(), 'D'.code.toByte())) ||
            startsWith(bytes, byteArrayOf(0x28, 0xB5.toByte(), 0x2F, 0xFD.toByte()))
        ) {
            throw ModelLoadException(
                "Это файл Blender, а не glTF",
                "Исходник .blend нельзя показать в приложении — экспортируйте модель в glTF Binary (.glb): $source",
            )
        }
        if (startsWith(bytes, byteArrayOf(0x50, 0x4B, 0x03, 0x04))) {
            throw ModelLoadException("Вместо модели получен ZIP-архив", "Распакуйте архив и укажите путь к .glb/.gltf: $source")
        }
        val head = textHead(bytes)
        return when {
            head.startsWith("{") -> ModelFormat.GLTF
            head.startsWith("version https://git-lfs") -> throw ModelLoadException(
                "Файл модели не скачан из Git LFS",
                "Вместо GLB лежит текстовый указатель Git LFS — выполните «git lfs pull»: $source",
            )
            head.startsWith("<") -> throw ModelLoadException(
                "Вместо 3D-модели получена веб-страница",
                "По адресу находится HTML (страница ошибки, авторизации или каталога), а не glTF/GLB: $source",
            )
            else -> throw ModelLoadException(
                "Формат не распознан как glTF/GLB",
                "Первые байты файла: ${hex(bytes, 8)}. Ожидался GLB (glTF Binary) или JSON glTF: $source",
            )
        }
    }

    /** Разбирает JSON-часть модели: внешние ресурсы, обязательные расширения, анимации. */
    fun inspect(bytes: ByteArray, source: String): GltfInfo {
        val format = detect(bytes, source)
        val jsonText = when (format) {
            ModelFormat.GLB -> {
                val len = le32(bytes, 12)
                if (len <= 0 || 20L + len > bytes.size) throw ModelLoadException("Файл 3D-модели повреждён", "Неверная длина JSON-блока GLB: $source")
                String(bytes, 20, len, Charsets.UTF_8)
            }
            ModelFormat.GLTF -> String(bytes, Charsets.UTF_8)
        }
        val root = try {
            MiniJson.parse(jsonText).asObj()
        } catch (e: MiniJson.ParseException) {
            throw ModelLoadException("Некорректный JSON glTF", "${e.message}: $source", e)
        }
        val asset = root["asset"].asObj()
        if (asset.isEmpty()) throw ModelLoadException("Это JSON, но не glTF", "Нет обязательного раздела \"asset\": $source")
        val version = asset.str("version") ?: ""
        if (!version.startsWith("2")) throw ModelLoadException("Неподдерживаемая версия glTF", "asset.version = \"$version\", нужна 2.0: $source")

        val uris = mutableListOf<String>()
        root["buffers"].asList().forEachIndexed { i, b ->
            val uri = b.asObj().str("uri")
            when {
                uri == null && format == ModelFormat.GLTF ->
                    throw ModelLoadException("Некорректный glTF", "У буфера #$i нет uri, а BIN-блока в .gltf не бывает: $source")
                uri != null && !uri.startsWith("data:") -> uris += uri
            }
        }
        root["images"].asList().forEach { img ->
            val uri = img.asObj().str("uri")
            if (uri != null && !uri.startsWith("data:")) uris += uri
        }
        if (format == ModelFormat.GLB && root["buffers"].asList().any { it.asObj()["uri"] == null }) {
            if (!hasBinChunk(bytes)) throw ModelLoadException("Файл 3D-модели повреждён", "GLB ссылается на BIN-блок, но его нет: $source")
        }
        val required = root["extensionsRequired"].asList().filterIsInstance<String>()
        val unsupported = required.filter { it !in SUPPORTED_EXTENSIONS }
        if (unsupported.isNotEmpty()) {
            throw ModelLoadException(
                "Модель использует неподдерживаемые ресурсы",
                "Расширения glTF не поддерживаются 3D-движком: ${unsupported.joinToString()}. " +
                    "Экспортируйте без них (например, текстуры PNG/JPEG вместо WebP): $source",
            )
        }
        val clips = root["animations"].asList().map { it.asObj().str("name") ?: "" }
        return GltfInfo(format, uris.distinct(), required, clips)
    }

    /** Путь ресурса относительно файла модели: glTF хранит URI в percent-encoding. */
    fun decodeUri(uri: String): String = try {
        URLDecoder.decode(uri.replace("+", "%2B"), "UTF-8")
    } catch (e: IllegalArgumentException) {
        uri
    }

    private fun hasBinChunk(bytes: ByteArray): Boolean {
        val jsonLen = le32(bytes, 12)
        val off = 20 + jsonLen
        return off + 8 <= bytes.size && le32(bytes, off + 4) == CHUNK_BIN
    }

    private fun le32(b: ByteArray, off: Int): Int =
        (b[off].toInt() and 0xFF) or ((b[off + 1].toInt() and 0xFF) shl 8) or
            ((b[off + 2].toInt() and 0xFF) shl 16) or ((b[off + 3].toInt() and 0xFF) shl 24)

    private fun startsWith(b: ByteArray, prefix: ByteArray): Boolean =
        b.size >= prefix.size && prefix.indices.all { b[it] == prefix[it] }

    private fun textHead(b: ByteArray): String {
        var start = 0
        if (b.size >= 3 && b[0] == 0xEF.toByte() && b[1] == 0xBB.toByte() && b[2] == 0xBF.toByte()) start = 3
        return String(b, start, minOf(512, b.size - start), Charsets.UTF_8).trimStart().lowercase()
    }

    private fun hex(b: ByteArray, n: Int) = b.take(n).joinToString(" ") { "%02X".format(it) }
}
