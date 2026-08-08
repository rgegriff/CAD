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
