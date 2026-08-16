package dev.rgegriff.cadcompanion.ui

import android.content.Context
import androidx.compose.runtime.Composable
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController

object Prefs {
    private fun prefs(c: Context) = c.getSharedPreferences("cadcompanion", Context.MODE_PRIVATE)
    fun serverUrl(c: Context): String? = prefs(c).getString("server_url", null)
    fun saveServerUrl(c: Context, url: String) =
        prefs(c).edit().putString("server_url", url).apply()

    // Stored as a string (not a Float) so the prefilled dialog text is exactly what the
    // user typed last, with no float round-trip noise (e.g. 0.3f.toDouble() artifacts).
    fun overageT(c: Context): Double =
        prefs(c).getString("overage_t", null)?.toDoubleOrNull() ?: 0.3
    fun saveOverageT(c: Context, t: Double) =
        prefs(c).edit().putString("overage_t", t.toString()).apply()
}

@Composable
fun AppNav() {
    val nav = rememberNavController()
    NavHost(nav, startDestination = "connect") {
        composable("connect") { ConnectScreen(onConnect = { nav.navigate("parts") }) }
        composable("parts") { PartsScreen(onOpen = { nav.navigate("viewer/$it") }) }
        composable("viewer/{part}") { back ->
            ViewerScreen(part = back.arguments?.getString("part") ?: return@composable)
        }
    }
}
