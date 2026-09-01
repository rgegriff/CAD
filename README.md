# CAD Workshop

Parametric CadQuery projects with shared tooling.

## Setup

Deps live in the `cadquery` pyenv virtualenv (pinned by `.python-version`).
Install the project (editable) + dev tools into it:

```bash
uv pip install -e .
uv pip install pytest ruff
```

## The `cad` command

```bash
cad list                 # list parts
cad show <part>          # preview in the OCP CAD Viewer
cad build [parts...]     # export to build/  (--formats step stl 3mf dxf)
cad new <part>           # scaffold a new part
cad watch <part>         # re-run a part's preview on every save
cad steps <part>         # feature tree of build(): named intermediates,
                         # source lines (--json; polyview --steps renders it)
cad focus [part]         # set/get the ambient focus (default target for
                         # :CadSteps in nvim when no part is given)
cad viewer start|stop|status   # manage the OCP CAD Viewer (--port, default 3939)
```

## Preview

Start the viewer with `cad viewer start` (a standalone `python -m ocp_vscode` on
port 3939, orbit nav, Z-up — also registers the port so `cad show` connects cleanly),
or use the VS Code "OCP CAD Viewer" extension. Then `cad show <part>`, `cad watch <part>`,
or `python -m parts.<part>`.

## nvim plugin

`cad.nvim` is a feature-tree sidebar for neovim that renders `cad steps` output,
jumps to source lines, and integrates with `cad polyview` over a Unix-socket bus.
See `nvim/README.md` for setup and usage.

## Layout

```
cadlib/      shared helpers (preview, reference, export, registry, testing, cli)
parts/       one subpackage per part, each exposing build() -> cq.Workplane
references/  source STLs to model against (reference only, not boolean inputs)
build/       exported models (gitignored)
docs/        design specs
```

## Each part

A part is `parts/<name>/__init__.py` exposing a `Params` dataclass and
`build(p) -> cq.Workplane`. Optional: a `dxf()` for 2D export and a `show()` for a
custom preview (e.g. overlaying reference meshes). Tests live beside it.

## Current work

`parts/ender3_lid_remix` — remodel of the Ender 3 case right lid (cable-chain
attachment + cable openings + 40mm fan bracket, fused). See
`docs/superpowers/specs/2026-06-20-ender3-lid-remix-design.md`.
