"""Change detection + rebuild loop shared by `cad watch` and `cad serve`.

Follows `from parts.X` / `import parts.X` chains (re-derived every poll) so
editing a dependency retriggers the dependent part.
"""

from __future__ import annotations

import asyncio
import re
import shutil
import subprocess
import sys
from pathlib import Path

PARTS_ROOT = Path(__file__).resolve().parent.parent / "parts"
CADLIB_ROOT = Path(__file__).resolve().parent
_IMPORT_RE = re.compile(r"^\s*(?:from|import)\s+parts\.(\w+)", re.M)


def part_dirs(name: str) -> set[Path]:
    """The part's dir plus every parts.* dir it (transitively) imports."""
    seen, queue = set(), [name]
    while queue:
        n = queue.pop()
        if n in seen:
            continue
        seen.add(n)
        d = PARTS_ROOT / n
        for f in d.rglob("*.py"):
            queue.extend(_IMPORT_RE.findall(f.read_text()))
    return {PARTS_ROOT / n for n in seen if (PARTS_ROOT / n).is_dir()}


def _dirs_for(name: str) -> set[Path]:
    """part_dirs(name) plus cadlib/ itself — a cadlib edit invalidates every part."""
    return part_dirs(name) | {CADLIB_ROOT}


def snapshot(dirs: set[Path]) -> dict[Path, float]:
    return {
        f: f.stat().st_mtime
        for d in dirs
        for f in d.rglob("*.py")
        if f.exists()
    }


def stale_parts(cache_dir: Path) -> list[str]:
    """Parts whose GLB is missing or older than their newest source file."""
    from . import registry

    out = []
    for name in sorted(registry.discover_parts()):
        glb = cache_dir / f"{name}.glb"
        snap = snapshot(_dirs_for(name))
        newest = max(snap.values(), default=0.0)
        if not glb.exists() or glb.stat().st_mtime < newest:
            out.append(name)
    return out


def rebuild(name: str, cache_dir: Path) -> dict:
    """Run the GLB builder subprocess; return the event to broadcast."""
    proc = subprocess.run(
        [sys.executable, "-m", "cadlib.glb", name, str(cache_dir / f"{name}.glb")],
        capture_output=True, text=True,
    )
    if proc.returncode == 0:
        # Invalidate cached scenes (scene modes): stale visuals from the old
        # geometry must not be served — they rebuild lazily on next request.
        # Error path is untouched: a broken save must not wipe scenes built
        # from the last good source.
        shutil.rmtree(cache_dir / "scenes" / name, ignore_errors=True)
        return {"event": "updated", "part": name}
    return {"event": "error", "part": name, "traceback": proc.stderr[-4000:]}


def _scan(name: str) -> dict[Path, float]:
    """_dirs_for() + snapshot() combined — the unit of work to offload to a thread."""
    return snapshot(_dirs_for(name))


async def watch_loop(cache_dir: Path, notify, poll: float = 0.4) -> None:
    """Poll for changes forever; rebuild changed parts and notify()."""
    from . import registry

    # Baseline BEFORE the startup catch-up: catch-up rebuilds can take minutes,
    # and a save landing during that window must not be absorbed into "last"
    # (which would silently miss it once the main loop starts).
    last = {}
    for n in registry.discover_parts():
        last[n] = await asyncio.to_thread(_scan, n)

    for name in await asyncio.to_thread(stale_parts, cache_dir):  # catch up on startup
        await notify(await asyncio.to_thread(rebuild, name, cache_dir))

    while True:
        await asyncio.sleep(poll)
        for name in registry.discover_parts():
            cur = await asyncio.to_thread(_scan, name)
            if cur != last.get(name):
                await asyncio.sleep(0.15)  # let the editor finish writing
                last[name] = await asyncio.to_thread(_scan, name)
                await notify(await asyncio.to_thread(rebuild, name, cache_dir))
