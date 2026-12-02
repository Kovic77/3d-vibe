"""FDM design helpers for parametric build123d models.

Import from models as `from fdm import FDM, MIN_WALL, M4, vertical_hole_cutters`.
Allowed inside the build123d-mcp sandbox via `--allow-imports fdm,models` (.mcp.json).
"""

from fdm.fasteners import M2, M2_5, M3, M4, M5, M6, M8, SCREWS, MetricScrew
from fdm.features import (
    CUT_OVERSHOOT,
    chamfer_bed_edges,
    counterbore_cutters,
    teardrop,
    vertical_hole_cutters,
)
from fdm.ornaments import Smile, front_teeth_outline, smile_outline
from fdm.printer import (
    FDM,
    FIT_LOOSE,
    FIT_PRESS,
    FIT_SLIDING,
    FIT_SNUG,
    GAP_LOOSE,
    GAP_NORMAL,
    GAP_TIGHT,
    MIN_FEATURE,
    MIN_FLOOR,
    MIN_WALL,
    SNAP_ARM_MIN_THICKNESS,
    SNAP_UNDERCUT,
    STRUCTURAL_WALL,
    FDMProfile,
)
from fdm.slicer import (
    IRONING_FINE,
    KOBRA_X_HIGH_QUALITY,
    KOBRA_X_PLA,
    nozzle_temperatures,
    per_filament,
    pla_functional,
)
from fdm.snaps import PlateSnap, snap_insert_add, snap_insert_cut, snap_seat_cut

__all__ = [
    "CUT_OVERSHOOT",
    "FDM",
    "FIT_LOOSE",
    "FIT_PRESS",
    "FIT_SLIDING",
    "FIT_SNUG",
    "GAP_LOOSE",
    "GAP_NORMAL",
    "GAP_TIGHT",
    "IRONING_FINE",
    "KOBRA_X_HIGH_QUALITY",
    "KOBRA_X_PLA",
    "M2",
    "M2_5",
    "M3",
    "M4",
    "M5",
    "M6",
    "M8",
    "MIN_FEATURE",
    "MIN_FLOOR",
    "MIN_WALL",
    "SCREWS",
    "SNAP_ARM_MIN_THICKNESS",
    "SNAP_UNDERCUT",
    "STRUCTURAL_WALL",
    "FDMProfile",
    "MetricScrew",
    "PlateSnap",
    "Smile",
    "chamfer_bed_edges",
    "counterbore_cutters",
    "front_teeth_outline",
    "nozzle_temperatures",
    "per_filament",
    "pla_functional",
    "smile_outline",
    "snap_insert_add",
    "snap_insert_cut",
    "snap_seat_cut",
    "teardrop",
    "vertical_hole_cutters",
]
