"""Mounting plate: 60 x 40 x 6 mm with two 5 mm through holes, 40 mm apart.

Print orientation: flat on the bed (60 x 40 face down), no supports.
Datum: centred on X/Y, bottom face on Z = 0.
"""

from dataclasses import dataclass

from build123d import *

from fdm import FDM, MIN_WALL, chamfer_bed_edges, vertical_hole_cutters


@dataclass(frozen=True)
class Params:
    overall_width: float = 60.0  # X
    overall_depth: float = 40.0  # Y
    thickness: float = 6.0  # Z
    hole_diameter: float = 5.0  # as specified; not an ISO clearance size
    hole_spacing: float = 40.0  # centre-to-centre along X, symmetric about the centre
    corner_radius: float = 0.0  # vertical corner rounding, 0 = sharp
    bed_chamfer: float = FDM.elephant_foot_chamfer  # outer bottom edges only

    def __post_init__(self):
        edge_wall = (self.overall_width - self.hole_spacing - self.hole_diameter) / 2
        if edge_wall < MIN_WALL:
            raise ValueError(f"hole-to-edge wall {edge_wall:.2f} mm < MIN_WALL {MIN_WALL} mm")
        if self.hole_diameter >= self.overall_depth - 2 * MIN_WALL:
            raise ValueError("hole_diameter leaves less than MIN_WALL across the depth")


def make(p: Params = Params()) -> Part:
    if p.corner_radius > 0:
        outline = RectangleRounded(p.overall_width, p.overall_depth, p.corner_radius)
    else:
        outline = Rectangle(p.overall_width, p.overall_depth)
    plate = extrude(outline, amount=p.thickness)

    hole_positions = [(-p.hole_spacing / 2, 0.0), (p.hole_spacing / 2, 0.0)]
    plate -= vertical_hole_cutters(hole_positions, p.hole_diameter, 0.0, p.thickness)

    return chamfer_bed_edges(plate, p.bed_chamfer)


result = make()
