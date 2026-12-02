"""Wall bracket: 80 x 40 x 25 mm L-bracket with two M4 clearance holes.

The 40 mm leg screws to the wall (two M4 holes); the 25 mm leg supports the load.
Print orientation: wall leg flat on the bed, support leg vertical, no supports needed.
Datum: centred on X, wall leg on Z = 0, back face of the support leg at Y = -overall_depth/2.
"""

from dataclasses import dataclass

from build123d import *

from fdm import FDM, M4, STRUCTURAL_WALL, MetricScrew, chamfer_bed_edges, vertical_hole_cutters


@dataclass(frozen=True)
class Params:
    overall_width: float = 80.0  # X, length of the bracket
    overall_depth: float = 40.0  # Y, wall leg
    overall_height: float = 25.0  # Z, support leg
    thickness: float = 5.0  # both legs
    inner_fillet_radius: float = 3.0  # stiffens the inside corner
    screw: MetricScrew = M4
    hole_spacing: float = 50.0  # centre-to-centre along X
    bed_chamfer: float = FDM.elephant_foot_chamfer

    def __post_init__(self):
        if self.thickness < STRUCTURAL_WALL:
            raise ValueError(f"thickness {self.thickness} < STRUCTURAL_WALL {STRUCTURAL_WALL}")
        edge_wall = (self.overall_width - self.hole_spacing - self.screw.clearance_hole) / 2
        if edge_wall < STRUCTURAL_WALL:
            raise ValueError(f"hole-to-end wall {edge_wall:.2f} mm < {STRUCTURAL_WALL} mm")


def make(p: Params = Params()) -> Part:
    back_y = -p.overall_depth / 2
    inner_y = back_y + p.thickness

    wall_leg = Pos(0, 0, p.thickness / 2) * Box(p.overall_width, p.overall_depth, p.thickness)
    support_leg = Pos(0, back_y + p.thickness / 2, p.overall_height / 2) * Box(
        p.overall_width, p.thickness, p.overall_height
    )
    bracket = wall_leg + support_leg

    if p.inner_fillet_radius > 0:
        inner_corner = (
            bracket.edges()
            .filter_by(Axis.X)
            .filter_by(lambda e: abs(e.center().Y - inner_y) < 1e-6)
            .filter_by(lambda e: abs(e.center().Z - p.thickness) < 1e-6)
        )
        bracket = bracket.fillet(p.inner_fillet_radius, inner_corner)

    # Holes centred in the free span of the wall leg (between fillet and front edge).
    free_start_y = inner_y + p.inner_fillet_radius
    hole_y = (free_start_y + p.overall_depth / 2) / 2
    hole_positions = [(-p.hole_spacing / 2, hole_y), (p.hole_spacing / 2, hole_y)]
    bracket -= vertical_hole_cutters(hole_positions, p.screw.clearance_hole, 0.0, p.thickness)

    return chamfer_bed_edges(bracket, p.bed_chamfer)


result = make()
