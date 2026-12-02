"""Live 3D preview: rebuild a model whenever its source changes and push it to OCP CAD Viewer.

Works with edits from anyone (Claude Code, Cursor, you): it watches the files, not the agent.
The viewer is the standalone OCP CAD Viewer (`ocp_viewer`) in a browser tab. It delivers
models to ONE browser tab: the one that (re)loaded most recently. If a tab stays empty,
reload it (Cmd+R) and save the model again.
"""

import importlib
import signal
import socket
import subprocess
import sys
import time
import traceback
import webbrowser
from pathlib import Path

from cadpipe import loader

PROJECT_ROOT = Path(__file__).resolve().parents[2]
VIEWER_PORT = 3939
POLL_SECONDS = 0.5
DIMENSION_COLOR = "#d62728"


def _port_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.3)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def ensure_viewer(port: int = VIEWER_PORT, open_browser: bool = True) -> subprocess.Popen | None:
    """Start the standalone viewer if nothing listens on `port`; return the process we started."""
    url = f"http://127.0.0.1:{port}/viewer"
    if _port_open(port):
        print(f"viewer already running: {url}")
        return None
    process = subprocess.Popen(
        [sys.executable, "-m", "ocp_viewer", "--port", str(port), "--theme", "browser"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    for _ in range(60):
        if _port_open(port):
            break
        time.sleep(0.25)
    else:
        process.terminate()
        raise SystemExit(f"viewer did not start on port {port}")
    print(f"viewer started: {url}")
    if open_browser:
        webbrowser.open(url)
        time.sleep(2.0)  # let the page open its websocket before the first show()
    return process


def _watched_files(name: str) -> list[Path]:
    return [
        PROJECT_ROOT / loader.source_path(loader.load_module(name)),
        *sorted((PROJECT_ROOT / "src" / "fdm").glob("*.py")),
    ]


def _snapshot(paths: list[Path]) -> dict[Path, float]:
    return {p: p.stat().st_mtime for p in paths if p.exists()}


def _rebuild_and_show(name: str, overrides: dict, port: int, first: bool) -> None:
    from ocp_viewer import Camera, show

    # Reload helpers first so model code picks up edited fdm constants/functions.
    for module_name in [m for m in sys.modules if m == "fdm" or m.startswith("fdm.")]:
        importlib.reload(sys.modules[module_name])
    module = importlib.reload(loader.load_module(name))

    started = time.perf_counter()
    part = module.make(module.Params(**overrides))
    elapsed = time.perf_counter() - started
    # Frame the part once, then keep the user's camera on every update.
    camera = Camera.RESET if first else Camera.KEEP
    # Optional `dimensions(p) -> [(label, shape)]` in the model: dimension lines shown
    # next to the part (preview only, never exported).
    objects, names, colors = [part], [name], [None]
    if hasattr(module, "colour_parts"):  # multi-colour model: one object per filament
        from cadpipe.multicolor import DEFAULT_COLOURS

        parts = module.colour_parts(module.Params(**overrides))
        slicer = getattr(module, "SLICER_OVERRIDES", {})
        palette = slicer.get("filament_colour") or DEFAULT_COLOURS
        filaments = sorted(parts)
        objects = [parts[f] for f in filaments]
        names = [f"{name} filament {f}" for f in filaments]
        colors = [palette[f - 1] if f <= len(palette) else None for f in filaments]
    if hasattr(module, "dimensions"):
        for label, shape in module.dimensions(module.Params(**overrides)):
            objects.append(shape)
            names.append(f"dim: {label}")
            colors.append(DIMENSION_COLOR)
    show(*objects, names=names, colors=colors, port=port, reset_camera=camera, progress="")

    size = part.bounding_box().size
    status = "valid" if part.is_valid and len(part.solids()) == 1 else "INVALID"
    print(
        f"[{time.strftime('%H:%M:%S')}] {name}: {size.X:.2f} x {size.Y:.2f} x {size.Z:.2f} mm, "
        f"{part.volume:.0f} mm3, {status}, built in {elapsed:.2f}s"
    )


def watch(name: str, overrides: dict, port: int = VIEWER_PORT, open_browser: bool = True) -> int:
    loader.load_module(name)  # fail fast on unknown model
    sys.stdout.reconfigure(line_buffering=True)  # rebuild messages appear immediately
    # Treat `kill` like Ctrl+C so the viewer we started is always shut down.
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    viewer = ensure_viewer(port, open_browser)
    paths = _watched_files(name)
    print(f"watching {paths[0].relative_to(PROJECT_ROOT)} and src/fdm/ - Ctrl+C to stop")
    seen: dict[Path, float] = {}
    first = True
    try:
        while True:
            current = _snapshot(paths)
            if current != seen:
                seen = current
                try:
                    _rebuild_and_show(name, overrides, port, first)
                    first = False
                except Exception:  # noqa: BLE001 - half-edited model code may raise anything
                    # Keep the last good model on screen; show what broke.
                    print(f"[{time.strftime('%H:%M:%S')}] build failed, keeping last view:")
                    traceback.print_exc(limit=3)
            time.sleep(POLL_SECONDS)
    except KeyboardInterrupt:
        # `uv run` forwards a kill to us as well: a second signal must not break the shutdown.
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        print("\nstopped")
    finally:
        if viewer is not None:
            viewer.terminate()
    return 0
