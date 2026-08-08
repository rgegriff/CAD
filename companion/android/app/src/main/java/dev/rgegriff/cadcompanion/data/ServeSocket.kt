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
import java.util.concurrent.TimeUnit
import kotlin.concurrent.schedule

class ServeSocket(
    baseUrl: String,
    private val client: OkHttpClient = OkHttpClient.Builder().pingInterval(20, TimeUnit.SECONDS).build(),
) {
    private val wsUrl = baseUrl.trimEnd('/').replaceFirst("http", "ws") + "/ws"

    private val _events = MutableSharedFlow<ServeEvent>(replay = 1, extraBufferCapacity = 16)
    val events: SharedFlow<ServeEvent> = _events
    private val _connected = MutableStateFlow(false)
    val connected: StateFlow<Boolean> = _connected

    private var socket: WebSocket? = null
    private var started = false
    private var backoffMs = 1_000L
    private var generation = 0
    private val timer = Timer("serve-socket-retry", true)  // one daemon thread, gen-gated tasks

    @Synchronized
    fun start() {
        started = true
        generation++
        backoffMs = 1_000L
        connect(generation)
    }

    @Synchronized
    fun stop() {
        started = false
        generation++  // invalidates any scheduled retry
        socket?.close(1000, null)
        socket = null
        _connected.value = false
    }

    @Synchronized
    private fun connect(gen: Int) {
        if (!started || gen != generation) return
        socket = client.newWebSocket(
            Request.Builder().url(wsUrl).build(),
            object : WebSocketListener() {
                override fun onOpen(webSocket: WebSocket, response: Response) {
                    synchronized(this@ServeSocket) { backoffMs = 1_000L }
                    _connected.value = true
                }

                override fun onMessage(webSocket: WebSocket, text: String) {
                    runCatching { json.decodeFromString<ServeEvent>(text) }
                        .onSuccess { _events.tryEmit(it) }
                }

                override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
                    _connected.value = false
                    retry(gen)
                }

                override fun onClosed(webSocket: WebSocket, code: Int, reason: String) {
                    _connected.value = false
                    retry(gen)
                }
            },
        )
    }

    @Synchronized
    private fun retry(gen: Int) {
        if (!started || gen != generation) return
        timer.schedule(backoffMs) { connect(gen) }
        backoffMs = (backoffMs * 2).coerceAtMost(30_000L)
    }
}
