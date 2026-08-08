# Companion Viewer App

## Architecture

The companion app is an Android Compose client that streams live GLB models from a `cad serve` host over WebSocket, caches fetches locally, and displays them using SceneView for orbit/pan/zoom interaction. The desktop server publishes part updates and error tracebacks to the connected phone, enabling live iteration on geometry without manual APK reinstalls. In dock mode (fullscreen, screen stays on), the viewer runs hands-free in the `pixelfold_standby_dock` for real-time visualization during CAD sessions.

## Setup

### Wireless Debugging Pairing

For development without a USB cable, enable Wireless debugging on the phone (Settings > Developer options > Wireless debugging). The phone displays an IP:port and pairing code:
```bash
adb pair <IP>:<PORT>
# Enter the pairing code from the phone when prompted
adb connect <IP>:<PORT>
```

### Running the Server

**Desktop (local network):**
```bash
cd /path/to/cadquery/project
cad serve
```
The app connects to `localhost` (or `127.0.0.1`) on port 8788 by default. `cad serve` watches all parts automatically. For remote testing, edit `ConnectScreen.kt` PRESETS to add your real tailnet hostnames.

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
