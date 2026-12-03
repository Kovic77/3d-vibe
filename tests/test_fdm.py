import math

import pytest
from build123d import Axis, Box, Plane, Pos, extrude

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


@pytest.mark.parametrize("overhang_deg", [30.0, 45.0, 60.0])
def test_teardrop_is_one_face_facing_up(overhang_deg):
    """Circle and tip must fuse: a second, reversed face is extruded the opposite way."""
    faces = teardrop(5.0, overhang_deg).faces()
    assert len(faces) == 1
    assert faces[0].normal_at().Z == pytest.approx(1.0)


def test_teardrop_cut_through_a_wall_keeps_its_tip():
    """The hole a model actually gets: cut through a vertical wall, tip toward +Z."""
    diameter, wall = 4.5, 6.0
    cutter = Pos(0, wall / 2 + 0.1, 10) * extrude(Plane.XZ * teardrop(diameter), amount=wall + 0.2)
    plate = Pos(0, 0, 10) * Box(30, wall, 20)
    part = plate - cutter
    tip_height = diameter / 2 / math.sin(math.radians(45))  # above the hole centre
    for face in part.faces().sort_by(Axis.Y)[:: len(part.faces()) - 1]:  # front and back face
        (hole,) = face.inner_wires()
        box = hole.bounding_box()
        assert box.size.X == pytest.approx(diameter, abs=1e-6)
        assert box.max.Z == pytest.approx(10 + tip_height, abs=1e-6)
        assert box.min.Z == pytest.approx(10 - diameter / 2, abs=1e-6)
    round_hole = math.pi * (diameter / 2) ** 2 * wall
    assert plate.volume - part.volume > round_hole * 1.02


def test_per_filament_repeats_only_single_entry_lists():
    out = per_filament({"a": ["1"], "b": ["x", "y"], "c": "3"}, 2)
    assert out == {"a": ["1", "1"], "b": ["x", "y"], "c": "3"}
