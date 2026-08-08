package dev.rgegriff.cadcompanion.data

import android.content.Context
import java.io.File

object GlbCache {
    private fun file(c: Context, part: String) =
        File(c.filesDir, "models/$part.glb").apply { parentFile?.mkdirs() }

    fun save(c: Context, part: String, bytes: ByteArray) = file(c, part).writeBytes(bytes)
    fun load(c: Context, part: String): ByteArray? =
        file(c, part).takeIf { it.exists() }?.readBytes()
}
