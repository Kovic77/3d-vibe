"""Decorative 2D outlines for character faces (toys, kids' items): a grin, front teeth.

Shared by a shell that carries a mouth pocket and by the insert that goes into it, so the
pocket and the mouth come from one construction. Sketches lie in the XY plane
with the mouth corners at (+-width / 2, 0); place them with Pos / a Plane.

Sandbox note: imports only build123d / dataclasses, importable inside the build123d-mcp sandbox.
"""

from dataclasses import dataclass

from build123d import *


@dataclass(frozen=True)
class Smile:
    """A grin: an upper-lip arc over a deeper chin arc, both through the two corners."""

    width: float  # corner to corner (sharp corners, before rounding)
    top_sag: float  # the upper lip dips this much at the centre
    bottom_sag: float  # the chin dips this much at the centre
    corner_radius: float

    def __post_init__(self):
        if not 0 < self.top_sag < self.bottom_sag:
            raise ValueError("need 0 < top_sag < bottom_sag")
        if self.bottom_sag > self.width / 2:
            raise ValueError("bottom_sag > width / 2: the chin arc would pass a semicircle")

    @property
    def lip_radius(self) -> float:
        return ((self.width / 2) ** 2 + self.top_sag**2) / (2 * self.top_sag)

    @property
    def chin_radius(self) -> float:
        return ((self.width / 2) ** 2 + self.bottom_sag**2) / (2 * self.bottom_sag)


def smile_outline(smile: Smile, grow: float = 0.0) -> Sketch:
    """The grin's outline, offset outward by `grow` (pockets) when given."""
    hw = smile.width / 2
    chin = ThreePointArc((-hw, 0), (0, -smile.bottom_sag), (hw, 0))
    lip = ThreePointArc((hw, 0), (0, -smile.top_sag), (-hw, 0))
    face = Face(Wire([chin, lip]))  # counter-clockwise: normal +Z
    face = face.fillet_2d(smile.corner_radius, face.vertices())
    return offset(face, grow) if grow else Sketch() + face


def front_teeth_outline(
    smile: Smile,
    tooth_width: float,
    tooth_length: float,
    tooth_gap: float,
    corner_radius: float,
    lip_band: float,
    grow: float = 0.0,
) -> Sketch:
    """Two front teeth either side of the centre line, hanging lip_band below the upper lip
    (their tops follow it), tips tooth_length below the lip's lowest point. Offset outward by
    `grow` (the holes they sit in) when given."""
    tip = -smile.top_sag - tooth_length
    height = -tip  # up to the corners' line, above the lip: the lip clips the tops
    teeth = [
        Pos(side * (tooth_gap + tooth_width) / 2, tip / 2)
        * RectangleRounded(tooth_width, height, corner_radius)
        for side in (-1, 1)
    ]
    outline = smile_outline(smile, -lip_band) & (Sketch() + teeth)
    return offset(outline, grow) if grow else outline
