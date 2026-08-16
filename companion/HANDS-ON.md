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

## Scene modes + measure (2026-08-15)

1. **Plain regression:** orbit and live reload still work exactly as before
   — scene modes must not have disturbed the original path.
2. **Scene mode** on `mk3s_motor_plate`: "building scene…" then a grey part
   with a translucent gold reference. Desktop cross-check:
   `curl -s "http://<host>:8788/parts/mk3s_motor_plate/scene?mode=full" | python3 -m json.tool`.
3. **Scene-frame coherence:** the ref/components sit on the part exactly the
   way `cad polyview mk3s_motor_plate` shows them. Misalignment here also
   corrupts scene-mode measure, so catch it now.
4. **Tree sheet:** toggles are instant (no scenebuild lines appear in the
   serve log), swatches match the polyview palette. Toggles reset on live
   reload — known.
5. **Overage 0.3:** opaque magenta visible under the gold, proud spots
   obvious. Try t=0.05 hunting z-fighting. Flip the under-pair on for the
   missing-material read. Eyeball the 0.35-alpha gold blend from several
   angles.
6. **Overage dialog** prefills the last t used.
7. **Measure armed:** orbit/pinch still work; taps on the chip row, dock
   toggle, or tree button don't place a measure point. Disarmed: taps are
   inert.
8. **Measure a known spacing** → reported mm matches the part source.
   Markers land under the fingertip (vertically mirrored markers means the
   screenToRay Y bug — report it, don't just note it). A corner tap snaps
   to the vertex.
9. **Measure a pure CAD-Z edge** → reads as ΔZ, not ΔY (this is the
   CAD-frame conversion fix — confirms it landed correctly).
10. **Scene-mode measure across part→ref vertices**; hidden (disabled)
    elements are not hittable.
11. **With toggles + readout showing, save** → scene refreshes and measure
    clears. Then double-save within ~3s → the phone must show the LAST
    save's geometry. Showing the save *before* that (one-behind) means the
    stale-window fix failed.
12. **`threshold_v2` → Overage:** a friendly "no STL reference for overage"
    banner, never a raw traceback.
13. **Bounce modes** (Plain/Scene/Overage) ~10× with markers placed each
    time: no slowdown, no leak-y stutter. Tap latency stays reasonable on
    the heaviest part.
14. **Dock mode in Scene mode:** the chip row hides, but the measure
    readout stays visible.
