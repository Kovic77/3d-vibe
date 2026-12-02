"""cad plate: several models on one Kobra X project 3MF."""

import json
import re
import zipfile

import pytest
from build123d import Box

from cadpipe import loader, plate
from fdm import KOBRA_X_PLA


def test_plate_places_objects_side_by_side_on_bed(tmp_path):
    parts = {"a": Box(150, 100, 20), "b": Box(150, 100, 5)}
    path = tmp_path / "p.3mf"
    placed = plate.write_plate(parts, "p", path, gap=15.0, overrides={"wall_loops": "5"})
    a, b = placed["a"], placed["b"]
    assert b["bed_min"][1] - a["bed_max"][1] == pytest.approx(15.0)
    for obj in placed.values():
        assert obj["bed_min"][2] == pytest.approx(0.0)
        assert all(0 <= v <= 260 for v in obj["bed_min"][:2] + obj["bed_max"][:2])
    with zipfile.ZipFile(path) as z:
        model = z.read("3D/3dmodel.model").decode()
        settings = z.read("Metadata/project_settings.config").decode()
        config = z.read("Metadata/model_settings.config").decode()
    assert len(re.findall(r"<item ", model)) == 2
    assert config.count("<model_instance>") == 2
    assert '"wall_loops": "5"' in settings
    cfg = json.loads(settings)
    assert cfg["filament_type"] == ["PETG"]
    assert cfg["filament_settings_id"] == ["Anycubic PETG @Anycubic Kobra X 0.4 nozzle"]
    assert len(cfg["nozzle_temperature"]) == 1


def test_plate_refuses_parts_that_do_not_fit():
    with pytest.raises(ValueError):
        plate.write_plate({"a": Box(150, 150, 5), "b": Box(150, 150, 5)}, "p", None)


def test_cli_plate_places_copies_of_a_repeated_model(tmp_path, monkeypatch):
    """`cad plate out a a b`: two objects for a, both on the plate."""
    import argparse

    from cadpipe import cli

    monkeypatch.setattr(cli, "OUTPUT", tmp_path)
    monkeypatch.setattr(cli, "PROJECT_ROOT", tmp_path)
    # A model's SLICER_OVERRIDES must reach the project settings.
    monkeypatch.setattr(
        loader.load_module("wall_bracket"), "SLICER_OVERRIDES", KOBRA_X_PLA, raising=False
    )
    names = ["mounting_plate", "mounting_plate", "wall_bracket"]
    args = argparse.Namespace(name="copies", models=names, gap=10.0)
    assert cli.cmd_plate(args) == 0
    with zipfile.ZipFile(tmp_path / "3mf" / "copies.3mf") as z:
        model = z.read("3D/3dmodel.model").decode()
        config = z.read("Metadata/model_settings.config").decode()
        cfg = json.loads(z.read("Metadata/project_settings.config").decode())
    assert len(re.findall(r"<item ", model)) == 3
    assert 'value="mounting_plate_2"' in config
    assert cfg["filament_type"] == ["PLA"]


@pytest.mark.parametrize("writer", ["plate", "multicolor"])
def test_project_3mf_is_tagged_as_the_slicers_own_project(tmp_path, writer):
    """Anycubic Slicer Next loads embedded settings only from 3MFs whose Application reads
    "BambuStudio-<version>" (what it writes itself); other 3MFs load as geometry only."""
    from cadpipe import multicolor

    path = tmp_path / "t.3mf"
    if writer == "plate":
        plate.write_plate({"a": Box(10, 10, 2)}, "t", path)
    else:
        multicolor.write_project({1: Box(10, 10, 2)}, "t", path)
    with zipfile.ZipFile(path) as z:
        model = z.read("3D/3dmodel.model").decode()
        version = json.loads(z.read("Metadata/project_settings.config"))["version"]
    assert f'<metadata name="Application">BambuStudio-{version}</metadata>' in model
