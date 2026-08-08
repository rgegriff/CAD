# Android CAD Companion App Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Native Android app (phone = live 3D display) that lists parts from `cad serve`, renders GLBs with touch orbit/pan/zoom, live-reloads on save, shows build errors, and has a dock mode.

**Architecture:** Kotlin + Jetpack Compose, SceneView (Filament) for rendering, OkHttp for REST + WebSocket, kotlinx-serialization for the tiny JSON protocol. Lives in `companion/android/` inside the CAD repo. Talks to `cad serve` (plan `2026-08-08-cad-serve.md`) over the tailnet. Spec: `docs/superpowers/specs/2026-08-08-android-cad-viewer-design.md`.

**Tech Stack:** JDK 17 (Temurin), Android SDK platform 35, Gradle 8.10.2 wrapper, AGP 8.7.3, Kotlin 2.0.21, Compose BOM 2024.12.01, SceneView 2.2.1, OkHttp 4.12.0, kotlinx-serialization-json 1.7.3, MockWebServer for tests.

## Global Constraints

- Package: `dev.rgegriff.cadcompanion` (NOT `in.rgegriff` — `in` is a Kotlin keyword and would force backticked package names everywhere).
- minSdk 28, compileSdk 35, targetSdk 35. Phone is a Pixel Fold on current Android.
- Env for every Gradle command: `export JAVA_HOME=$HOME/.jdks/temurin-17 ANDROID_HOME=$HOME/Android/Sdk`.
- Server protocol (from the cad-serve plan): `GET /parts` → `[{"name","built"}]`; `GET /parts/{name}.glb` → `model/gltf-binary`; `WS /ws` pushes `{"event":"updated","part":...}` or `{"event":"error","part":...,"traceback":...}`. Default port **8788**, plain HTTP (tailnet is the security boundary) — the manifest MUST allow cleartext.
- NEVER add a Co-Authored-By or any AI trailer to commits (George's standing rule).
- Version pins above are known-good as of writing; if a pinned artifact 404s at execution time, bump to the nearest available patch release and note it in the commit message.
- Unit tests are JVM-only (client/protocol layer). UI is verified hands-on on the phone — matches the spec's hobby-light testing stance.

---

### Task 1: Toolchain — JDK 17, modern SDK, Gradle bootstrap

**Files:**
- Create: `~/.jdks/temurin-17/` (outside repo), `~/Android/Sdk/cmdline-tools/latest/`, `~/.local/share/gradle-8.10.2/`

**Interfaces:**
- Produces: working `java`, `sdkmanager`, platform-35 + build-tools 35.0.0, and a `gradle` binary used once in Task 2 to generate the wrapper. Existing SDK at `~/Android/Sdk` is platform-30-era; we add alongside, delete nothing.

- [ ] **Step 1: Install Temurin JDK 17**

```bash
mkdir -p ~/.jdks && cd ~/.jdks
curl -fsSL -o jdk17.tar.gz "https://api.adoptium.net/v3/binary/latest/17/ga/linux/x64/jdk/hotspot/normal/eclipse"
tar xzf jdk17.tar.gz && rm jdk17.tar.gz
mv jdk-17* temurin-17
~/.jdks/temurin-17/bin/java -version   # expect: openjdk version "17.x"
```

- [ ] **Step 2: Install Android cmdline-tools + SDK 35**

```bash
cd ~/Android/Sdk
curl -fsSL -o clt.zip "https://dl.google.com/android/repository/commandlinetools-linux-11076708_latest.zip"
mkdir -p cmdline-tools && unzip -q clt.zip -d cmdline-tools && rm clt.zip
mv cmdline-tools/cmdline-tools cmdline-tools/latest
export JAVA_HOME=$HOME/.jdks/temurin-17
yes | cmdline-tools/latest/bin/sdkmanager --licenses
cmdline-tools/latest/bin/sdkmanager "platform-tools" "platforms;android-35" "build-tools;35.0.0"
cmdline-tools/latest/bin/sdkmanager --list_installed   # expect the three above
```

- [ ] **Step 3: Bootstrap Gradle (wrapper generator only)**

```bash
mkdir -p ~/.local/share && cd ~/.local/share
curl -fsSL -o gradle.zip "https://services.gradle.org/distributions/gradle-8.10.2-bin.zip"
unzip -q gradle.zip && rm gradle.zip
JAVA_HOME=$HOME/.jdks/temurin-17 ~/.local/share/gradle-8.10.2/bin/gradle --version  # expect Gradle 8.10.2
```

- [ ] **Step 4: Verify adb sees the phone (needs George + phone once)**

Phone: Settings → Developer options → Wireless debugging → pair. Then:

```bash
~/Android/Sdk/platform-tools/adb devices   # expect one "device" line
```

If George isn't around, continue — device is only needed from Task 4 on.

(Nothing to commit — toolchain lives outside the repo.)

---

### Task 2: Project scaffold — empty Compose app that builds

**Files:**
- Create: `companion/android/settings.gradle.kts`, `build.gradle.kts`, `gradle.properties`, `gradle/libs.versions.toml`, `app/build.gradle.kts`, `app/src/main/AndroidManifest.xml`, `app/src/main/java/dev/rgegriff/cadcompanion/MainActivity.kt`, `companion/android/.gitignore`
- Create (generated): `gradlew`, `gradlew.bat`, `gradle/wrapper/*`

**Interfaces:**
- Produces: `./gradlew assembleDebug` → `app/build/outputs/apk/debug/app-debug.apk`. All later tasks build on this module.

- [ ] **Step 1: Write the Gradle files**

`companion/android/settings.gradle.kts`:
```kotlin
pluginManagement {
    repositories { google(); mavenCentral(); gradlePluginPortal() }
}
dependencyResolutionManagement {
    repositories { google(); mavenCentral() }
}
rootProject.name = "cadcompanion"
include(":app")
```

`companion/android/build.gradle.kts`:
```kotlin
plugins {
    alias(libs.plugins.android.application) apply false
    alias(libs.plugins.kotlin.android) apply false
    alias(libs.plugins.kotlin.compose) apply false
    alias(libs.plugins.kotlin.serialization) apply false
}
```

`companion/android/gradle.properties`:
```properties
org.gradle.jvmargs=-Xmx2g
android.useAndroidX=true
```

`companion/android/gradle/libs.versions.toml`:
```toml
[versions]
agp = "8.7.3"
kotlin = "2.0.21"
composeBom = "2024.12.01"
sceneview = "2.2.1"
okhttp = "4.12.0"
kotlinxSerialization = "1.7.3"
navigation = "2.8.5"
activity = "1.9.3"
lifecycle = "2.8.7"

[libraries]
compose-bom = { group = "androidx.compose", name = "compose-bom", version.ref = "composeBom" }
compose-material3 = { group = "androidx.compose.material3", name = "material3" }
compose-ui = { group = "androidx.compose.ui", name = "ui" }
activity-compose = { group = "androidx.activity", name = "activity-compose", version.ref = "activity" }
lifecycle-viewmodel-compose = { group = "androidx.lifecycle", name = "lifecycle-viewmodel-compose", version.ref = "lifecycle" }
navigation-compose = { group = "androidx.navigation", name = "navigation-compose", version.ref = "navigation" }
sceneview = { group = "io.github.sceneview", name = "sceneview", version.ref = "sceneview" }
okhttp = { group = "com.squareup.okhttp3", name = "okhttp", version.ref = "okhttp" }
okhttp-mockwebserver = { group = "com.squareup.okhttp3", name = "mockwebserver", version.ref = "okhttp" }
kotlinx-serialization-json = { group = "org.jetbrains.kotlinx", name = "kotlinx-serialization-json", version.ref = "kotlinxSerialization" }
junit = { group = "junit", name = "junit", version = "4.13.2" }
kotlinx-coroutines-test = { group = "org.jetbrains.kotlinx", name = "kotlinx-coroutines-test", version = "1.9.0" }

[plugins]
android-application = { id = "com.android.application", version.ref = "agp" }
kotlin-android = { id = "org.jetbrains.kotlin.android", version.ref = "kotlin" }
kotlin-compose = { id = "org.jetbrains.kotlin.plugin.compose", version.ref = "kotlin" }
kotlin-serialization = { id = "org.jetbrains.kotlin.plugin.serialization", version.ref = "kotlin" }
```

`companion/android/app/build.gradle.kts`:
```kotlin
plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.kotlin.serialization)
}

android {
    namespace = "dev.rgegriff.cadcompanion"
    compileSdk = 35
    defaultConfig {
        applicationId = "dev.rgegriff.cadcompanion"
        minSdk = 28
        targetSdk = 35
        versionCode = 1
        versionName = "0.1"
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
}

dependencies {
    implementation(platform(libs.compose.bom))
    implementation(libs.compose.ui)
    implementation(libs.compose.material3)
    implementation(libs.activity.compose)
    implementation(libs.lifecycle.viewmodel.compose)
    implementation(libs.navigation.compose)
    implementation(libs.sceneview)
    implementation(libs.okhttp)
    implementation(libs.kotlinx.serialization.json)
    testImplementation(libs.junit)
    testImplementation(libs.okhttp.mockwebserver)
    testImplementation(libs.kotlinx.coroutines.test)
}
```

`companion/android/app/src/main/AndroidManifest.xml`:
```xml
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission android:name="android.permission.INTERNET" />
    <application
        android:label="CAD Companion"
        android:usesCleartextTraffic="true"
        android:theme="@android:style/Theme.Material.NoActionBar">
        <activity android:name=".MainActivity" android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>
    </application>
</manifest>
```

(`usesCleartextTraffic` is required: the server is plain HTTP inside the tailnet.)

`companion/android/app/src/main/java/dev/rgegriff/cadcompanion/MainActivity.kt`:
```kotlin
package dev.rgegriff.cadcompanion

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme { Surface { Text("CAD Companion") } }
        }
    }
}
```

`companion/android/.gitignore`:
```
.gradle/
build/
local.properties
```

- [ ] **Step 2: Generate wrapper + first build**

```bash
cd /home/george/CAD/companion/android
export JAVA_HOME=$HOME/.jdks/temurin-17 ANDROID_HOME=$HOME/Android/Sdk
~/.local/share/gradle-8.10.2/bin/gradle wrapper --gradle-version 8.10.2
./gradlew assembleDebug
```

Expected: `BUILD SUCCESSFUL`; APK at `app/build/outputs/apk/debug/app-debug.apk`. First run downloads dependencies (minutes).

- [ ] **Step 3: Commit**

```bash
cd /home/george/CAD
git add companion/android
git commit -m "feat: companion app scaffold — Compose hello, SDK 35 toolchain"
```

---

### Task 3: API layer — REST client, WS events, protocol types

**Files:**
- Create: `app/src/main/java/dev/rgegriff/cadcompanion/data/Protocol.kt`, `data/CadApi.kt`, `data/ServeSocket.kt`
- Test: `app/src/test/java/dev/rgegriff/cadcompanion/data/CadApiTest.kt`, `data/ServeSocketTest.kt`

**Interfaces:**
- Consumes: server protocol from Global Constraints.
- Produces:
  - `PartInfo(name: String, built: Boolean)`; `ServeEvent(event: String, part: String?, traceback: String?)`
  - `class CadApi(baseUrl: String)` — `suspend fun listParts(): List<PartInfo>`; `suspend fun fetchGlb(name: String): ByteArray` (throws IOException on failure)
  - `class ServeSocket(baseUrl: String)` — `val events: SharedFlow<ServeEvent>`; `val connected: StateFlow<Boolean>`; `fun start()`; `fun stop()`; reconnects with capped exponential backoff (1 s → 30 s max) while started.

- [ ] **Step 1: Write `Protocol.kt`**

```kotlin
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
```

- [ ] **Step 2: Write the failing REST tests**

```kotlin
// app/src/test/java/dev/rgegriff/cadcompanion/data/CadApiTest.kt
package dev.rgegriff.cadcompanion.data

import kotlinx.coroutines.test.runTest
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okio.Buffer
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Test

class CadApiTest {
    @Test
    fun listParts_parses() = runTest {
        val server = MockWebServer().apply {
            enqueue(MockResponse().setBody("""[{"name":"led_grid_bezel","built":true}]"""))
            start()
        }
        val parts = CadApi(server.url("/").toString()).listParts()
        assertEquals(listOf(PartInfo("led_grid_bezel", true)), parts)
        server.shutdown()
    }

    @Test
    fun fetchGlb_returnsBytes() = runTest {
        val glb = byteArrayOf(0x67, 0x6C, 0x54, 0x46, 0, 1, 2)  // "glTF"...
        val server = MockWebServer().apply {
            enqueue(MockResponse().setBody(Buffer().write(glb)))
            start()
        }
        assertArrayEquals(glb, CadApi(server.url("/").toString()).fetchGlb("led_grid_bezel"))
        server.shutdown()
    }
}
```

- [ ] **Step 3: Run to verify failure**

Run: `./gradlew test` (from `companion/android`, env exported)
Expected: compilation FAILS — `CadApi` unresolved.

- [ ] **Step 4: Implement `CadApi.kt`**

```kotlin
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
```

- [ ] **Step 5: Run REST tests to verify they pass**

Run: `./gradlew test`
Expected: `CadApiTest` 2 PASS.

- [ ] **Step 6: Write the failing WS test**

```kotlin
// app/src/test/java/dev/rgegriff/cadcompanion/data/ServeSocketTest.kt
package dev.rgegriff.cadcompanion.data

import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.Assert.assertEquals
import org.junit.Test

class ServeSocketTest {
    @Test
    fun receives_updated_event() = runTest {
        val server = MockWebServer().apply {
            enqueue(MockResponse().withWebSocketUpgrade(object : WebSocketListener() {
                override fun onOpen(webSocket: WebSocket, response: Response) {
                    webSocket.send("""{"event":"updated","part":"led_grid_bezel"}""")
                }
            }))
            start()
        }
        val socket = ServeSocket(server.url("/").toString())
        socket.start()
        val event = socket.events.first()
        assertEquals(ServeEvent("updated", "led_grid_bezel"), event)
        socket.stop()
        server.shutdown()
    }
}
```

- [ ] **Step 7: Implement `ServeSocket.kt`**

```kotlin
package dev.rgegriff.cadcompanion.data

import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.StateFlow
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import java.util.Timer
import kotlin.concurrent.schedule

class ServeSocket(baseUrl: String, private val client: OkHttpClient = OkHttpClient()) {
    private val wsUrl = baseUrl.trimEnd('/')
        .replaceFirst("http", "ws") + "/ws"   // http→ws, https→wss

    private val _events = MutableSharedFlow<ServeEvent>(extraBufferCapacity = 16)
    val events: SharedFlow<ServeEvent> = _events
    private val _connected = MutableStateFlow(false)
    val connected: StateFlow<Boolean> = _connected

    private var socket: WebSocket? = null
    private var started = false
    private var backoffMs = 1_000L

    fun start() {
        started = true
        connect()
    }

    fun stop() {
        started = false
        socket?.close(1000, null)
        socket = null
        _connected.value = false
    }

    private fun connect() {
        if (!started) return
        socket = client.newWebSocket(
            Request.Builder().url(wsUrl).build(),
            object : WebSocketListener() {
                override fun onOpen(webSocket: WebSocket, response: Response) {
                    backoffMs = 1_000L
                    _connected.value = true
                }

                override fun onMessage(webSocket: WebSocket, text: String) {
                    runCatching { json.decodeFromString<ServeEvent>(text) }
                        .onSuccess { _events.tryEmit(it) }
                }

                override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
                    _connected.value = false
                    retry()
                }

                override fun onClosed(webSocket: WebSocket, code: Int, reason: String) {
                    _connected.value = false
                    retry()
                }
            },
        )
    }

    private fun retry() {
        if (!started) return
        Timer().schedule(backoffMs) { connect() }
        backoffMs = (backoffMs * 2).coerceAtMost(30_000L)
    }
}
```

- [ ] **Step 8: Run all JVM tests**

Run: `./gradlew test`
Expected: 3 PASS.

- [ ] **Step 9: Commit**

```bash
cd /home/george/CAD
git add companion/android/app/src
git commit -m "feat: companion API layer — REST client, WS events, reconnect"
```

---

### Task 4: App shell — navigation, connect screen, remembered server

**Files:**
- Create: `app/src/main/java/dev/rgegriff/cadcompanion/ui/ConnectScreen.kt`, `ui/AppNav.kt`
- Modify: `MainActivity.kt`

**Interfaces:**
- Consumes: nothing from the API layer yet (pure UI + prefs).
- Produces: NavHost with routes `"connect"`, `"parts"`, `"viewer/{part}"`; `object Prefs` with `fun serverUrl(context): String?` / `fun saveServerUrl(context, url: String)` (SharedPreferences, key `"server_url"`). Tasks 5–7 read `Prefs.serverUrl`.

- [ ] **Step 1: Implement `AppNav.kt`**

```kotlin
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
```

(`PartsScreen`/`ViewerScreen` don't exist yet — add temporary stubs in this task so it compiles:)

```kotlin
// temporary stubs at the bottom of AppNav.kt, replaced in Tasks 5 & 6
@Composable
fun PartsScreen(onOpen: (String) -> Unit) { androidx.compose.material3.Text("parts — TODO next task") }

@Composable
fun ViewerScreen(part: String) { androidx.compose.material3.Text("viewer: $part") }
```

- [ ] **Step 2: Implement `ConnectScreen.kt`**

```kotlin
package dev.rgegriff.cadcompanion.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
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

// George: put your actual tailnet hostnames here.
private val PRESETS = listOf(
    "desktop" to "http://desktop:8788",
    "homelab" to "http://homelab:8788",
)

@Composable
fun ConnectScreen(onConnect: () -> Unit) {
    val context = LocalContext.current
    var url by remember { mutableStateOf(Prefs.serverUrl(context) ?: PRESETS.first().second) }

    Column(
        Modifier.fillMaxSize().padding(24.dp),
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
```

- [ ] **Step 3: Wire `MainActivity` to `AppNav`**

Replace the `setContent` body: `MaterialTheme { Surface { AppNav() } }` (import `dev.rgegriff.cadcompanion.ui.AppNav`).

- [ ] **Step 4: Build, install, verify on phone**

```bash
cd /home/george/CAD/companion/android
./gradlew assembleDebug
~/Android/Sdk/platform-tools/adb install -r app/build/outputs/apk/debug/app-debug.apk
```

Hands-on check (George): app opens on connect screen, presets fill the field, Connect → stub parts screen, relaunch remembers the URL.

- [ ] **Step 5: Commit**

```bash
cd /home/george/CAD
git add companion/android/app/src
git commit -m "feat: companion nav + connect screen with remembered server"
```

---

### Task 5: Parts list screen

**Files:**
- Create: `app/src/main/java/dev/rgegriff/cadcompanion/ui/PartsScreen.kt`
- Modify: `ui/AppNav.kt` (delete the `PartsScreen` stub)

**Interfaces:**
- Consumes: `CadApi.listParts()`, `Prefs.serverUrl`.
- Produces: `PartsScreen(onOpen: (String) -> Unit)` — list of part names, refresh button, error text on fetch failure.

- [ ] **Step 1: Implement `PartsScreen.kt`**

```kotlin
package dev.rgegriff.cadcompanion.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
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

    Column(Modifier.fillMaxSize().padding(16.dp)) {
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
```

Delete the `PartsScreen` stub from `AppNav.kt`.

- [ ] **Step 2: Build, install, verify against the real server**

Desktop: `cad serve` running. Then build+install as in Task 4. Hands-on: part list shows the repo's parts; tapping one opens the viewer stub; Refresh works; stopping the server + Refresh shows the error text.

- [ ] **Step 3: Commit**

```bash
cd /home/george/CAD
git add companion/android/app/src
git commit -m "feat: companion parts list screen"
```

---

### Task 6: Viewer screen — SceneView GLB rendering

**Files:**
- Create: `app/src/main/java/dev/rgegriff/cadcompanion/ui/ViewerScreen.kt`, `data/GlbCache.kt`
- Modify: `ui/AppNav.kt` (delete the `ViewerScreen` stub)

**Interfaces:**
- Consumes: `CadApi.fetchGlb(name)`, `Prefs.serverUrl`.
- Produces: `ViewerScreen(part: String)` with touch orbit/pan/zoom (SceneView built-ins); `GlbCache.save(context, part, bytes)` / `GlbCache.load(context, part): ByteArray?` — disk cache under `filesDir/models/`, used when the server is unreachable. Task 7 extends this screen.

- [ ] **Step 1: Implement `GlbCache.kt`**

```kotlin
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
```

- [ ] **Step 2: Implement `ViewerScreen.kt`**

```kotlin
package dev.rgegriff.cadcompanion.ui

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import dev.rgegriff.cadcompanion.data.CadApi
import dev.rgegriff.cadcompanion.data.GlbCache
import io.github.sceneview.Scene
import io.github.sceneview.node.ModelNode
import io.github.sceneview.rememberCameraManipulator
import io.github.sceneview.rememberCameraNode
import io.github.sceneview.rememberEngine
import io.github.sceneview.rememberModelLoader
import io.github.sceneview.rememberNodes
import java.nio.ByteBuffer

@Composable
fun ViewerScreen(part: String) {
    val context = LocalContext.current
    val engine = rememberEngine()
    val modelLoader = rememberModelLoader(engine)
    val cameraNode = rememberCameraNode(engine) {
        position = io.github.sceneview.math.Position(z = 3.0f)
    }
    val childNodes = rememberNodes()
    var status by remember { mutableStateOf<String?>("loading…") }

    LaunchedEffect(part) {
        val bytes = runCatching { CadApi(Prefs.serverUrl(context)!!).fetchGlb(part) }
            .onSuccess { GlbCache.save(context, part, it) }
            .getOrElse { GlbCache.load(context, part) }
        if (bytes == null) { status = "unreachable, nothing cached"; return@LaunchedEffect }
        val instance = modelLoader.createModelInstance(ByteBuffer.wrap(bytes))
        childNodes.clear()
        childNodes += ModelNode(
            modelInstance = instance,
            scaleToUnits = 2.0f,       // normalize any part size into view
            centerOrigin = io.github.sceneview.math.Position(0f),
        )
        status = null
    }

    Box(Modifier.fillMaxSize()) {
        Scene(
            modifier = Modifier.fillMaxSize(),
            engine = engine,
            modelLoader = modelLoader,
            cameraNode = cameraNode,
            cameraManipulator = rememberCameraManipulator(),
            childNodes = childNodes,
        )
        status?.let { Text(it, Modifier.align(Alignment.Center).padding(16.dp)) }
    }
}
```

Delete the `ViewerScreen` stub from `AppNav.kt`.

Note: SceneView's exact constructor/param names occasionally shift between minor versions — if `assembleDebug` reports an unresolved parameter, check the 2.2.1 sources (they're on Maven) and adjust the call sites only; keep the screen's shape as written. glTF is Y-up and OCCT's writer converts from CadQuery's Z-up on export, so no rotation correction is needed here.

- [ ] **Step 3: Build, install, verify on phone**

Hands-on (George, server running): tap a part → it renders; one-finger drag orbits, two-finger pinch zooms, two-finger drag pans; airplane-mode + reopen shows the cached mesh with no crash.

- [ ] **Step 4: Commit**

```bash
cd /home/george/CAD
git add companion/android/app/src
git commit -m "feat: companion viewer — SceneView GLB rendering with disk cache"
```

---

### Task 7: Live reload — WS events, error display, connection chip

**Files:**
- Modify: `ui/ViewerScreen.kt`

**Interfaces:**
- Consumes: `ServeSocket` (Task 3), `ServeEvent` shapes from Global Constraints.
- Produces: viewer re-fetches when an `updated` event names the open part; an `error` event for the open part shows the traceback in a scrollable panel over the scene (last good mesh stays up behind it); a small chip shows `live` / `reconnecting…`.

- [ ] **Step 1: Extend `ViewerScreen`**

Add to `ViewerScreen.kt` (new state + a second `LaunchedEffect`; the loading logic from Task 6 moves into a `suspend fun loadModel()` so both paths share it):

```kotlin
    var traceback by remember { mutableStateOf<String?>(null) }
    var reload by remember { mutableIntStateOf(0) }
    val socket = remember { ServeSocket(Prefs.serverUrl(context)!!) }
    val connected by socket.connected.collectAsState()

    LaunchedEffect(part) {
        socket.start()
        socket.events.collect { ev ->
            if (ev.part != part) return@collect
            when (ev.event) {
                "updated" -> { traceback = null; reload++ }
                "error" -> traceback = ev.traceback
            }
        }
    }
    DisposableEffect(part) { onDispose { socket.stop() } }
```

Change the model-loading `LaunchedEffect(part)` key to `LaunchedEffect(part, reload)` so bumping `reload` re-fetches. Overlay UI inside the existing `Box`:

```kotlin
        Text(
            if (connected) "live" else "reconnecting…",
            Modifier.align(Alignment.TopEnd).padding(8.dp),
        )
        traceback?.let {
            Text(
                it,
                Modifier.align(Alignment.BottomCenter)
                    .fillMaxWidth().heightIn(max = 240.dp)
                    .verticalScroll(rememberScrollState())
                    .background(MaterialTheme.colorScheme.errorContainer)
                    .padding(12.dp),
                fontFamily = FontFamily.Monospace,
                fontSize = 11.sp,
            )
        }
```

(Imports needed: `androidx.compose.runtime.DisposableEffect`, `collectAsState`, `mutableIntStateOf`, `androidx.compose.foundation.background`, `rememberScrollState`, `verticalScroll`, `heightIn`, `MaterialTheme`, `FontFamily`, `sp`.)

- [ ] **Step 2: End-to-end verification (the fun one)**

Server running, part open on the phone. On the desktop:
1. Edit the open part's file (nudge a dimension), save → phone re-renders within a few seconds.
2. Introduce a syntax error, save → phone shows the traceback over the last good mesh.
3. Fix it, save → traceback clears, new mesh appears.
4. Kill `cad serve` → chip flips to `reconnecting…`; restart it → back to `live`.

- [ ] **Step 3: Commit**

```bash
cd /home/george/CAD
git add companion/android/app/src
git commit -m "feat: companion live reload — WS refetch, traceback overlay, status chip"
```

---

### Task 8: Dock mode + install script

**Files:**
- Modify: `ui/ViewerScreen.kt`
- Create: `companion/install.sh`, `companion/README.md`

**Interfaces:**
- Consumes: everything prior.
- Produces: dock-mode toggle (fullscreen, screen stays on); `companion/install.sh` = one-command build+install.

- [ ] **Step 1: Dock mode in `ViewerScreen`**

```kotlin
    var dock by remember { mutableStateOf(false) }
    val view = LocalView.current
    DisposableEffect(dock) {
        view.keepScreenOn = dock
        val window = (view.context as android.app.Activity).window
        val controller = WindowCompat.getInsetsController(window, view)
        if (dock) controller.hide(WindowInsetsCompat.Type.systemBars())
        else controller.show(WindowInsetsCompat.Type.systemBars())
        onDispose { view.keepScreenOn = false }
    }
```

Toggle: an `IconButton` at `Alignment.TopStart` flipping `dock` (use `Icons.Default.Fullscreen` / `FullscreenExit` from `material-icons-extended`, or plain `Text("⛶")` to skip the extra dependency — prefer the Text glyph, no new dep). In dock mode also hide the `live` chip unless disconnected. (Imports: `androidx.core.view.WindowCompat`, `WindowInsetsCompat`, `androidx.compose.ui.platform.LocalView`.)

- [ ] **Step 2: `companion/install.sh` + README**

```bash
#!/usr/bin/env bash
# Build and install the companion app on the connected phone.
set -euo pipefail
cd "$(dirname "$0")/android"
export JAVA_HOME="$HOME/.jdks/temurin-17" ANDROID_HOME="$HOME/Android/Sdk"
./gradlew assembleDebug
"$ANDROID_HOME/platform-tools/adb" install -r app/build/outputs/apk/debug/app-debug.apk
```

`chmod +x companion/install.sh`. README covers: the two-plan architecture in three sentences, phone pairing (`adb pair` for wireless debugging), `cad serve` on desktop vs `cad serve --pull` on homelab, and where the APK lands.

- [ ] **Step 3: Full hands-on pass, in the printed dock if it's ready**

Phone in the `pixelfold_standby_dock`, dock mode on: fullscreen part, screen stays awake, saves on the desktop flow straight to the dock. That's the demo the whole project was for.

- [ ] **Step 4: Commit**

```bash
cd /home/george/CAD
git add companion
git commit -m "feat: companion dock mode + install script"
```

---

## Self-review notes

- Spec coverage: connect+saved servers (T4), part list (T5), orbit/pan/zoom + fit-by-normalization (T6 `scaleToUnits`), live reload + reconnect backoff (T3/T7), traceback on phone (T7), on-device cache for sleeping desktop (T6), dock mode (T8), sideload distribution (T8 install.sh; homelab APK hosting deferred — `adb install -r` covers reinstalls for one user).
- Deliberately omitted from v1 per spec: annotations, A/B compare, heatmap, measurements, section planes.
- Type consistency: `ServeEvent`/`PartInfo` field names match the server's JSON exactly; `Prefs.serverUrl` nullable — every consumer uses `!!` only after the connect screen guarantees a save.
