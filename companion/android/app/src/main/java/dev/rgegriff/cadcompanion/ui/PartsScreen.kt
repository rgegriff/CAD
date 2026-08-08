package dev.rgegriff.cadcompanion.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Card
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import dev.rgegriff.cadcompanion.data.CadApi
import dev.rgegriff.cadcompanion.data.PartInfo

@Composable
fun PartsScreen(onOpen: (String) -> Unit) {
    val context = LocalContext.current
    var parts by remember { mutableStateOf<List<PartInfo>>(emptyList()) }
    var error by remember { mutableStateOf<String?>(null) }
    var reload by remember { mutableIntStateOf(0) }

    LaunchedEffect(reload) {
        error = null
        runCatching { CadApi(Prefs.serverUrl(context)!!).listParts() }
            .onSuccess { parts = it }
            .onFailure { error = it.message }
    }

    Column(Modifier.fillMaxSize().safeDrawingPadding().padding(16.dp)) {
        Row {
            Text("Parts", Modifier.weight(1f))
            TextButton(onClick = { reload++ }) { Text("Refresh") }
        }
        error?.let { Text("Error: $it") }
        LazyColumn {
            items(parts) { part ->
                Card(
                    Modifier.fillMaxWidth().padding(vertical = 4.dp)
                        .clickable(enabled = part.built) { onOpen(part.name) },
                ) {
                    Text(
                        part.name + if (part.built) "" else "  (not built yet)",
                        Modifier.padding(16.dp),
                    )
                }
            }
        }
    }
}
