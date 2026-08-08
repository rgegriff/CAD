package dev.rgegriff.cadcompanion.data

import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

val json = Json { ignoreUnknownKeys = true }

@Serializable
data class PartInfo(val name: String, val built: Boolean)

@Serializable
data class ServeEvent(
    val event: String,
    val part: String? = null,
    val traceback: String? = null,
)
