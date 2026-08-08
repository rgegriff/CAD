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

// temporary stub at the bottom of AppNav.kt, replaced in Task 6
@Composable
fun ViewerScreen(part: String) { androidx.compose.material3.Text("viewer: $part") }
