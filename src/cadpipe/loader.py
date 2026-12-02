"""Discover and build canonical models from src/models/ and (git-ignored) private/models/."""

import dataclasses
import importlib
import pkgutil
from pathlib import Path
from types import ModuleType

from build123d import Part

import models

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def list_models() -> list[str]:
    return sorted(
        {m.name for m in pkgutil.iter_modules(models.__path__) if not m.name.startswith("_")}
    )


def source_path(module: ModuleType) -> Path:
    """The model's source file, relative to the repo (src/models/ or private/models/)."""
    return Path(module.__file__).resolve().relative_to(PROJECT_ROOT)


def load_module(name: str) -> ModuleType:
    if name not in list_models():
        raise SystemExit(
            f"Unknown model '{name}'. Available: {', '.join(list_models()) or '(none)'}"
        )
    module = importlib.import_module(f"models.{name}")
    for attr in ("Params", "make"):
        if not hasattr(module, attr):
            raise SystemExit(
                f"{source_path(module)} must define `{attr}` (see src/models/_template.py)"
            )
    return module


def default_params(module: ModuleType) -> dict:
    return dataclasses.asdict(module.Params())


def parse_overrides(module: ModuleType, items: list[str]) -> dict:
    """Turn ["overall_width=70", ...] into typed kwargs for Params."""
    fields = {f.name: f for f in dataclasses.fields(module.Params)}
    overrides = {}
    for item in items:
        key, sep, raw = item.partition("=")
        if not sep or key not in fields:
            raise SystemExit(f"Bad parameter '{item}'. Known: {', '.join(fields)}")
        default = getattr(module.Params(), key)
        if isinstance(default, bool):
            overrides[key] = raw.lower() in ("1", "true", "yes", "on")
        elif isinstance(default, (int, float)):
            overrides[key] = type(default)(float(raw)) if isinstance(default, int) else float(raw)
        else:
            overrides[key] = raw
    return overrides


def build(name: str, overrides: dict | None = None) -> tuple[Part, dict]:
    module = load_module(name)
    params = module.Params(**(overrides or {}))
    return module.make(params), dataclasses.asdict(params)
