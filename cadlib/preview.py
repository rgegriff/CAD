"""Preview helpers around ocp_vscode (the OCP CAD Viewer).

`show()` degrades gracefully: if the viewer isn't running you get a printed hint
instead of a traceback, so a headless `cad build` or test run never blows up.
"""

from __future__ import annotations

import time

# Pause after disabling the measure tool so the viewer applies it before the
# geometry reload arrives — without this beat the reload can still race it.
_MEASURE_RESET_DELAY = 0.75

# Default translucency of reference meshes (0 = invisible, 1 = opaque). Tweak this
# and save — the watcher re-renders immediately so you can dial in the contrast.
REFERENCE_ALPHA = 0.3


def show(*objs, alphas=None, names=None, reset_camera=None, **kwargs):
    """Show objects in the OCP CAD Viewer.

    Pass `alphas=[1.0, 0.3, ...]` to make reference meshes translucent behind an
    opaque modeled solid. No-op (with a hint) if ocp_vscode isn't reachable.

    By default the camera re-centers on the objects each call (keeps your
    rotation/zoom but pans to frame them), so offset geometry never lands
    off-screen. Pass `reset_camera=...` a Camera enum to override.
    """
    try:
        from ocp_vscode import show as _show
    except ImportError:
        print("[preview] ocp_vscode not installed — cannot preview.")
        return

    if reset_camera is None:
        try:
            from ocp_vscode import Camera

            reset_camera = Camera.CENTER
        except Exception:
            reset_camera = None
    if reset_camera is not None:
        kwargs["reset_camera"] = reset_camera

    # CAD-standard navigation + projection: orbit (fixed up-axis) and orthographic.
    kwargs.setdefault("orbit_control", True)
    kwargs.setdefault("up", "Z")
    kwargs.setdefault("ortho", True)

    if alphas is not None:
        kwargs["alphas"] = alphas
    if names is not None:
        kwargs["names"] = names

    # Disable the measure tool before re-rendering. An active measurement holds a
    # reference to geometry that changes on reload, which crashes the viewer — so
    # we clear it every push instead of relying on you to remember.
    try:
        from ocp_vscode import set_viewer_config

        set_viewer_config(analysis_tool="off")
        time.sleep(_MEASURE_RESET_DELAY)  # let the viewer apply it before reload
    except Exception:
        pass

    try:
        _show(*objs, **kwargs)
    except Exception as exc:  # viewer not started / connection refused
        print(f"[preview] OCP CAD Viewer not reachable ({exc}).")
        print("  Start it via the VS Code 'OCP CAD Viewer' extension, or run:")
        print("      python -m ocp_vscode")


def show_with_refs(obj, refs, *, ref_alpha=REFERENCE_ALPHA, **kwargs):
    """Show a modeled object opaque with a list of reference shapes translucent."""
    objs = [obj, *refs]
    alphas = [1.0] + [ref_alpha] * len(refs)
    show(*objs, alphas=alphas, **kwargs)
