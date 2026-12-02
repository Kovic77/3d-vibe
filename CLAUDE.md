# 3d-vibe: AI-assisted parametric CAD for FDM printing

The user describes parts in natural language; you write/edit **parametric build123d
source**, execute it, measure, validate, render, iterate, and export STL/STEP/3MF.

## Source of truth

- **`src/models/<name>.py` is the canonical model.** STL/STEP/3MF/PNG are disposable
  build products in `output/` (git-ignored). Never edit or "fix" a mesh; never treat an
  export as the model.
- One part per file, `snake_case` name; outputs use the same basename
  (`output/stl/<name>.stl`, `output/step/<name>.step`, `output/3mf/<name>.3mf`,
  `output/renders/<name>_{iso,front,side,top,sheet}.png`, `output/reports/<name>.json`).
- New model: copy `src/models/_template.py`. Retired models move to `archive/`.
- Reference inputs from the user (datasheets, photos, mating STEP/STL) go in `references/`.

## Public and private models

The repository is public. There are two places for a model, and both work the same in
`cad`, pytest and the MCP session (both are the package `models`, name = file basename):

| | Versioned, public | Git-ignored, personal |
|---|---|---|
| Model | `src/models/<name>.py` | `private/models/<name>.py` |
| Tests | `tests/test_<name>.py` | `private/tests/test_<name>.py` |
| Reference inputs | `references/` | `private/references/` |
| One-off scripts | (none) | `private/scripts/` |

- **Where a new model goes:** if `private/` exists, put the user's parts in
  `private/models/` unless they say the part is a public example. If `private/` does not
  exist, use `src/models/`. Wherever this file says `src/models/<name>.py`, the private
  path is equally valid.
- **Never commit anything from `private/`**, and never move a model from `private/` to
  `src/models/` unless the user asks. `src/models/` holds only original, MIT-licensed
  designs: no remixes of third-party models, no third-party logos or brand artwork.
- **Remixing or measuring someone else's design** (MakerWorld, Printables, a downloaded
  STEP/STL/3MF): the model and its reference files go in `private/`. Record the source,
  designer and licence in the docstring. Tell the user when a licence forbids sharing or
  commercial use.
- Public files hold no personal data: no names, home paths, e-mail addresses, photos.

## Model file contract (required by the MCP sandbox and the `cad` CLI)

```python
"""Name: one-line purpose.  Print orientation: ...  Datum: ..."""
from dataclasses import dataclass
from build123d import *
from fdm import FDM, MIN_WALL, ...          # optional helpers

@dataclass(frozen=True)
class Params:                               # ALL dimensions here, mm, with comments
    overall_width: float = 60.0             # X
    ...
    def __post_init__(self): ...            # guard FDM limits (MIN_WALL etc.)

def make(p: Params = Params()) -> Part: ... # pure function of p
result = make()                             # execute_file() promotes `result`
```

Optional: `def dimensions(p) -> list[tuple[str, Sketch]]` returning build123d
`ExtensionLine`s; `uv run cad watch <name>` shows them as red dimension lines in the live
preview (never exported). `def colour_parts(p) -> dict[int, Part]` (filament number →
part) makes the model multi-colour for `cad multicolor`; a module-level
`SLICER_OVERRIDES` dict (see `src/fdm/slicer.py`) sets slicer settings in the project 3MFs
written by `cad plate` / `cad multicolor`.

- Imports allowed: `build123d`, `math`, `dataclasses`, `fdm`, `models`, `bd_warehouse`, numpy, safe
  stdlib. **No** `os`/`pathlib`/`open()`. The MCP sandbox rejects them.
- Units: millimetres and degrees, everywhere, always.
- Descriptive names (`wall_thickness`, `hole_diameter`, `clearance`, `fillet_radius`);
  no magic numbers in `make()`; derive positions from parameters.
- Construction order: dominant body → secondary features (holes, ribs, pockets) →
  finishing (chamfers, fillets). Prefer simple robust topology: extrude/revolve +
  booleans over fragile lofts and selector-heavy fillets.
- Repeated geometry → a helper function (in the model, or in `src/fdm/features.py` if
  reusable across models). Cutters must overshoot cut faces (`fdm.CUT_OVERSHOOT`).
- Model in **print orientation**: Z = build direction, bed face on Z = 0. Document the
  orientation and datum in the docstring.

## FDM assumptions (Anycubic Kobra X, 0.4 mm nozzle; constants live in `src/fdm/`)

The defaults describe one printer. For a different printer the user edits
`src/fdm/printer.py` (build volume, line width, fits); do not hard-code another printer's
values in a model. `cad plate` and `cad multicolor` write Anycubic Slicer Next projects
with the embedded Kobra X profile (`src/cadpipe/profiles/`); on other printers use
`cad build --export` (plain STL/STEP/3MF, any slicer).

- Printer: **Anycubic Kobra X, build volume 260 x 260 x 260 mm** (`FDM.build_volume`).
  Parts larger than that fail validation; pass `build_volume="260 260 260"` to MCP
  `analyze_printability`.

- **Model wall thickness ≠ slicer line width.** Lines are ~0.45 mm; walls are built from
  overlapping perimeters. `FDM.wall_for_lines(n)` gives walls holding exactly n lines (thin walls are traced
  from both faces: classic generator = even line counts only, odd counts need Arachne).
  `MIN_WALL` = 1.2 mm (functional minimum), `STRUCTURAL_WALL` = 2.0 mm (load, bosses,
  clips), `MIN_FLOOR` = 1.0 mm, `MIN_FEATURE` = 0.8 mm.
- Overhangs ≤ 45° from vertical without support. Bridges ≤ 10 mm. Horizontal holes →
  `teardrop()` or flat-top; avoid support inside holes.
- Fits are **diametral** clearances: `FIT_PRESS` 0.05, `FIT_SNUG` 0.15,
  `FIT_SLIDING` 0.30, `FIT_LOOSE` 0.50; flat mating faces per side `GAP_*` 0.15/0.20/0.30.
- Screws: `fdm.M3`, `fdm.M4`, ... (ISO 273 medium clearance, counterbore, nut trap, tap
  and heat-set insert holes. Insert sizes must be checked against the datasheet).
- Elephant foot: `chamfer_bed_edges(part, FDM.elephant_foot_chamfer)` chamfers only the
  outer bed edges (holes stay nominal).
- Consider layer orientation for strength (layers are weak in tension across Z), and
  choose print orientation so critical holes are vertical (round) where possible.
- **When the user specifies a dimension or tolerance, use it exactly** and say so; do not
  silently "improve" it. If an FDM concern applies, mention it and offer a parameter.
- If a request is ambiguous on a critical dimension, ask instead of guessing.

## Tools

1. **build123d MCP server** (`.mcp.json`, server name `build123d`): the interactive CAD
   session. Key tools: `execute_file`, `execute`, `measure`, `validate`,
   `analyze_printability`, `find_holes`/`find_hole_patterns`/`find_bosses`,
   `cross_sections`, `clearance`/`compare`, `render_view`, `save_snapshot`/
   `restore_snapshot`/`diff_snapshot`, `export`, `last_error`, `repair_hints`.
   Read resource `build123d://quickref` before writing non-trivial build123d code.
2. **`uv run cad`** (local pipeline, `src/cadpipe/`): rebuilds from source outside the
   MCP, then measures, validates (B-rep + augura printability), renders 4 views + a
   contact sheet, exports STL+STEP+3MF and **re-reads every export to verify it**.
   Writes `output/reports/<name>.json`.
3. **Live preview** (`uv run cad watch <name>`): opens OCP CAD Viewer at
   `http://127.0.0.1:3939/viewer` and rebuilds the model on every save of its source or of
   `src/fdm/`. It runs until stopped, so start it as a background command, and only when
   the user asks to see the model live; tell them the URL. If the browser tab stays
   empty, the user reloads it and the next save shows the model. `--no-browser` skips
   opening a tab, `--port` changes the port. For your own checks use `render_view` and
   the contact sheet, not the viewer.
4. Project skills in `.claude/skills/` (upstream build123d-mcp): `b123d-modeling`,
   `b123d-edit`, `b123d-repair`. Follow them; where they say `model.py`, use the
   canonical `src/models/<name>.py`.

## Workflow: new model

1. Restate function + dimensions as a `Params` block; ask about missing critical values.
2. Choose the simplest robust construction and print orientation.
3. Create `src/models/<name>.py` (or `private/models/<name>.py`, see "Public and private
   models") from the template. Build incrementally: you may explore
   with MCP `execute()`, but every accepted step must be written into the source file.
4. `execute_file(path="src/models/<name>.py", result_name="result")`.
5. `measure` → check bbox and critical dimensions **numerically** (holes via `find_holes`).
6. `validate` (must PASS) and `analyze_printability(build_volume="260 260 260")`.
7. `render_view` (iso first; front/side/top for orientation or features). Look at it.
8. Fix problems, then repeat 4–7. Use `save_snapshot` before risky operations.
9. Run `uv run cad build <name>`, then `Read output/renders/<name>_sheet.png` and present: params,
   measured bbox/critical dims, validation + printability result, render.
10. Export only when the user asks or the design is confirmed: `uv run cad build <name> --export`.
11. Add/extend `tests/test_<name>.py` (`private/tests/` for a private model) with
    assertions for the critical dimensions.

## Workflow: modifying an existing model

1. Find the canonical source (`uv run cad list`; the `source` field of
   `uv run cad build <name>` gives its path). Never touch STLs.
2. Record the baseline: `execute_file` → `measure` → `save_snapshot("before")`.
3. Change **only the relevant parameters/features**. Prefer changing a `Params` value;
   add a new parameter rather than hard-coding. Do not rewrite or rebuild the model
   from scratch unless the user asks for a different design.
4. Re-run `execute_file`, then `diff_snapshot("before")` / `compare(kind="shape")` to
   confirm **only the intended geometry changed** (unrelated features, holes, patterns
   and envelope preserved), `measure`, `validate`, `render_view`.
5. Report exactly what changed: parameter old → new, measured bbox/feature deltas.
6. Update tests for changed critical dims; run `uv run pytest`.
7. Re-export only when requested (`uv run cad build <name> --export`).

## Verification and export rules

- Measure, don't eyeball: any dimension that matters is checked numerically.
- Render after major geometry changes, not just at the end.
- Exports must come from the canonical source (`cad build --export` rebuilds it). The CLI
  refuses to export a part that fails validation and fails if any export round-trip check
  fails.
- MCP `export()` with multiple formats writes them all into ONE directory, so if you
  export via MCP, call it once per format: `export("output/stl/<name>", format="stl")`,
  `export("output/step/<name>", format="step")`. 3MF is only available via `cad`.
- One-off parameter variants: `uv run cad build <name> -p key=value [--name <variant>]`
  (outputs get the variant name, so canonical outputs are not overwritten).
- Before finishing a task: `uv run pytest` passes.

## Commands

```bash
uv sync                                   # install / update the environment
uv run cad list | params <name> | build <name> [--export [stl,step,3mf]] [-p k=v]
uv run cad watch <name>                   # live 3D preview in the browser (runs until stopped)
uv run cad plate <out> <model> <model>...   # one Kobra X project 3MF, parts side by side
uv run cad multicolor <name>              # Kobra X project 3MF from the model's colour_parts()
uv run pytest                             # model + pipeline tests (tests/ and private/tests/)
uv run ruff check . && uv run ruff format .
```

## Git

- Commit only when the user asks. Before committing, run `git status` and check that
  nothing personal is staged (`private/` and `output/` are ignored; keep it that way).
- CI (`.github/workflows/ci.yml`) runs `ruff check` and `pytest` on a clean checkout, so
  public tests must not depend on anything in `private/` or `output/`.
