"""<Part name>: one-line description of function and key dimensions.

Print orientation: <which face on the bed, supports needed?>
Datum: <e.g. centred on X/Y, bottom face on Z = 0>

Copy to src/models/<snake_case_name>.py (versioned) or private/models/<snake_case_name>.py
(git-ignored, personal). Files starting with "_" are ignored by `cad`.
"""

from dataclasses import dataclass

from build123d import *

from fdm import FDM, MIN_WALL, chamfer_bed_edges


@dataclass(frozen=True)
class Params:
    # All dimensions in mm. Name every dimension; no magic numbers in make().
    overall_width: float = 40.0  # X
    overall_depth: float = 20.0  # Y
    overall_height: float = 10.0  # Z (build direction)
    wall_thickness: float = 2.0
    bed_chamfer: float = FDM.elephant_foot_chamfer

    def __post_init__(self):
        if self.wall_thickness < MIN_WALL:
            raise ValueError(f"wall_thickness {self.wall_thickness} < MIN_WALL {MIN_WALL}")


def make(p: Params = Params()) -> Part:
    # 1. dominant body  2. secondary features (holes, ribs, pockets)  3. finishing (chamfers, fillets)
    body = extrude(Rectangle(p.overall_width, p.overall_depth), amount=p.overall_height)
    return chamfer_bed_edges(body, p.bed_chamfer)


result = make()
