"""Critical dimensions of the mounting plate test model."""

import math

import pytest
from build123d import Axis, GeomType, Vector

from cadpipe import export, inspect, loader
from models.mounting_plate import Params, make


def _hole_faces(part):
    return part.faces().filter_by(GeomType.CYLINDER)


def _hole_axis_xy(face):
    """Hole centre from the cylinder axis (Face.center() of a cylinder is not on its axis)."""
    position = face.axis_of_rotation.position
    return position.X, position.Y


def test_envelope_is_60_by_40_by_6_on_bed():
    bb = make().bounding_box()
    assert bb.size.X == pytest.approx(60.0, abs=1e-6)
    assert bb.size.Y == pytest.approx(40.0, abs=1e-6)
    assert bb.size.Z == pytest.approx(6.0, abs=1e-6)
    assert bb.min.Z == pytest.approx(0.0, abs=1e-6)


def test_two_5mm_through_holes_40mm_apart():
    part = make()
    holes = _hole_faces(part)
    assert len(holes) == 2
    for face in holes:
        assert face.radius * 2 == pytest.approx(5.0, abs=1e-6)
        assert face.axis_of_rotation.direction.cross(Vector(0, 0, 1)).length == pytest.approx(
            0, abs=1e-9
        )
        z_span = face.bounding_box().size.Z
        assert z_span == pytest.approx(6.0, abs=1e-6), "hole must pass through the full thickness"
    centres = sorted(_hole_axis_xy(f) for f in holes)
    assert centres[1][0] - centres[0][0] == pytest.approx(40.0, abs=1e-6)
    assert all(y == pytest.approx(0.0, abs=1e-6) for _, y in centres)


def test_volume_matches_analytic_value():
    p = Params()
    chamfer_loss = 2 * (p.overall_width + p.overall_depth) * p.bed_chamfer**2 / 2
    holes = 2 * math.pi * (p.hole_diameter / 2) ** 2 * p.thickness
    expected = p.overall_width * p.overall_depth * p.thickness - holes - chamfer_loss
    assert make().volume == pytest.approx(expected, rel=1e-4)


def test_parameter_change_preserves_unrelated_geometry():
    base, wider = make(), make(Params(overall_width=80.0))
    assert wider.bounding_box().size.X == pytest.approx(80.0)
    assert wider.bounding_box().size.Y == pytest.approx(base.bounding_box().size.Y)
    assert sorted(_hole_axis_xy(f)[0] for f in _hole_faces(wider)) == pytest.approx([-20.0, 20.0])


def test_guard_rejects_holes_breaking_the_edge():
    with pytest.raises(ValueError, match="MIN_WALL"):
        Params(hole_spacing=56.0)


def test_printability_has_no_findings():
    report = inspect.validate(make())
    assert report["ok"]
    assert report["printability"]["count"] == 0, report["printability"]["findings"]


def test_exports_round_trip(tmp_path):
    part, _ = loader.build("mounting_plate")
    written = export.export(part, "mounting_plate", tmp_path)
    assert {p.split(".")[-1] for p in written.values()} == {"stl", "step", "3mf"}
    results = export.verify_exports(part, written)
    assert all(r["ok"] for r in results.values()), results


def test_bottom_chamfer_only_on_outer_edges():
    part = make()
    bottom = part.faces().sort_by(Axis.Z)[0]
    # holes still open at full diameter on the bed face
    assert len(bottom.inner_wires()) == 2
