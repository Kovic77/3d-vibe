"""Click-in snap for a flat insert pressed into a pocket of a thin printed wall.

Made for inserts printed FACE DOWN (front on the bed, back up) going into walls printed
upright, where there is no room behind the wall for anything to stick out:

- insert side: a short rigid post with a lip stands on a hub carried by a spring beam. The
  beam is anchored at both ends, so it prints as a bridge over a void, and it flexes IN
  the print plane: its bending stress runs along the layer lines (strong), unlike a split
  peg printed upright (stressed across layers, it snaps off).
- wall side: a hole through the outer part of the wall and a counterbore from the inside,
  so the lip latches behind the hole's edge INSIDE the wall thickness.

Pressing the insert in, the lip's 45 deg ramp pushes the post up (the beam flexes), the lip
passes the hole and springs back down behind its bottom edge. Gravity pulls the insert
down in its pocket, which only deepens the latch. To release: from inside the wall, push
the lip up and the insert out.

Snap-fit practice applied: peak strain below MAX_SNAP_STRAIN (fillets at the beam roots
shorten the arms, so the strain is computed on the shortened arms); bending along the
layer lines; 45 deg lead-in, 90 deg (permanent) latch face; the insert is LOCATED by its
pocket and only RETAINED by the snap; generous room where printed holes come out small
(the bridged top of the seat hole sags, its sides shrink), tight only on the latching edge.

Frame for every solid here (the "face frame"): the insert's back face / the pocket floor on
Z = 0, the insert at Z > 0 (outward), the wall at Z < 0; Y is up on the wall (the lip points
-Y, down); X along the wall. Sandbox note: build123d / math / dataclasses only.
"""

from dataclasses import dataclass

from build123d import *

from fdm.features import CUT_OVERSHOOT
from fdm.printer import MIN_FEATURE

MAX_SNAP_STRAIN = 0.03  # worst case (insert held low in its pocket): below PLA's ~3 % yield
MAX_SNAP_STRAIN_NOMINAL = 0.02  # an ordinary click: brittle PLA, assembled once


@dataclass(frozen=True)
class PlateSnap:
    post_width: float = 3.0  # X
    post_height: float = 2.0  # Y
    lip: float = 0.4  # latch depth below the post
    clearance: float = 0.1  # latching edge and post tip: sets the latch, keep it tight
    side_clearance: float = 0.2  # post to the seat hole's sides (X)
    rise_margin: float = 0.3  # room above the risen post (a bridged hole top sags)
    max_play: float = 0.2  # how low the insert may sit in its pocket (the pocket gap)
    beam_length: float = 17.0  # anchor to anchor (a bridge when printed)
    beam_width: float = 0.8  # Y, the flex direction: two perimeter lines
    beam_thickness: float = 0.8  # Z
    hub_length: float = 3.4  # X, rigid middle of the beam; the post stands fully on it
    root_radius: float = 0.4  # in-plane fillets where the beam meets anchors and hub
    slot: float = 0.8  # free space beside the beam and hub (>= deflection + margin)
    void: float = 0.8  # under the beam (Z), so it is free of the insert's skin
    wall_outer: float = 0.8  # wall part the lip hooks behind
    counterbore: float = 0.9  # inner wall part that houses the lip
    counterbore_margin: float = 0.5  # counterbore beyond the post, X

    def __post_init__(self):
        if self.beam_width < MIN_FEATURE:
            raise ValueError(f"beam_width < MIN_FEATURE {MIN_FEATURE}")
        if self.slot < self.deflection + 0.2:
            raise ValueError("slot leaves no room for the beam to flex")
        if self.hub_length < self.post_width:
            raise ValueError("post wider than its hub: it would overhang the slots")
        if self.root_radius < self.beam_width / 2:
            raise ValueError("root_radius < beam_width / 2: a stress raiser at the beam roots")
        if self.counterbore_margin < self.side_clearance:
            raise ValueError("counterbore narrower than the seat hole")
        if self.lip <= self.clearance:
            raise ValueError("lip <= clearance: nothing to latch")
        if self.post_length - self.lip < self.wall_outer + self.clearance:
            raise ValueError("the lip's ramp reaches into the hole: counterbore too shallow")
        if self.strain > MAX_SNAP_STRAIN:
            raise ValueError(f"beam strain {self.strain:.3f} > {MAX_SNAP_STRAIN}")
        if self.nominal_strain > MAX_SNAP_STRAIN_NOMINAL:
            raise ValueError(f"click strain {self.nominal_strain:.3f} > {MAX_SNAP_STRAIN_NOMINAL}")

    @property
    def wall(self) -> float:
        """Wall thickness behind the pocket floor that this snap needs (exactly)."""
        return self.wall_outer + self.counterbore

    @property
    def post_length(self) -> float:
        return self.wall - self.clearance  # stops short of the wall's inner face

    @property
    def insert_depth(self) -> float:
        """Insert thickness used at its back by the beam and its void."""
        return self.beam_thickness + self.void

    @property
    def deflection(self) -> float:
        """Worst case: the insert sits max_play low, the lip still has to clear the edge."""
        return self.lip - self.clearance + self.max_play

    def _strain(self, deflection: float) -> float:
        """Peak strain: two fixed-guided arms either side of the hub, eps = 3 d b / a^2,
        the arms shortened by the root fillets (conservative)."""
        arm = (self.beam_length - self.hub_length) / 2 - self.root_radius
        return 3 * deflection * self.beam_width / arm**2

    @property
    def strain(self) -> float:
        """Worst case: the insert held at the bottom of its pocket while clicked in."""
        return self._strain(self.deflection)

    @property
    def nominal_strain(self) -> float:
        """An ordinary click: the insert centred, the lip lifts the post lip - clearance."""
        return self._strain(self.lip - self.clearance)

    @property
    def latch(self) -> float:
        """Nominal overlap of the lip behind the hole's edge (more once the insert hangs)."""
        return self.lip - self.clearance

    @property
    def seat_top(self) -> float:
        """Top of the seat hole and counterbore (Y): the post rises lip - clearance."""
        return self.post_height / 2 + self.lip + self.clearance + self.rise_margin

    @property
    def seat_bottom(self) -> float:
        """Bottom of the counterbore (Y): the lip of an insert hanging max_play low."""
        return -self.post_height / 2 - self.lip - self.max_play - 2 * self.clearance

    @property
    def seat_half_width(self) -> float:
        """Half width (X) of the counterbore, the widest part of the seat."""
        return self.post_width / 2 + self.counterbore_margin

    @property
    def pocket_half_height(self) -> float:
        """Half height (Y) of the spring pocket in the insert's back."""
        return self.post_height / 2 + self.slot


def _box(x0, x1, y0, y1, z0, z1) -> Part:
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def snap_insert_cut(s: PlateSnap) -> Part:
    """Remove from the insert: the pocket around the spring beam (slots + void)."""
    half_y = s.pocket_half_height
    return _box(
        -s.beam_length / 2, s.beam_length / 2, -half_y, half_y, -CUT_OVERSHOOT, s.insert_depth
    )


def _slot(s: PlateSnap) -> Face:
    """The free space above the beam and beside the hub (+Y); its corners on the beam are
    rounded, which leaves fillets at the beam's roots (anchors and hub)."""
    half_l, half_hub = s.beam_length / 2, s.hub_length / 2
    beam_top, hub_top = s.beam_width / 2, s.post_height / 2
    outline = [
        (-half_l, beam_top), (-half_hub, beam_top), (-half_hub, hub_top), (half_hub, hub_top),
        (half_hub, beam_top), (half_l, beam_top), (half_l, s.pocket_half_height),
        (-half_l, s.pocket_half_height),
    ]  # fmt: skip
    face = Face(Wire.make_polygon([Vector(x, y) for x, y in outline], close=True))
    roots = [v for v in face.vertices() if abs(v.Y - beam_top) < 1e-6]
    return face.fillet_2d(s.root_radius, roots)


def snap_insert_add(s: PlateSnap) -> Part:
    """Add to the insert (after the cut): beam with hub and root fillets, post and lip."""
    o = CUT_OVERSHOOT
    slot = _slot(s)
    plan = Rectangle(s.beam_length + 2 * o, 2 * s.pocket_half_height) - slot - slot.mirror(Plane.XZ)
    spring = extrude(plan, amount=s.beam_thickness)  # beam + hub, anchored past both ends
    post = _box(
        -s.post_width / 2, s.post_width / 2,
        -s.post_height / 2, s.post_height / 2, -s.post_length, o,
    )  # fmt: skip
    face = -s.post_height / 2  # the post's -Y face
    latch_z = -(s.wall_outer + s.clearance)
    profile = Polygon(
        (face + o, -s.post_length),
        (face - s.lip, -s.post_length + s.lip),  # 45 deg ramp: pushes the post up
        (face - s.lip, latch_z),  # latch face, parallel to the wall
        (face + o, latch_z),
        align=None,
    )
    lip = extrude(Plane.YZ * profile, amount=s.post_width / 2, both=True)
    return spring + post + lip


def snap_seat_cut(s: PlateSnap) -> Part:
    """Remove from the wall: hole through the outer part, counterbore through the inner."""
    half_hole = s.post_width / 2 + s.side_clearance
    hole = _box(
        -half_hole, half_hole, -s.post_height / 2 - s.clearance, s.seat_top,
        -s.wall_outer - CUT_OVERSHOOT, CUT_OVERSHOOT,
    )  # fmt: skip
    counterbore = _box(
        -s.seat_half_width, s.seat_half_width, s.seat_bottom, s.seat_top,
        -s.wall - 1.0, -s.wall_outer,
    )  # fmt: skip
    return hole + counterbore
