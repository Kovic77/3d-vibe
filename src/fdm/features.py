"""Reusable FDM-friendly geometry helpers (build123d algebra mode).

Conventions: millimetres, Z is the print (build) direction, the part rests on
Z = 0 in its print orientation. Cutter helpers return solids to SUBTRACT, and
extend slightly past the faces they cut so booleans never leave zero-thickness skins.
"""

import math

from build123d import *

from fdm.fasteners import MetricScrew

CUT_OVERSHOOT = 0.01  # cutters extend this far past the cut faces


def vertical_hole_cutters(
    positions: list[tuple[float, float]],
    diameter: float,
    z_bottom: float,
    z_top: float,
) -> Part:
    """Cylinders along Z at each (x, y), spanning z_bottom..z_top (plus overshoot)."""
    height = z_top - z_bottom + 2 * CUT_OVERSHOOT
    z_mid = (z_top + z_bottom) / 2
    return Part() + [Pos(x, y, z_mid) * Cylinder(diameter / 2, height) for x, y in positions]


def counterbore_cutters(
    positions: list[tuple[float, float]],
    screw: MetricScrew,
    z_bottom: float,
    z_top: float,
    counterbore_depth: float,
) -> Part:
    """Clearance holes with a socket-head counterbore opening at z_top."""
    holes = vertical_hole_cutters(positions, screw.clearance_hole, z_bottom, z_top)
    bores = vertical_hole_cutters(
        positions, screw.counterbore_diameter, z_top - counterbore_depth, z_top
    )
    return holes + bores


def teardrop(diameter: float, overhang_deg: float = 45.0) -> Sketch:
    """2D teardrop for HORIZONTAL holes: prints without support.

    Drawn in the XY plane with the point toward +Y; place it on a vertical plane
    so that +Y maps to the build direction (+Z), e.g. `Plane.XZ * teardrop(5)`.
    """
    r = diameter / 2
    half_angle = math.radians(overhang_deg)
    tip_y = r / math.sin(half_angle)
    tangent_x = r * math.cos(half_angle)
    tangent_y = r * math.sin(half_angle)
    # Counter-clockwise (normal +Z) like Circle, so the union fuses into ONE face. A clockwise
    # triangle stays a separate, reversed face: extrude() pushes it the opposite way and the
    # cut hole comes out round, without its tip.
    tip = Polygon((tangent_x, tangent_y), (0, tip_y), (-tangent_x, tangent_y), align=None)
    return Circle(r) + tip


def chamfer_bed_edges(part: Part, size: float) -> Part:
    """Chamfer the OUTER bottom edges (elephant-foot compensation).

    Only the outer wire of the lowest face is chamfered, so holes that open on
    the bed keep their nominal diameter.
    """
    if size <= 0:
        return part
    bottom_face = part.faces().sort_by(Axis.Z)[0]
    return part.chamfer(size, None, bottom_face.outer_wire().edges())
