import pytest

from fdm import FDM, M3, M4, MIN_WALL, per_filament, teardrop


def test_wall_for_lines_is_not_nozzle_multiple():
    assert FDM.wall_for_lines(2) == pytest.approx(0.797, abs=1e-3)
    assert FDM.wall_for_lines(3) == pytest.approx(1.204, abs=1e-3)
    assert FDM.wall_for_lines(4) == pytest.approx(1.611, abs=1e-3)
    assert FDM.wall_for_lines(3) <= MIN_WALL + 0.1


def test_screw_table_is_iso_273_medium():
    assert M3.clearance_hole == 3.4
    assert M4.clearance_hole == 4.5
    assert M4.counterbore_diameter == pytest.approx(7.6)


def test_teardrop_is_taller_than_wide():
    bb = teardrop(5.0).bounding_box()
    assert bb.size.X == pytest.approx(5.0, abs=1e-6)
    assert bb.max.Y > 2.5


def test_per_filament_repeats_only_single_entry_lists():
    out = per_filament({"a": ["1"], "b": ["x", "y"], "c": "3"}, 2)
    assert out == {"a": ["1", "1"], "b": ["x", "y"], "c": "3"}
