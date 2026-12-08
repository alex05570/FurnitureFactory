package com.example.furniturefactory.presentation.viewer

import android.app.ActivityManager
import android.content.Context
import android.net.Uri
import android.util.LruCache
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.FileNotFoundException
import java.io.IOException
import java.io.InputStream
import java.net.HttpURLConnection
import java.net.SocketTimeoutException
import java.net.URL
import java.net.UnknownHostException

/**
 * Где лежит модель. Путь из каталога разбирается один раз, а внешние ресурсы `.gltf`
 * (BIN-буферы, текстуры) ищутся относительно файла модели — так, как требует спецификация glTF.
 *
 *  * `sofa_01_lumen/model.glb`, `assets/...`, `file:///android_asset/...` — файл из assets APK;
 *  * `/data/.../model.glb`, `file:///...` — файл во внутреннем/внешнем хранилище;
 *  * `content://...` — файл, выбранный через системный диалог;
 *  * `https://...` — загрузка с сервера фабрики.
 */
sealed class ModelLocation {
    abstract val display: String
    abstract val cacheKey: String
    abstract fun resolve(relative: String): ModelLocation

    data class Asset(val path: String) : ModelLocation() {
        override val display get() = "assets/$path"
        override val cacheKey get() = "asset:$path"
        override fun resolve(relative: String): ModelLocation {
            val dir = path.substringBeforeLast('/', "")
            return Asset(ModelLocation.normalize(if (dir.isEmpty()) relative else "$dir/$relative", display))
        }
    }

    data class LocalFile(val file: File) : ModelLocation() {
        override val display get() = file.path
        override val cacheKey get() = "file:${file.path}"
        override fun resolve(relative: String): ModelLocation = LocalFile(File(file.parentFile, relative).canonicalFile)
    }

    data class Remote(val url: URL) : ModelLocation() {
        override val display get() = url.toString()
        override val cacheKey get() = "url:$url"
        override fun resolve(relative: String): ModelLocation = Remote(URL(url, relative.replace(" ", "%20")))
    }

    data class Content(val uri: Uri) : ModelLocation() {
        override val display get() = uri.toString()
        override val cacheKey get() = "content:$uri"
        override fun resolve(relative: String): ModelLocation = throw ModelLoadException(
            "Внешние ресурсы модели недоступны",
            "Файл из content:// не может ссылаться на соседние файлы ($relative). Используйте GLB со встроенными текстурами.",
        )
    }

    companion object {
        fun parse(path: String): ModelLocation {
            val p = path.trim()
            if (p.isEmpty()) throw ModelLoadException("Не указан файл 3D-модели", "У товара пустой путь к модели")
            return when {
                p.startsWith("http://", true) || p.startsWith("https://", true) -> Remote(URL(p))
                p.startsWith("content://", true) -> Content(Uri.parse(p))
                p.startsWith("file:///android_asset/") -> Asset(normalize(p.removePrefix("file:///android_asset/"), p))
                p.startsWith("file://") -> LocalFile(File(Uri.parse(p).path ?: p.removePrefix("file://")))
                p.startsWith("/") -> LocalFile(File(p))
                else -> Asset(normalize(p.removePrefix("assets/"), p))
            }
        }

        /** Убирает «.» и «..» из пути внутри assets (AssetManager их не понимает). */
        internal fun normalize(path: String, source: String): String {
            val out = ArrayDeque<String>()
            for (seg in path.replace('\\', '/').split('/')) {
                when (seg) {
                    "", "." -> Unit
                    ".." -> if (out.isEmpty()) {
                        throw ModelLoadException("Некорректный путь к ресурсу модели", "Путь выходит за пределы assets: $source")
                    } else out.removeLast()
                    else -> out.addLast(seg)
                }
            }
            return out.joinToString("/")
        }
    }
}

/** Готовые к передаче в движок данные: основной файл и все его внешние ресурсы. */
class LoadedModel(
    val location: ModelLocation,
    val bytes: ByteArray,
    val info: GltfInfo,
    /** Ключ — URI ресурса в точности как в JSON glTF (так его спрашивает gltfio). */
    val resources: Map<String, ByteArray>,
)

/**
 * Загрузка модели в фоне + LRU-кэш байтов в памяти (повторное открытие товара не читает файл заново).
 *
 * Цепочка: путь из карточки → [ModelLocation] → байты файла (assets / файл / content / сеть
 * с таймаутами) → проверка сигнатуры и JSON ([GltfFormat]) → загрузка BIN и текстур для `.gltf`
 * → [FilamentSceneHost.loadModel]. Любая ошибка — [ModelLoadException] с понятным текстом.
 */
object ModelAssetCache {

    private val cache = object : LruCache<String, ByteArray>(MAX_CACHE_BYTES) {
        override fun sizeOf(key: String, value: ByteArray): Int = value.size
    }

    suspend fun loadModel(context: Context, path: String): LoadedModel {
        val location = ModelLocation.parse(path)
        val bytes = read(context, location)
        val info = withContext(Dispatchers.Default) { GltfFormat.inspect(bytes, location.display) }
        val resources = LinkedHashMap<String, ByteArray>()
        for (uri in info.externalUris) {
            val target = if (uri.contains("://")) ModelLocation.parse(uri) else location.resolve(GltfFormat.decodeUri(uri))
            resources[uri] = try {
                read(context, target)
            } catch (e: ModelLoadException) {
                val isImage = uri.substringAfterLast('.').lowercase() in IMAGE_EXT
                throw ModelLoadException(
                    if (isImage) "Отсутствует текстура модели" else "Отсутствует ресурс модели",
                    "«$uri» (${target.display}): ${e.details ?: e.title}",
                    e,
                )
            }
        }
        return LoadedModel(location, bytes, info, resources)
    }

    private suspend fun read(context: Context, location: ModelLocation): ByteArray {
        cache.get(location.cacheKey)?.let { return it }
        val bytes = withContext(Dispatchers.IO) { readUncached(context.applicationContext, location) }
        if (bytes.size <= MAX_CACHE_BYTES / 3) cache.put(location.cacheKey, bytes)
        return bytes
    }

    private fun readUncached(context: Context, location: ModelLocation): ByteArray = when (location) {
        is ModelLocation.Asset -> try {
            context.assets.open(location.path).use { readLimited(it, location.display) }
        } catch (e: FileNotFoundException) {
            throw ModelLoadException("3D-модель не найдена", "В приложении нет файла ${location.display}", e)
        }
        is ModelLocation.LocalFile -> {
            val f = location.file
            when {
                !f.exists() -> throw ModelLoadException("3D-модель не найдена", "Нет файла ${f.path}")
                f.isDirectory -> throw ModelLoadException("Указана папка, а не файл модели", f.path)
                !f.canRead() -> throw ModelLoadException("Нет доступа к файлу модели", f.path)
                else -> f.inputStream().use { readLimited(it, f.path) }
            }
        }
        is ModelLocation.Content -> try {
            context.contentResolver.openInputStream(location.uri)?.use { readLimited(it, location.display) }
                ?: throw ModelLoadException("3D-модель не найдена", location.display)
        } catch (e: FileNotFoundException) {
            throw ModelLoadException("3D-модель не найдена", location.display, e)
        } catch (e: SecurityException) {
            throw ModelLoadException("Нет доступа к файлу модели", location.display, e)
        }
        is ModelLocation.Remote -> download(location.url)
    }

    private fun download(url: URL): ByteArray {
        val conn = try {
            url.openConnection() as HttpURLConnection
        } catch (e: IOException) {
            throw ModelLoadException("Ошибка сетевой загрузки", e.message ?: url.toString(), e)
        }
        conn.connectTimeout = CONNECT_TIMEOUT_MS
        conn.readTimeout = READ_TIMEOUT_MS
        conn.instanceFollowRedirects = true
        conn.setRequestProperty("Accept", "model/gltf-binary, model/gltf+json, application/octet-stream, */*")
        try {
            val code = conn.responseCode
            if (code !in 200..299) throw ModelLoadException("Ошибка сетевой загрузки", "Сервер ответил HTTP $code: $url")
            val type = conn.contentType.orEmpty().lowercase()
            if (type.startsWith("text/html")) {
                throw ModelLoadException("Вместо 3D-модели получена веб-страница", "Сервер вернул $type вместо glTF/GLB: $url")
            }
            val declared = conn.contentLengthLong
            if (declared > MAX_MODEL_BYTES) throw ModelLoadException("Файл модели слишком большой", "$declared байт: $url")
            val bytes = conn.inputStream.use { readLimited(it, url.toString()) }
            if (declared > 0 && bytes.size.toLong() != declared) {
                throw ModelLoadException("Файл 3D-модели загружен не полностью", "Получено ${bytes.size} из $declared байт: $url")
            }
            return bytes
        } catch (e: ModelLoadException) {
            throw e
        } catch (e: SocketTimeoutException) {
            throw ModelLoadException("Превышено время ожидания", "Сервер не ответил вовремя: $url", e)
        } catch (e: UnknownHostException) {
            throw ModelLoadException("Нет подключения к сети", "Не удалось найти сервер ${url.host}", e)
        } catch (e: SecurityException) {
            throw ModelLoadException("Нет разрешения на доступ к сети", e.message, e)
        } catch (e: IOException) {
            throw ModelLoadException("Ошибка сетевой загрузки", e.message ?: url.toString(), e)
        } finally {
            conn.disconnect()
        }
    }

    private fun readLimited(input: InputStream, source: String): ByteArray {
        val out = ByteArrayOutputStream(64 * 1024)
        val buf = ByteArray(64 * 1024)
        var total = 0L
        while (true) {
            val n = input.read(buf)
            if (n < 0) break
            total += n
            if (total > MAX_MODEL_BYTES) throw ModelLoadException("Файл модели слишком большой", "Больше ${MAX_MODEL_BYTES / 1024 / 1024} МБ: $source")
            out.write(buf, 0, n)
        }
        return out.toByteArray()
    }

    fun clear() = cache.evictAll()

    private val IMAGE_EXT = setOf("png", "jpg", "jpeg", "webp", "ktx2", "basis")
    private const val MAX_CACHE_BYTES = 64 * 1024 * 1024
    private const val MAX_MODEL_BYTES = 256L * 1024 * 1024
    private const val CONNECT_TIMEOUT_MS = 15_000
    private const val READ_TIMEOUT_MS = 30_000
}

object DeviceProfile {
    /** Слабое устройство — используем облегчённую модель и упрощённую графику. */
    fun isLowEnd(context: Context): Boolean {
        val am = context.getSystemService(Context.ACTIVITY_SERVICE) as? ActivityManager ?: return false
        if (am.isLowRamDevice) return true
        val info = ActivityManager.MemoryInfo()
        am.getMemoryInfo(info)
        return info.totalMem < 3L * 1024 * 1024 * 1024 || am.memoryClass <= 128
    }
}
