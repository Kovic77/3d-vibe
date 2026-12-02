"""Build-volume check: axis-aligned fit, 45 deg diagonal fit, too large."""

from build123d import Align, Box

from cadpipe import inspect


def footprint(x: float, y: float, z: float = 10.0):
    return Box(x, y, z, align=(Align.CENTER, Align.CENTER, Align.MIN))


def test_comfortable_fit_is_silent():
    report = inspect.validate(footprint(200, 50), printability=False)
    assert report["ok"] and not report["warnings"] and not report["notes"]


def test_full_bed_width_fits_turned_45_deg():
    report = inspect.validate(footprint(260, 54), printability=False)
    assert report["ok"] and not report["warnings"]
    assert "rotate it 45 deg" in report["notes"][0]


def test_full_bed_square_has_no_brim_room():
    report = inspect.validate(footprint(258, 258), printability=False)
    assert report["ok"] and "no room" in report["warnings"][0]


def test_longer_than_bed_fits_only_diagonally():
    report = inspect.validate(footprint(300, 40), printability=False)  # diagonal 240.4
    assert report["ok"] and "rotate it 45 deg" in report["notes"][0]


def test_too_large_fails():
    assert not inspect.validate(footprint(300, 100), printability=False)["ok"]  # diagonal 282.8
    assert not inspect.validate(footprint(100, 50, 261), printability=False)["ok"]


def test_thin_wall_sampled_off_a_concave_face_is_dropped():
    # augura probes a UV grid over large faces; on this L-shaped side face some grid
    # points lie outside the face, next to the rounded edges, and read the gap as a wall
    import augura
    from build123d import Polygon, extrude, fillet

    side = Polygon((0, 0), (45, 0), (45, 6), (10, 6), (10, 20), (0, 20), align=None)
    part = extrude(side, amount=8)
    contour = part.edges().filter_by(
        lambda e: e.bounding_box().size.Z < 0.01 and e.center().X > 0.01 and e.center().Y > 0.01
    )
    part = fillet(contour, 2)
    assert [f.kind for f in augura.find_thin_walls(part)] == ["thin_wall"]  # the artefact
    report = inspect.validate(part)
    assert "thin_wall" not in {w["kind"] for w in report["printability"]["warnings"]}


def test_real_thin_wall_is_still_reported():
    report = inspect.validate(footprint(40, 0.5, 20))
    assert "thin_wall" in {w["kind"] for w in report["printability"]["warnings"]}
