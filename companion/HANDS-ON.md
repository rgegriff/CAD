# Hands-on verification checklist

The build passed every automated gate; this is the on-phone pass that was
deferred to the end. Desktop = `pop-os`, phone = `pixel-10-pro-fold`.
Delete this file when you're done (or keep the fun parts).

1. **Pair adb** (once): phone Settings → Developer options → Wireless
   debugging → *Pair device with pairing code*. On the desktop:
   `adb pair <ip>:<pairing-port>` (from the pairing dialog), then
   `adb connect <ip>:<port>` (the *different* port on the main screen).
   `adb devices` shows one `device` line.
2. **Install:** `bash companion/install.sh` → "CAD Companion" appears.
3. **Server:** `cad serve` from the repo root. It binds your Tailscale IP —
   the phone needs Tailscale ON even at the desk.
4. **Connect screen:** presets fill the field (pop-os / mitra-evo — edit
   `ui/ConnectScreen.kt` PRESETS if the homelab host should be different);
   nothing clipped by the status bar; relaunch remembers the URL.
5. **Parts list:** parts sorted, unbuilt ones labeled and untappable,
   Refresh below the status bar and tappable. Stop the server → Refresh
   shows the error; restart → list returns.
6. **Viewer:** amber model, one-finger orbit / pinch zoom / two-finger pan.
   Part reads upright (if it's lying on its side, that's a glb.py rotation
   bug — server-side, not the app).
7. **Cache fallback:** airplane mode → reopen part → cached mesh (after
   ~10 s "loading…"), chip "reconnecting…", no crash. Network back →
   "live" within ~30 s.
8. **Live reload:** nudge a dimension on the desktop, save → phone
   re-renders in a few seconds. Chip legible over the scene?
9. **Error display:** break the part, save → traceback panel over the
   still-visible last mesh, scrolls. Fix, save → clears.
10. **Reconnect:** kill `cad serve` → "reconnecting…" within ~30 s (if it
    sits on "live" for minutes, the WS keepalive isn't doing its job).
    Restart → "live", reload still works.
11. **Dock mode:** ⛶ (top-left) tappable; bars hide; screen stays on; chip
    hidden while connected. Edge swipe peeks bars temporarily. Back out →
    bars restored on the parts screen.
12. **The demo:** phone in the `pixelfold_standby_dock`, dock mode on, real
    editing session. After ~20 saves:
    `adb shell dumpsys meminfo dev.rgegriff.cadcompanion` — native/graphics
    heap should be roughly flat (model cleanup on reload is new; confirm).
13. **Fold/rotate:** no crash; dock mode survives (rememberSaveable); a
    visible traceback resets until the next save (known, minor).
14. **Homelab mode (whenever):** `cad serve --pull` on mitra, phone on its
    preset — commits drive the loop.
