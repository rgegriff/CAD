package dev.rgegriff.cadcompanion.data

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.IOException

class CadApiHttpException(val code: Int, val body: String) : IOException("HTTP $code: $body")

class CadApi(baseUrl: String, private val client: OkHttpClient = OkHttpClient()) {
    private val base = baseUrl.trimEnd('/')

    suspend fun listParts(): List<PartInfo> = withContext(Dispatchers.IO) {
        get("$base/parts") { body -> json.decodeFromString<List<PartInfo>>(body.string()) }
    }

    suspend fun fetchGlb(name: String): ByteArray = withContext(Dispatchers.IO) {
        get("$base/parts/$name.glb") { body -> body.bytes() }
    }

    suspend fun fetchSceneManifest(part: String, mode: String, t: Double? = null): SceneManifest = withContext(Dispatchers.IO) {
        val url = buildString {
            append("$base/parts/$part/scene?mode=$mode")
            if (t != null) {
                append("&t=$t")
            }
        }
        get(url) { body -> json.decodeFromString<SceneManifest>(body.string()) }
    }

    suspend fun fetchUrl(url: String): ByteArray = withContext(Dispatchers.IO) {
        val fullUrl = if (url.startsWith("http")) url else "$base$url"
        get(fullUrl) { body -> body.bytes() }
    }

    private inline fun <T> get(url: String, read: (okhttp3.ResponseBody) -> T): T =
        client.newCall(Request.Builder().url(url).build()).execute().use { resp ->
            if (!resp.isSuccessful) {
                val errorBody = resp.body?.string() ?: ""
                throw CadApiHttpException(resp.code, errorBody)
            }
            read(resp.body!!)
        }
}
