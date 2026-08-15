package dev.rgegriff.cadcompanion.data

import kotlinx.serialization.Serializable

@Serializable
data class SceneManifest(
    val part: String,
    val mode: String,
    val t: Double? = null,
    val elements: List<SceneElementInfo>
)

@Serializable
data class SceneElementInfo(
    val key: String,
    val name: String,
    val url: String,
    val color: List<Double>,
    val alpha: Double,
    val enabled: Boolean
)
