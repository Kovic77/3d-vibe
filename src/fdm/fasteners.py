"""Metric fastener reference dimensions for printed parts (mm).

Clearance holes follow ISO 273 "medium". Socket head sizes follow ISO 4762,
hex nuts ISO 4032. Heat-set insert holes vary by insert brand: the values here
suit common "short" brass inserts (e.g. CNC Kitchen / Ruthex style) and MUST be
checked against the insert datasheet before printing a production part.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class MetricScrew:
    name: str
    nominal: float  # thread major diameter
    clearance_hole: float  # ISO 273 medium; screw passes freely
    tap_hole: float  # screw self-threads into plastic
    head_diameter: float  # ISO 4762 socket head
    head_height: float
    nut_across_flats: float  # ISO 4032 hex nut
    nut_thickness: float
    insert_hole: float  # heat-set insert pilot hole (check datasheet!)
    insert_depth: float

    @property
    def counterbore_diameter(self) -> float:
        """Socket head counterbore: head + 0.6 mm diametral clearance for FDM."""
        return self.head_diameter + 0.6

    @property
    def nut_trap_across_flats(self) -> float:
        """Hex nut pocket width: nut + 0.3 mm so the nut drops in by hand."""
        return self.nut_across_flats + 0.3


M2 = MetricScrew("M2", 2.0, 2.4, 1.7, 3.8, 2.0, 4.0, 1.6, 3.2, 3.5)
M2_5 = MetricScrew("M2.5", 2.5, 2.9, 2.1, 4.5, 2.5, 5.0, 2.0, 3.6, 4.0)
M3 = MetricScrew("M3", 3.0, 3.4, 2.5, 5.5, 3.0, 5.5, 2.4, 4.0, 4.0)
M4 = MetricScrew("M4", 4.0, 4.5, 3.3, 7.0, 4.0, 7.0, 3.2, 5.6, 5.0)
M5 = MetricScrew("M5", 5.0, 5.5, 4.2, 8.5, 5.0, 8.0, 4.0, 6.4, 6.0)
M6 = MetricScrew("M6", 6.0, 6.6, 5.0, 10.0, 6.0, 10.0, 5.0, 8.0, 8.0)
M8 = MetricScrew("M8", 8.0, 9.0, 6.8, 13.0, 8.0, 13.0, 6.5, 10.0, 10.0)

SCREWS = {s.name: s for s in (M2, M2_5, M3, M4, M5, M6, M8)}
