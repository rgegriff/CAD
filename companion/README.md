# Companion Viewer App

## Architecture

The companion app is an Android Compose client that connects to a `cad serve` host. The WebSocket connection is notify-only — it carries part-updated and error-traceback events, nothing more — and GLB models themselves are downloaded over HTTP and cached locally. Rendering uses SceneView for orbit/pan/zoom interaction. The desktop server publishes part updates and error tracebacks to the connected phone, enabling live iteration on geometry without manual APK reinstalls. In dock mode (fullscreen, screen stays on), the viewer runs hands-free in the `pixelfold_standby_dock` for real-time visualization during CAD sessions.

## Setup

### Wireless Debugging Pairing

For development without a USB cable, enable Wireless debugging on the phone (Settings > Developer options > Wireless debugging). Tap "Pair device with pairing code" to get a pairing IP:port and a 6-digit code — that port is *not* the same one shown on the main Wireless debugging screen, which is what `adb connect` uses:
```bash
adb pair <IP>:<PAIRING_PORT>
# Enter the pairing code from the phone when prompted
adb connect <IP>:<CONNECT_PORT>
```

### Running the Server

**Desktop (local network):**
```bash
cd /path/to/cadquery/project
cad serve
```
The app's preset servers (`ConnectScreen.kt` PRESETS) are `http://pop-os:8788` (desktop) and `http://mitra-evo:8788` (homelab). `cad serve` binds its Tailscale IP by default, so the phone needs Tailscale active to reach it. `cad serve` watches all parts automatically.

**Homelab (across network):**
```bash
cad serve --pull
# Phone connects to the remote host; reconnect backoff handles network drops
```

## Installation

```bash
bash companion/install.sh
```

This builds the app with Gradle and installs it on the connected device. The APK output is written to:
```
companion/android/app/build/outputs/apk/debug/app-debug.apk
```

Reinstalls are safe with `adb install -r` (the `-r` flag replaces the existing app).

## Dock Mode

Toggle fullscreen at TopStart (⛶ glyph). The screen stays on and system bars hide, leaving only the model viewer visible. Error tracebacks remain visible for debugging. Perfect for the printed stand during live CAD work.
