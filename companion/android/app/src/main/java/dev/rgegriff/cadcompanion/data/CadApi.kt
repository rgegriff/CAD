package dev.rgegriff.cadcompanion.data

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.IOException

class CadApi(baseUrl: String, private val client: OkHttpClient = OkHttpClient()) {
    private val base = baseUrl.trimEnd('/')

    suspend fun listParts(): List<PartInfo> = withContext(Dispatchers.IO) {
        get("$base/parts") { body -> json.decodeFromString<List<PartInfo>>(body.string()) }
    }

    suspend fun fetchGlb(name: String): ByteArray = withContext(Dispatchers.IO) {
        get("$base/parts/$name.glb") { body -> body.bytes() }
    }

    private inline fun <T> get(url: String, read: (okhttp3.ResponseBody) -> T): T =
        client.newCall(Request.Builder().url(url).build()).execute().use { resp ->
            if (!resp.isSuccessful) throw IOException("HTTP ${resp.code} for $url")
            read(resp.body!!)
        }
}
