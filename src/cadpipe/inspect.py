"""Measurement and validation of a built part (same checks the MCP performs)."""

import math

from build123d import Part

from fdm import FDM

BED_TOLERANCE = 1e-3
BED_MARGIN = 5.0  # free bed around an axis-aligned footprint for skirt / brim


def measure(part: Part) -> dict:
    bb = part.bounding_box()
    com = part.center()
    return {
        "bbox_size": [round(v, 4) for v in bb.size],
        "bbox_min": [round(v, 4) for v in bb.min],
        "bbox_max": [round(v, 4) for v in bb.max],
        "volume_mm3": round(part.volume, 3),
        "surface_area_mm2": round(part.area, 3),
        "center_of_mass": [round(v, 4) for v in com],
        "topology": {
            "solids": len(part.solids()),
            "shells": len(part.shells()),
            "faces": len(part.faces()),
            "edges": len(part.edges()),
        },
    }


def validate(part: Part, printability: bool = True) -> dict:
    """Return {"ok": bool, "errors": [...], "warnings": [...], "notes": [...], "printability": {...}}."""
    errors, warnings, notes = [], [], []
    solids = part.solids()
    if not part.is_valid:
        errors.append("BRep is not valid (part.is_valid is False)")
    if len(solids) != 1:
        errors.append(f"expected exactly 1 solid, found {len(solids)}")
    if part.volume <= 0:
        errors.append("non-positive volume")
    for i, solid in enumerate(solids):
        if any(not shell.is_manifold for shell in solid.shells()):
            errors.append(f"solid {i} has a non-manifold / open shell")

    bb = part.bounding_box()
    bed_x, bed_y, bed_z = FDM.build_volume
    fits_axis_aligned = bb.size.X <= bed_x + BED_TOLERANCE and bb.size.Y <= bed_y + BED_TOLERANCE
    # footprint turned 45 deg about Z: its bounding square, centred on the bed
    diagonal = (bb.size.X + bb.size.Y) / math.sqrt(2)
    fits_diagonal = diagonal <= min(bed_x, bed_y)
    if bb.size.Z > bed_z + BED_TOLERANCE or not (fits_axis_aligned or fits_diagonal):
        errors.append(
            f"part {bb.size.X:.1f} x {bb.size.Y:.1f} x {bb.size.Z:.1f} mm exceeds the "
            f"{FDM.printer} build volume {FDM.build_volume}"
        )
    elif bb.size.X > bed_x - BED_MARGIN or bb.size.Y > bed_y - BED_MARGIN:
        fills = f"footprint {bb.size.X:.1f} x {bb.size.Y:.1f} mm fills the {bed_x:.0f} x {bed_y:.0f} mm bed"
        if fits_diagonal:  # a placement instruction, not a defect
            notes.append(f"{fills}: rotate it 45 deg about Z in the slicer ({diagonal:.1f} mm)")
        else:
            warnings.append(f"{fills}: no room for a skirt or brim")
    if abs(bb.min.Z) > BED_TOLERANCE:
        warnings.append(
            f"part does not rest on Z=0 (min Z = {bb.min.Z:.3f}); "
            "model it in print orientation with the bed face on Z=0"
        )

    report = {"ok": not errors, "errors": errors, "warnings": warnings, "notes": notes}
    if printability and not errors:
        report["printability"] = _printability(part)
    return report


def _printability(part: Part) -> dict:
    """FDM checks via augura (overhangs, thin walls, min feature, tip-over, brim)."""
    import augura

    result = augura.analyze(
        part,
        support_angle=90 - FDM.max_overhang_deg,
        nozzle=FDM.nozzle_diameter,
        min_perimeters=2,
        bed_tol=BED_TOLERANCE,
        build_volume=FDM.build_volume,
    )
    findings = result.to_dict().get("findings", [])
    min_wall = FDM.nozzle_diameter * 2  # min_perimeters above
    if any(f["kind"] == "thin_wall" for f in findings):
        thinnest = _on_face_min_wall(part)
        if thinnest is not None and thinnest >= min_wall:
            findings = [f for f in findings if f["kind"] != "thin_wall"]
        elif thinnest is not None:  # report the wall measured from on-face points
            for f in findings:
                if f["kind"] == "thin_wall":
                    f["message"] = (
                        f"Wall as thin as {thinnest:.2f} mm; below 2 perimeters at a "
                        f"{FDM.nozzle_diameter} mm nozzle ({min_wall:.1f} mm)"
                    )
    # "info" findings (e.g. every short bridge over a hex hole) are summarised as counts;
    # warnings/errors are listed in full because they need a decision.
    info_counts: dict[str, int] = {}
    for finding in findings:
        if finding.get("severity") == "info":
            info_counts[finding["kind"]] = info_counts.get(finding["kind"], 0) + 1
    warnings = [f for f in findings if f.get("severity") != "info"]
    return {"count": len(warnings), "warnings": warnings, "info_counts": info_counts}


def _on_face_min_wall(part: Part) -> float | None:
    """Thinnest wall, sampled as augura does but only from points ON their face.

    augura probes a UV grid over each large face; on a concave planar face (an L-shaped
    side, a profile with rounded edges) some grid points lie outside the trimmed face,
    in the air next to the part, and their rays report the gap to a neighbouring face as
    a "wall". Returns None if augura's sampler is unavailable (keep its finding then).
    """
    try:
        from augura.wall_thickness import _RAY_TOL, _face_sample_pairs
        from build123d import Axis
    except ImportError:
        return None
    thinnest = None
    for face in part.faces():
        for point, inward in _face_sample_pairs(face):
            if face.distance_to(point) > BED_TOLERANCE:
                continue  # grid point outside the trimmed face
            try:
                hits = part.find_intersection_points(Axis(point, inward))
            except Exception:  # noqa: BLE001, S112 - a ray grazing a degenerate point throws in OCCT; skip it as augura does
                continue
            ahead = [(hit - point).dot(inward) for hit, _ in hits]
            ahead = [d for d in ahead if d > _RAY_TOL]
            if ahead and (thinnest is None or min(ahead) < thinnest):
                thinnest = min(ahead)
    return thinnest
