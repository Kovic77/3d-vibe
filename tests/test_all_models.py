"""Contract checks that every model must pass (src/models/ and, if present, private/models/)."""

import ast
import dataclasses
from pathlib import Path

import pytest

from cadpipe import inspect, loader

MODELS = loader.list_models()
SANDBOX_BLOCKED = {"os", "pathlib", "shutil", "subprocess", "socket", "urllib", "requests", "sys"}


@pytest.mark.parametrize("name", MODELS)
def test_builds_valid_single_solid_on_bed(name):
    part, _ = loader.build(name)
    report = inspect.validate(part, printability=False)
    assert report["ok"], report["errors"]
    assert not report["warnings"], report["warnings"]


@pytest.mark.parametrize("name", MODELS)
def test_params_are_dataclass_with_float_dimensions(name):
    module = loader.load_module(name)
    assert dataclasses.is_dataclass(module.Params)
    assert loader.default_params(module), "a model must expose at least one parameter"


@pytest.mark.parametrize("name", MODELS)
def test_source_is_mcp_sandbox_safe(name):
    """execute_file() runs models in the build123d-mcp sandbox; keep imports compatible."""
    tree = ast.parse(Path(loader.load_module(name).__file__).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots = {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            roots = {(node.module or "").split(".")[0]}
        else:
            continue
        assert not roots & SANDBOX_BLOCKED, f"{name}: sandbox-blocked import {roots}"
    assert any(
        isinstance(n, ast.Assign) and any(getattr(t, "id", None) == "result" for t in n.targets)
        for n in tree.body
    ), f"{name}: module must assign `result = make()` for execute_file()"
