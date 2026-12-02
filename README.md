<p align="center">
  <img src="docs/icon.png" width="140" alt="3d-vibe icon: a 3D-printed bracket with a sparkle">
</p>

<h1 align="center">3d-vibe</h1>

<p align="center">
  <b>Describe a part in plain language. Get a parametric, validated, printable model.</b><br>
  An AI-assisted CAD workspace for FDM 3D printing, built on Claude Code, build123d and MCP.
</p>

<p align="center">
  <a href="https://github.com/Kovic77/3d-vibe/actions/workflows/ci.yml"><img src="https://github.com/Kovic77/3d-vibe/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/python-3.12-blue.svg" alt="Python 3.12">
  <a href="https://github.com/gumyr/build123d"><img src="https://img.shields.io/badge/CAD-build123d-orange.svg" alt="build123d"></a>
</p>

---

You say *"a wall bracket 80 x 40 x 25 mm with two M4 holes"*. Claude Code writes
**parametric [build123d](https://github.com/gumyr/build123d) source**, runs it in a
sandboxed CAD session over MCP, measures it, validates it, checks printability, renders
it, iterates with you, and exports **STL / STEP / 3MF**.

- **The source is the model.** Every part is a small Python file with a `Params`
  dataclass. Change a number, rebuild. Meshes are disposable build output.
- **Measured, not eyeballed.** Dimensions are checked numerically, every export is
  re-read and compared with the CAD body, and each model has tests.
- **Designed for printing.** Wall thickness in whole extrusion lines, fits and
  clearances, screw tables, snap-fits, overhang and bridge limits are built in.
- **Live preview.** `uv run cad watch <name>` shows the part in your browser and
  refreshes it on every save, whether you or the agent made the change.

<p align="center">
  <img src="docs/example_wall_bracket.png" width="620" alt="Four-view render of the bundled wall_bracket example model">
  <br>
  <sub>The bundled <code>wall_bracket</code> example, as rendered by <code>uv run cad build wall_bracket</code>.</sub>
</p>

It is a workspace, not a library: clone it, open it with Claude Code and start describing
parts. Two small example models are included (`mounting_plate`, `wall_bracket`).

## Prerequisites

- macOS or Linux, [uv](https://docs.astral.sh/uv/) (`brew install uv`)
- [Claude Code](https://claude.com/claude-code) (needs a Claude subscription or API key), optionally [Cursor](https://cursor.com)
- Git

uv downloads Python 3.12 automatically (`.python-version`).

## Setup

```bash
git clone https://github.com/Kovic77/3d-vibe.git
cd 3d-vibe
uv sync               # creates .venv from uv.lock (build123d, build123d-mcp, lib3mf, vtk, ...)
uv run pytest         # model contract, critical dimensions, printability, export round-trips
uv run cad build mounting_plate --export     # example model → output/{stl,step,3mf,renders}/
uv run cad watch mounting_plate              # live 3D preview in the browser, Ctrl+C to stop
```

The GitHub Actions workflow runs Ruff and the test suite on pushes and pull requests.

**First Claude Code launch:** run `claude` in this directory and accept the
workspace-trust prompt (and the `build123d` MCP server approval if asked). This is a
one-time security step per machine. Then `/mcp` should show `build123d ✔ connected`.

## Daily use

```bash
cd 3d-vibe && claude     # or open the folder in Cursor and run `claude` in its terminal
```

Then just talk:

- "Create a wall bracket 80 x 40 x 25 mm with two M4 holes."
- "Make the left wall 5 mm thicker."
- "Reduce the total height by 10 mm while preserving the polygon pattern."
- "Make this fit a 25.4 mm pipe with 0.3 mm clearance."
- "Add M3 heat-set insert holes in each corner, 6 mm deep."
- "Check printability, then export STL and 3MF."
- "Show me the front and top views."

### How Claude Code uses the MCP

`.mcp.json` starts `build123d-mcp` from the project environment:
`uv run --frozen --quiet build123d-mcp --allow-imports fdm,models`. The server runs a persistent,
sandboxed CAD session. The agent:

1. writes/edits `src/models/<name>.py`;
2. `execute_file(path="src/models/<name>.py", result_name="result")` runs the canonical source;
3. `measure` / `find_holes` / `cross_sections` check dimensions numerically;
4. `validate` (B-rep + watertight mesh gate) and `analyze_printability` (augura: overhangs,
   thin walls, min feature, tip-over, brim);
5. `render_view` (iso/front/side/top) to look at the result;
6. snapshots (`save_snapshot`, `diff_snapshot`) to prove an edit changed only what it should.

`--allow-imports fdm,models` lets models use the FDM helpers and import sibling models
inside the sandbox; filesystem, network and shell access stay blocked.

### How Cursor fits in

Cursor is the editor: read and tweak `Params` values, review diffs, run tests. Two options
for the agent:

- **Recommended:** run `claude` in Cursor's integrated terminal (or the Claude Code
  extension). Everything above applies unchanged.
- **Cursor's own agent:** `.cursor/mcp.json` registers the same `build123d` server
  (with `--directory ${workspaceFolder}` because Cursor does not guarantee the cwd), and
  `.cursor/rules/cad-workspace.mdc` points it at `CLAUDE.md`. Enable the server under
  Cursor Settings → MCP the first time.

`CLAUDE.md` and `.mcp.json` are canonical; the Cursor files only point at them.

## Architecture

```
 You (Cursor editor / terminal)
   │  natural language
   ▼
 Claude Code ── reads CLAUDE.md + .claude/skills/b123d-*  (workflow rules)
   │
   ├─ MCP (stdio, .mcp.json) ──► build123d-mcp  (persistent CAD session, sandboxed)
   │                               execute_file · measure · validate · analyze_printability
   │                               find_holes · cross_sections · render_view · snapshots · export
   │
   ├─ Bash ──► uv run cad build <name> --export   (src/cadpipe: rebuild from source,
   │                                               validate, 4-view render, STL+STEP+3MF,
   │                                               re-read and verify every export)
   │
   └─ Bash ──► uv run cad watch <name>            (live 3D preview in the browser,
                                                   rebuilt on every save)
 Both run in the same locked uv environment: Python 3.12, build123d 0.11.x, OCCT.
```

| Path | Purpose |
|---|---|
| `src/models/<name>.py` | Canonical parametric models (`Params` dataclass + `make()` + `result`) |
| `src/models/_template.py` | Starting point for new models |
| `src/fdm/` | FDM design helpers: printer profile, walls, fits, ISO screw table, hole/teardrop/chamfer helpers, snap-fits, slicer presets |
| `src/cadpipe/` | `cad` CLI: build, measure, validate, render, export, verify, live preview, slicer projects |
| `tests/` | Contract tests for every model + critical-dimension tests per model |
| `references/` | Your inputs: datasheets, photos, mating STEP/STL |
| `private/` | Your personal workspace (git-ignored): `models/`, `tests/`, `references/`, `scripts/` |
| `archive/` | Retired model sources |
| `output/{stl,step,3mf,renders,reports}/` | Generated files (git-ignored) |
| `docs/` | Images used by this README |
| `CLAUDE.md` | Agent rules: conventions, FDM assumptions, workflows (canonical) |
| `.mcp.json` | Claude Code MCP config (canonical) |
| `.claude/` | Project settings (tool permissions) + upstream build123d skills |
| `.cursor/` | Cursor MCP config + one rule pointing at `CLAUDE.md` |
| `THIRD-PARTY-NOTICES.md` | License attribution for bundled build123d-mcp skills |

## Working with models

**New model:** ask for it, or copy `src/models/_template.py` to `src/models/<name>.py`.
All dimensions go in the `Params` dataclass at the top (mm). Model in print orientation
(bed face on Z = 0).

**Modify a model:** ask for the change. The agent edits the parameter or feature in the
source, re-runs it, compares against a snapshot of the previous version, and reports
old → new values. STLs are never edited.

**Public or private:** `src/models/` and `tests/` are versioned. Parts you do not want
in git (personal parts, remixes of other people's designs, anything carrying a logo) go
in `private/models/`, with tests in `private/tests/` and inputs in `private/references/`.
`private/` is git-ignored, and `cad`, pytest and the MCP session treat both locations the
same. Create the folder once (`mkdir -p private/models private/tests`) and the agent
puts new parts there by default.

**Live preview:** `uv run cad watch <name>` starts [OCP CAD Viewer](https://github.com/bernhard-42/ocp_viewer)
at `http://127.0.0.1:3939/viewer`, opens it in the browser and rebuilds the model every
time its source (or `src/fdm/`) is saved, whoever saves it: you or the agent. A failed
build keeps the last good model on screen and prints the error. Options: `-p key=value`,
`--port`, `--no-browser`. If the tab stays empty, reload it and save the model again.
A model may define `dimensions(p)` to show dimension lines in the preview.
The viewer only displays the part (rotate, zoom, section, hide objects). You change the
model by asking the agent or by editing its `Params`; the view follows.

**Parameters:**

```bash
uv run cad list
uv run cad params mounting_plate
uv run cad build mounting_plate -p hole_spacing=44 --name plate_44   # one-off variant
```

**Render:** `uv run cad build <name>` writes `output/renders/<name>_{iso,front,side,top}.png`
plus a 2×2 contact sheet `<name>_sheet.png`. In the MCP session: `render_view`.

**Validate:** every `cad build` checks B-rep validity, single solid, closed manifold
shells, part resting on Z = 0, and runs augura printability (0.4 mm nozzle, 45° overhang).
Results go to stdout and `output/reports/<name>.json`. Exit code is non-zero on failure.

**Export:**

```bash
uv run cad build <name> --export            # STL + STEP + 3MF
uv run cad build <name> --export stl        # STL only
uv run cad build <name> --export step,3mf
```

Export is refused if validation fails. Each file is re-read and checked: STEP volume
matches the B-rep exactly, STL is watertight with matching volume, 3MF holds one object
with matching volume.

| Format | Location | Use |
|---|---|---|
| STL | `output/stl/<name>.stl` | any slicer |
| STEP | `output/step/<name>.step` | exact geometry for other CAD tools |
| 3MF | `output/3mf/<name>.3mf` | modern slicers (Prusa/Orca/Bambu), units embedded |
| PNG | `output/renders/` | previews |
| JSON | `output/reports/<name>.json` | measurements, validation, export checks |

**Slicer projects (Anycubic Kobra X):** `uv run cad plate <out> <model> <model>...` lays
several models out on one bed and writes `output/3mf/<out>.3mf` as an Anycubic Slicer Next
project with print settings embedded (a model's `SLICER_OVERRIDES` are applied; repeat a
model name for copies). `uv run cad multicolor <name>` does the same for a multi-colour
model that defines `colour_parts(p)`. Both use the Kobra X profile in
`src/cadpipe/profiles/`; with another printer, use the plain exports above.

## FDM defaults (`src/fdm/printer.py`)

Printer: Anycubic Kobra X (260 × 260 × 260 mm build volume). 0.4 mm nozzle, 0.45 mm line width, 0.2 mm layers. Model walls are sized in perimeters, not
nozzle widths (`FDM.wall_for_lines(n)`, thin walls hold 2 outer + inner lines; use Arachne for odd counts): min functional wall 1.2 mm, structural
2.0 mm. Diametral fits: press 0.05 / snug 0.15 / sliding 0.30 / loose 0.50 mm. Flat-face
gaps 0.15 / 0.20 / 0.30 mm per side. Elephant-foot chamfer 0.4 mm on outer bed edges.
Calibrate these with a test coupon on your printer and edit the constants once. For a
different printer, change the build volume and line width there too, and update the
"FDM assumptions" section of `CLAUDE.md` to match.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `/mcp` shows build123d pending / not listed | Start `claude` from the repo root, accept trust + server approval; restart Claude Code after editing `.mcp.json` |
| MCP fails to start | `uv sync`, then `uv run build123d-mcp --version`; check `claude --debug` output |
| `Import of 'X' is not allowed` | Model imports something outside the sandbox; use build123d/math/fdm only, or add the module to `--allow-imports` in `.mcp.json` **and** `.cursor/mcp.json` |
| MCP export path rejected | Paths must be inside the repo (server cwd) or the temp dir |
| MCP `export(format="step,stl")` puts both in one folder | Export once per format, or use `uv run cad build <name> --export` |
| `cad watch`: browser tab is empty | Reload the tab, then save the model once more; the viewer serves only the most recently loaded tab |
| `cad watch`: `viewer did not start on port 3939` | Another program uses the port: `uv run cad watch <name> --port 3940` |
| Render is blank / VTK error | `uv sync --reinstall-package vtk`; rendering is offscreen and needs no display on macOS |
| Upgrading the CAD stack | `uv lock --upgrade-package build123d-mcp && uv sync && uv run pytest`, then `uv run build123d-mcp install-skill --skill modeling --force` (and `edit`, `repair`) |
| build123d newer than 0.11 wanted | Blocked until build123d-mcp supports it (it pins `build123d<0.12`); the pin keeps the MCP and CLI on one kernel |

## Contributing

Issues and pull requests are welcome. Before opening a pull request:

```bash
uv run ruff check . && uv run ruff format --check .
uv run pytest
```

Models in `src/models/` must be original designs that can be published under the MIT
licence (no remixes of third-party models, no third-party logos), follow the model file
contract in `CLAUDE.md`, and come with a `tests/test_<name>.py`.

## License

[MIT](LICENSE). The bundled workflow skills in `.claude/skills/` come from
[build123d-mcp](https://github.com/pzfreo/build123d-mcp) and are licensed under
Apache 2.0, see [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
