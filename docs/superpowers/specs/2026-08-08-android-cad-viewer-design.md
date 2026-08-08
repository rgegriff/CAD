# CAD Companion — Android Viewer + Render Service

**Date:** 2026-08-08
**Status:** Approved (brainstorm 2026-08-08)

## Goal

Use the phone (Pixel Fold) as a live 3D display for CadQuery parts — pan / zoom /
rotate — while editing on the computer, and keep the loop working away from the
desk via the homelab. Native Android app by explicit choice; Claude builds it
(the app is a tool, not a learning project — George's learning stays on CAD).

Out of scope, deliberately: driving Claude sessions and editing code on the
phone. The claude.ai app / claude.ai/code already cover both; the app's job is
display + review.

## System shape

Three pieces; git remains the only sync mechanism.

### 1. `cad serve` — render service (new, in `cadlib`)

FastAPI + websockets. Runs identically on the desktop and the homelab.

- Reuses `cad watch`'s import-following rebuild loop (`from parts.X` chains
  re-derived per poll) to trigger rebuilds on save.
- On change: rebuild part in a subprocess → tessellate → write **GLB**
  (glTF binary) → push `{"event": "updated", "part": <name>}` over WebSocket.
- On build failure: push the traceback instead. The phone is the only screen
  in away-mode, so errors must reach it.
- Debounce saves; only push on successful build.
- REST:
  - `GET /parts` — part list from the cadlib registry
  - `GET /parts/{name}.glb` — latest good mesh
  - `POST /parts/{name}/notes` — v2, annotations land as files in the repo
- GLB is the format on purpose: SceneView loads it natively in one call; the
  app never parses custom geometry JSON. WS messages stay tiny (notify only);
  mesh transfer is plain HTTP.

### 2. Android app

Kotlin + Jetpack Compose + SceneView (Filament underneath — native rendering
performance, glTF loading for free).

v1 scope:
- Connect screen; saved servers (desktop + homelab presets, Tailscale names).
- Part list (from `GET /parts`).
- Viewport: touch orbit / pan / zoom, fit-to-view, Z-up.
- Live reload on WS push; reconnect with backoff.
- Build-error display (traceback view).
- Last good GLB cached on-device: a sleeping desktop shows the last state,
  not a blank screen.
- **Dock mode**: fullscreen, keep-screen-on viewport — pairs with the
  `pixelfold_standby_dock` part in this repo.

v2+ backlog (not in v1): annotations → repo files, A/B compare + heatmap
(from the viewer-GUI-tools backlog — they'd live here), measurements,
section planes.

### 3. Sync / hybrid compute

- At the desk: desktop runs `cad serve`; phone is the display.
- Away: claude.ai/code cloud session (or SSH) edits and commits → homelab
  pulls (simple poll, e.g. every 60 s; webhook only if polling ever annoys) →
  homelab's `cad serve` rebuilds → phone shows it.
- No new sync system; branches carry work between desk and away sessions.

## Security

No auth in the service. It binds to the Tailscale interface only; the tailnet
is the security boundary.

## Distribution

No Play Store. Debug-signed APK via `adb install`; homelab hosts the APK at a
download link for reinstalls.

## Error handling

- WS drop → reconnect with backoff; UI shows connection state.
- Server unreachable → cached last GLB + stale indicator.
- Build failure → traceback pushed and shown; last good mesh stays up.

## Testing

Hobby-light: pytest on the server side (GLB output correctness, rebuild
triggering), hands-on testing for the app.

## Decisions log

- Native app over PWA: chosen with trade-offs known (perf bottleneck is
  server-side tessellation either way); building the native app is the point.
- Hybrid compute (desktop primary, homelab for away) over homelab-only.
- Claude builds the app; George's hands-on-learning rule stays scoped to CAD.
