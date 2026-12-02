"""FDM process assumptions shared by every model.

All values are millimetres. These are design-side numbers: what the CAD model
should look like so that a typical 0.4 mm nozzle printer produces a good part.

MODEL WALL THICKNESS != SLICER LINE WIDTH.
A 0.4 mm nozzle extrudes 0.42 mm outer / 0.45 mm inner wall lines (Anycubic Slicer Next,
"0.20mm Standard @Anycubic Kobra X 0.4 nozzle"). A thin wall is traced from BOTH faces,
so its cross-section holds 2 outer lines plus inner lines: the classic wall generator only
fills even counts (0.80 / 1.61 mm); odd counts (1.20 mm = 3 lines) need Arachne. a wall is built from several
perimeters that overlap. Use `wall_for_lines()` to size thin walls
so they hold a whole number of lines (no gap fill / no single-line slivers).

Sandbox note: this module must only import build123d / math / dataclasses so it
stays importable inside the build123d-mcp `execute()` sandbox.
"""

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class FDMProfile:
    printer: str = "Anycubic Kobra X"
    build_volume: tuple[float, float, float] = (260.0, 260.0, 260.0)  # X, Y, Z in mm
    nozzle_diameter: float = 0.4
    line_width: float = 0.42  # outer wall line, Kobra X 0.4 profile in Anycubic Slicer Next
    inner_line_width: float = 0.45  # inner wall lines, same profile
    layer_height: float = 0.2
    first_layer_height: float = 0.2
    max_overhang_deg: float = 45.0  # measured from vertical; steeper needs support
    max_bridge_length: float = 10.0  # conservative unsupported bridge span
    elephant_foot_chamfer: float = 0.4  # 45 deg chamfer on bed-contact outer edges

    @property
    def bead_overlap(self) -> float:
        """Overlap of adjacent lines (Slic3r/Prusa/Orca oval-bead model)."""
        return self.layer_height * (1 - math.pi / 4)

    def wall_for_lines(self, lines: int) -> float:
        """Thin-wall thickness filled by exactly `lines` lines across its section:
        an outer line on each face plus (lines - 2) inner lines. Verified by slicing in
        Anycubic Slicer Next: 1.20 mm -> 0.42 + 0.45 + 0.42 with Arachne, no gap fill."""
        if lines < 2:
            raise ValueError("a wall traced from both faces has at least 2 lines")
        widths = 2 * self.line_width + (lines - 2) * self.inner_line_width
        return widths - (lines - 1) * self.bead_overlap


FDM = FDMProfile()

# Wall thickness guidance (model geometry, not line width).
MIN_WALL = 1.2  # ~3 perimeters: the thinnest wall for any functional feature
STRUCTURAL_WALL = 2.0  # load-bearing walls, screw bosses, clips
MIN_FLOOR = 1.0  # 5 layers at 0.2 mm: minimum top/bottom skin
MIN_FEATURE = 0.8  # smallest positive feature (pin, rib) that prints reliably

# Fits: DIAMETRAL clearance (hole diameter minus shaft diameter) for round parts
# printed on a calibrated printer. Halve these for a per-side gap.
# Always print a test coupon before relying on PRESS / SNUG.
FIT_PRESS = 0.05
FIT_SNUG = 0.15
FIT_SLIDING = 0.30
FIT_LOOSE = 0.50

# Per-side gap between flat mating faces (lids, slots, drawers).
GAP_TIGHT = 0.15
GAP_NORMAL = 0.20
GAP_LOOSE = 0.30

# Snap-fit guidance (PLA/PETG): keep strain low and the hook root filleted.
SNAP_UNDERCUT = 0.6  # hook overhang for a cantilever snap
SNAP_ARM_MIN_THICKNESS = 1.2
