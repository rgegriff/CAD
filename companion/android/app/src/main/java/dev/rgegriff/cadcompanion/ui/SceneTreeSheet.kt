package dev.rgegriff.cadcompanion.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.Checkbox
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import dev.rgegriff.cadcompanion.data.GlbMesh
import dev.rgegriff.cadcompanion.data.SceneElementInfo
import io.github.sceneview.node.ModelNode

/**
 * One loaded scene element: its manifest info + its ModelNode + its parsed triangle mesh (for
 * measure's ray-triangle hit testing — see ui/Measure.kt).
 *
 * [enabled] is the *displayed* state (may diverge from [info].enabled once the user toggles
 * it in the tree sheet); it drives childNodes membership. The node is loaded regardless of
 * enabled so toggling is instant — no refetch.
 */
class SceneElementState(val info: SceneElementInfo, val node: ModelNode, val mesh: GlbMesh) {
    var enabled by mutableStateOf(info.enabled)
}

/** Bottom sheet structure tree: checkbox + color swatch + name per element. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SceneTreeSheet(
    elements: List<SceneElementState>,
    onToggle: (SceneElementState) -> Unit,
    onDismiss: () -> Unit,
) {
    ModalBottomSheet(onDismissRequest = onDismiss) {
        Column(Modifier.padding(bottom = 24.dp)) {
            Text(
                "Structure",
                Modifier.padding(horizontal = 16.dp, vertical = 8.dp),
                style = MaterialTheme.typography.titleMedium,
            )
            if (elements.isEmpty()) {
                Text("no elements", Modifier.padding(horizontal = 16.dp, vertical = 8.dp))
            }
            elements.forEach { el ->
                Row(
                    Modifier.fillMaxWidth()
                        .clickable { onToggle(el) }
                        .padding(horizontal = 16.dp, vertical = 4.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Checkbox(checked = el.enabled, onCheckedChange = { onToggle(el) })
                    val c = el.info.color
                    Spacer(Modifier.width(4.dp))
                    Box(
                        Modifier.size(18.dp)
                            .clip(CircleShape)
                            .background(
                                Color(
                                    red = c.getOrElse(0) { 0.5 }.toFloat(),
                                    green = c.getOrElse(1) { 0.5 }.toFloat(),
                                    blue = c.getOrElse(2) { 0.5 }.toFloat(),
                                    alpha = el.info.alpha.toFloat().coerceIn(0f, 1f),
                                ),
                            ),
                    )
                    Spacer(Modifier.width(12.dp))
                    Text(el.info.name)
                }
            }
        }
    }
}
