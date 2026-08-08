package dev.rgegriff.cadcompanion.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp

// These are the current tailnet names; edit if the serve host changes.
private val PRESETS = listOf(
    "desktop" to "http://pop-os:8788",
    "homelab" to "http://mitra-evo:8788",
)

@Composable
fun ConnectScreen(onConnect: () -> Unit) {
    val context = LocalContext.current
    var url by remember { mutableStateOf(Prefs.serverUrl(context) ?: PRESETS.first().second) }

    Column(
        Modifier.fillMaxSize().safeDrawingPadding().padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp, Alignment.CenterVertically),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Text("CAD Companion")
        OutlinedTextField(url, { url = it }, Modifier.fillMaxWidth(), label = { Text("Server") })
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            PRESETS.forEach { (name, preset) ->
                AssistChip(onClick = { url = preset }, label = { Text(name) })
            }
        }
        Button(onClick = {
            Prefs.saveServerUrl(context, url.trim())
            onConnect()
        }) { Text("Connect") }
    }
}
