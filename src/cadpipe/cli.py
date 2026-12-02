"""`cad` - rebuild, measure, validate, render and export canonical models.

    uv run cad list
    uv run cad params mounting_plate
    uv run cad build mounting_plate                      # build + measure + validate + render
    uv run cad build mounting_plate -p hole_spacing=44   # one-off parameter override
    uv run cad build mounting_plate --export             # ... + STL, STEP, 3MF (verified)
    uv run cad build mounting_plate --export stl,3mf
    uv run cad watch mounting_plate                      # live 3D view, rebuilds on every save
    uv run cad plate my_plate model_a model_b            # one Kobra X project 3MF, side by side

Exports are refused if validation fails. A report is written to
output/reports/<name>.json so the agent can read results without re-running.
"""

import argparse
import json
import sys
import time
from pathlib import Path

from cadpipe import export as exporter
from cadpipe import inspect, loader, render

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT = PROJECT_ROOT / "output"


def _print_json(data) -> None:
    print(json.dumps(data, indent=2, default=str))


def cmd_list(_args) -> int:
    for name in loader.list_models():
        doc = (loader.load_module(name).__doc__ or "").strip().splitlines()
        print(f"{name:30s} {doc[0] if doc else ''}")
    return 0


def cmd_watch(args) -> int:
    from cadpipe import live  # imports the viewer client only when needed

    module = loader.load_module(args.model)
    overrides = loader.parse_overrides(module, args.param or [])
    return live.watch(args.model, overrides, port=args.port, open_browser=not args.no_browser)


def cmd_multicolor(args) -> int:
    from cadpipe import multicolor

    module = loader.load_module(args.model)
    if not hasattr(module, "colour_parts"):
        raise SystemExit(f"{loader.source_path(module)} defines no colour_parts()")
    parts = module.colour_parts(module.Params())
    path = OUTPUT / "3mf" / f"{args.model}_multicolor.3mf"
    volumes = multicolor.write_project(
        parts, args.model, path, getattr(module, "SLICER_OVERRIDES", {})
    )
    _print_json({"path": str(path.relative_to(PROJECT_ROOT)), "volume_mm3_per_filament": volumes})
    return 0


def cmd_plate(args) -> int:
    from cadpipe import plate

    parts, overrides, built = {}, {}, {}
    for model in args.models:  # a repeated model name places another copy
        if model not in built:
            module = loader.load_module(model)
            part = module.make(module.Params())
            report = inspect.validate(part)  # exports are refused for invalid parts
            if not report["ok"]:
                raise SystemExit(f"{model} fails validation: {report['errors']}")
            built[model] = part
            model_overrides = getattr(module, "SLICER_OVERRIDES", {})
            clash = [k for k, v in model_overrides.items() if overrides.get(k, v) != v]
            if clash:  # one plate = one filament and one set of settings
                print(f"warning: {model} overrides {clash} set differently by another model")
            overrides.update(model_overrides)
        name, copy = model, 2
        while name in parts:
            name, copy = f"{model}_{copy}", copy + 1
        parts[name] = built[model]
    path = OUTPUT / "3mf" / f"{args.name}.3mf"
    placed = plate.write_plate(parts, args.name, path, gap=args.gap, overrides=overrides)
    _print_json({"path": str(path.relative_to(PROJECT_ROOT)), "objects": placed})
    return 0


def cmd_params(args) -> int:
    _print_json(loader.default_params(loader.load_module(args.model)))
    return 0


def cmd_build(args) -> int:
    module = loader.load_module(args.model)
    overrides = loader.parse_overrides(module, args.param or [])
    # Overridden builds get a suffixed name so they never overwrite the canonical outputs.
    name = args.model if not overrides else args.name or f"{args.model}_variant"

    started = time.perf_counter()
    part, params = loader.build(args.model, overrides)
    report = {
        "model": args.model,
        "output_name": name,
        "source": str(loader.source_path(module)),
        "params": params,
        "overrides": overrides,
        "build_seconds": round(time.perf_counter() - started, 3),
        "measure": inspect.measure(part),
        "validate": inspect.validate(part, printability=not args.no_printability),
    }

    if not args.no_render:
        renders = render.render_views(part, OUTPUT / "renders", name)
        report["renders"] = [str(p.relative_to(PROJECT_ROOT)) for p in renders]

    status = 0
    if args.export is not None:
        if not report["validate"]["ok"]:
            report["export"] = "REFUSED: validation failed"
            status = 1
        else:
            formats = tuple(args.export.split(",")) if args.export else exporter.FORMATS
            written = exporter.export(part, name, OUTPUT, formats)
            verified = exporter.verify_exports(part, written)
            report["export"] = {
                fmt: {"path": str(Path(p).relative_to(PROJECT_ROOT)), **verified[fmt]}
                for fmt, p in written.items()
            }
            if not all(v["ok"] for v in verified.values()):
                status = 1

    if not report["validate"]["ok"]:
        status = 1

    reports = OUTPUT / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    (reports / f"{name}.json").write_text(
        json.dumps(report, indent=2, default=str), encoding="utf-8"
    )
    _print_json(report)
    return status


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cad", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="list models (src/models/ and private/models/)").set_defaults(
        func=cmd_list
    )

    p_params = sub.add_parser("params", help="show a model's default parameters")
    p_params.add_argument("model")
    p_params.set_defaults(func=cmd_params)

    p_build = sub.add_parser("build", help="build, measure, validate, render, optionally export")
    p_build.add_argument("model")
    p_build.add_argument(
        "-p",
        "--param",
        action="append",
        metavar="NAME=VALUE",
        help="override a parameter for this run (repeatable)",
    )
    p_build.add_argument("--name", help="output basename for an overridden build")
    p_build.add_argument(
        "--export",
        nargs="?",
        const="",
        default=None,
        metavar="FORMATS",
        help="export after validation; default all of stl,step,3mf",
    )
    p_build.add_argument("--no-render", action="store_true")
    p_build.add_argument("--no-printability", action="store_true")
    p_build.set_defaults(func=cmd_build)

    p_multi = sub.add_parser(
        "multicolor", help="write a multi-colour Kobra X project 3MF from colour_parts()"
    )
    p_multi.add_argument("model")
    p_multi.set_defaults(func=cmd_multicolor)

    p_plate = sub.add_parser(
        "plate", help="write one Kobra X project 3MF with several models side by side"
    )
    p_plate.add_argument("name", help="output name: output/3mf/<name>.3mf")
    p_plate.add_argument("models", nargs="+")
    p_plate.add_argument("--gap", type=float, default=15.0, help="mm between parts")
    p_plate.set_defaults(func=cmd_plate)

    p_watch = sub.add_parser("watch", help="live 3D view in OCP CAD Viewer, rebuilt on every save")
    p_watch.add_argument("model")
    p_watch.add_argument("-p", "--param", action="append", metavar="NAME=VALUE")
    p_watch.add_argument("--port", type=int, default=3939)
    p_watch.add_argument("--no-browser", action="store_true", help="do not open a browser tab")
    p_watch.set_defaults(func=cmd_watch)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
