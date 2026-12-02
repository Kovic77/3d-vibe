"""Critical dimensions of the wall bracket."""

import pytest
from build123d import GeomType

from fdm import M4
from models.wall_bracket import Params, make


def test_envelope_is_80_by_40_by_25_on_bed():
    bb = make().bounding_box()
    assert tuple(bb.size) == pytest.approx((80.0, 40.0, 25.0), abs=1e-6)
    assert bb.min.Z == pytest.approx(0.0, abs=1e-6)


def test_two_m4_clearance_holes_through_wall_leg():
    p = Params()
    holes = [f for f in make().faces().filter_by(GeomType.CYLINDER) if f.radius < 3]
    assert len(holes) == 2
    for face in holes:
        assert face.radius * 2 == pytest.approx(M4.clearance_hole, abs=1e-6)
        assert face.bounding_box().size.Z == pytest.approx(p.thickness, abs=1e-6)
    xs = sorted(f.axis_of_rotation.position.X for f in holes)
    assert xs[1] - xs[0] == pytest.approx(p.hole_spacing, abs=1e-6)
