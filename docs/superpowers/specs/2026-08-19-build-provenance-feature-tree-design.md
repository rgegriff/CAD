# Build Provenance — the automatic feature tree

**Date:** 2026-08-19  **Status:** Approved (brainstorm 2026-08-19)

## Goal

Make a part's construction legible: run `build()`, recover the named
intermediates it created, and present them as a tree you can toggle,
inspect, and jump to in the source.

`ikea_lack.components()` already does this by hand, and its docstring
states the problem exactly — without it a system tessellates into "one
grey blob of fourteen fused families that you can't toggle, isolate or
pick apart." This derives that tree automatically, for every part, at the
granularity of the variables the author already named.

The mental model is a **feature tree**, not a debugger cursor. Time is the
ordering, not the interface. `cornerpart_w_hinge`'s docstring spends 400
words explaining that the wall's top is a cylinder lying along Y and that
the sweep uses the *same* cylinder; toggling `cyl` and `sweep` on shows
that in one glance, and would have caught the residual that a separate
`sweep_r` left behind.

Target shape, for `cornerpart_w_hinge`:

```
cornerpart_w_hinge
├─ body ← build_post(post)              :12  → cornerpart_rear.py:210  [expandable]
├─ cut  band ∖ cyl                      :34
│  ├─ band    box                       :19
│  └─ cyl     circle → extrude          :25
├─ cut  recess                          :61
│  └─ recess  moveTo → radiusArc → extrude  :48
└─ cut  sweep ∪ box ∪ outer             :95
   ├─ sweep   circle → extrude          :72
   ├─ box     rect → extrude            :78
   └─ outer   rect → extrude            :85
```

Rule: **the accumulator is the trunk; each operation's children are the
operands it consumed.**

## Approach: static structure, runtime geometry

The AST decides the tree's *shape*; the trace supplies its *geometry*.

Accumulator detection, loop grouping and helper collapsing are static
questions — they are answerable by reading what was written. Inferring
them from a stream of runtime values is guesswork. So `stepplan` answers
them from source, and the trace does the one thing static analysis cannot:
hand over real shapes.

Rejected alternatives:

- **Pure runtime** (monkeypatch `cq.Workplane`, or settrace alone).
  Simpler, but names and structure must be reconstructed from the value
  stream, and cadquery's fluent methods call each other constantly
  (`.rect()` → `.eachpoint()`), so it is mostly noise filtering. Worst at
  exactly the three cases below. **This is the fallback if the spike
  fails.**
- **Pure static** (AST rewrite + re-exec). No tracing overhead, but it
  runs *different code than the real build*, and cross-module helpers mean
  instrumenting the whole `parts` package. Divergence risk in the one tool
  whose job is telling the truth about a build.

### The three cases that decide the design

From `rolling_ring_cvt`:

```python
k = head.union(trunnion)
for piece in ...:  k = k.union(piece)
k = k.cut(...)
axle = (...)
k = k.cut(axle)
```

1. **Rebinding** — `k` takes eight values. One feature evolving, not eight
   siblings.
2. **Loops** — `k = k.union(piece)` × 6 is one node, not six.
3. **Factory helpers** — `_ring`, `_vcyl`, `_radial_cyl`, `_radial_box`
   are one-liners returning primitives. The useful node is `axle` at the
   call site, not `_vcyl`'s internals.

## Architecture

Split on purity, because the planner is where all the guessing lives and
it must be testable without a three-minute build in the loop.

### `cadlib/stepplan.py` — static

Pure function of source text. No cadquery, no execution, no I/O.

```python
@dataclass
class StepNode:
    name: str              # "recess", or synthesized "cut#3"
    op: str | None         # "cut" | "union" | "extrude" | ...
    kind: str              # accumulator | operand | call | loop
    file: str; lineno: int; end_lineno: int   # statement START, for nvim
    chain: list[str]       # ["moveTo","radiusArc","extrude"] — display only
    children: list[StepNode]
    shape: Any | None      # filled by the trace; None = never executed
```

`plan(source, func="build", depth=1) -> StepNode` returns the complete
tree with every `shape` still `None`.

`lineno` is the *statement's* first line, so a jump lands on `recess = (`
rather than the closing paren six lines down.

**Reduction rules:**

- **Accumulator** — a name rebound from an operation on itself
  (`body = body.cut(x)`) is the trunk; each rebinding is a step.
- **Operands** — names assigned in the same scope and consumed by a trunk
  step become that step's children, transitively: in
  `body.cut(band.cut(cyl))` both `band` and `cyl` hang off the one `cut`
  step, since `cyl` is consumed by an operand of it.
- **Loops** — a rebinding inside a `for` collapses to one node
  (`union ×6`) with the iterations as children.
- **Helper collapsing** — underscore-prefixed helpers (`_ring`, `_vcyl`,
  `_hub_solid`, `_path`) collapse to a named leaf. Public helpers (`post`,
  `build_knuckle`) expand as subtrees, bounded by `depth` (default 1).
  The rule reads the name at the *call site* — the only name available
  statically — so an alias decides, not the callee's `__name__`
  (`from .cornerpart_rear import post as build_post` is seen as
  `build_post`). This is not an invented heuristic: it is the convention
  the codebase already follows, so tree shape is controlled by naming,
  predictably.
- **Fallback** — no accumulator found → flat chronological list.

### `cadlib/steps.py` — runtime

`capture(part_name, depth=1) -> StepNode` imports the part via
`cadlib.registry`, builds the plan, installs a `sys.settrace` scoped to
files under `parts/`, calls `build()`, and binds each captured
`Workplane`/`Shape` onto its plan node.

Capture holds **references only**. Tessellation is lazy — a node is meshed
the first time something asks for it. Recording cost is therefore
independent of how many cutters a part has.

### `cadlib/cli.py`

```
cad steps <part> [--depth N] [--json]
```

Text tree in the shape above, with source locations. `--json` is nearly
free and is the hook nvim will want.

### `cadlib/polyview.py` + `cadlib/scene.py`

polyview gains a `--steps` mode that renders the same tree. polyscope
2.6.1 provides `create_group`/`Group`, so nesting maps onto real polyscope
groups rather than dotted-name fakery.

This needs one **additive** field on `SceneElement` — `group: str | None`
(parent group path, `None` = top level). Existing consumers are
unaffected, and everything keeps flowing through `scene.py` as designed.

Cutters render translucent in a `PALETTE` color; a trunk node renders as
the body at that step.

## Errors

- **Build raises → partial tree, and that is a feature.** Everything built
  before the failure stays visible and toggleable, with the failing node
  marked and the traceback attached. Today an OCCT invalid-solid assertion
  gives a cryptic trace and nothing to look at; this gives the last good
  state plus the cutter that killed it.
- **Plan node never executed** → `shape=None`, shown greyed rather than
  hidden. "The branch you assumed was taken wasn't" is exactly what this
  tool should surface.
- **Shape captured at a line with no plan node** → attached to the nearest
  enclosing node and counted, with the count reported. The planner's blind
  spots stay visible instead of being silently swallowed.
- **Another debugger holds `settrace`** → clear error, never a silent
  no-op.

## Testing

- `stepplan` — table tests over source snippets: rebinding, loops,
  private vs. public helpers, multi-line chains, untaken branches,
  comprehensions. Fast, no cadquery.
- `steps` — a small synthetic part fixture; assert tree shape and that
  shapes bind.
- Real-part regression, the test that actually protects the planner:
  `cornerpart_w_hinge` yields `band`, `cyl`, `recess`, `sweep`, `box`,
  `outer`; `rolling_ring_cvt` collapses its loop and its `_` helpers.
- Overhead is **measured in the spike, not asserted in CI** — a timing
  assertion would only be flaky.

## Plan step 0: throwaway spike

Before any of the above is written: trace one real build on Python 3.14 /
cadquery 2.8, confirm shapes are captured, and measure overhead.
`sys.settrace` on 3.14 is the load-bearing assumption, and `f_locals`
semantics changed in 3.13 under PEP 667. Builds in this repo already reach
~3 minutes (gut loft unions); if tracing multiplies that, fall back to the
pure-runtime approach and revise this spec before proceeding.

## Scope

**In:** `stepplan`, `steps`, `cad steps`, polyview `--steps`,
`SceneElement.group`, source locations on every node.

**Out:** face→code (geometric matching across snapshots — the same capture
enables it, but it is its own problem, and with cutters named and
toggleable "which cutter made this?" is usually answered by toggling); the
timeline scrubber; param sliders; any write-back; the nvim keymap itself
(v1 emits locations, wiring the jump is the next project).

## Why this one first

It is the first project of a larger effort to make the CLI, polyview and
nvim one package rather than three tools. The organizing principle for all
of it: **the source file stays the single source of truth; the GUI is a
lens and an input device, never a second model.** No project format to
invent, no divergence, and nvim stays a first-class peer.

Sequenced behind this: the nvim/polyview control bus and `cad focus`,
a parts browser, live `Params` sliders with write-back, face→code, and a
sketch round-trip editor over the geometry already declared in `Params`
and emitted by `cad profile --cq`. Independent of all of it: cadquery docs
on hover in nvim.
