"""Manufacturing exports: STEP (exact B-rep), STL and 3MF (meshes for slicers)."""

from pathlib import Path

from build123d import Mesher, Part, export_step, export_stl

FORMATS = ("stl", "step", "3mf")

# Mesh resolution: 0.01 mm chordal deviation is far below FDM resolution and
# keeps round holes round in the slicer; 0.1 rad keeps file sizes sane.
LINEAR_TOLERANCE = 0.01
ANGULAR_TOLERANCE = 0.1


def export(part: Part, name: str, output_root: Path, formats: tuple[str, ...] = FORMATS) -> dict:
    written = {}
    for fmt in formats:
        if fmt not in FORMATS:
            raise ValueError(f"unknown format '{fmt}', expected one of {FORMATS}")
        out_dir = output_root / fmt
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"{name}.{fmt}"
        if fmt == "stl":
            ok = export_stl(
                part, path, tolerance=LINEAR_TOLERANCE, angular_tolerance=ANGULAR_TOLERANCE
            )
            if not ok:
                raise RuntimeError(f"STL export failed: {path}")
        elif fmt == "step":
            if not export_step(part, path):
                raise RuntimeError(f"STEP export failed: {path}")
        elif fmt == "3mf":
            mesher = Mesher()  # default unit: millimetre
            mesher.add_shape(
                part,
                linear_deflection=LINEAR_TOLERANCE,
                angular_deflection=ANGULAR_TOLERANCE,
                part_number=name,
            )
            mesher.write(str(path))
        written[fmt] = str(path)
    return written


def verify_exports(part: Part, written: dict) -> dict:
    """Re-read every exported file and compare it to the source B-rep."""
    reference = part.volume
    results = {}
    for fmt, path in written.items():
        if fmt == "step":
            results[fmt] = _verify_step(path, reference)
        elif fmt == "stl":
            results[fmt] = _verify_stl(path, reference)
        elif fmt == "3mf":
            results[fmt] = _verify_3mf(path, reference)
    return results


def _volume_check(volume: float, reference: float, rel_tol: float) -> dict:
    error = abs(volume - reference) / reference
    return {"volume_mm3": round(volume, 3), "rel_error": round(error, 6), "ok": error <= rel_tol}


def _verify_step(path: str, reference: float) -> dict:
    from build123d import import_step

    shape = import_step(path)
    result = _volume_check(shape.volume, reference, 1e-6)
    result["valid"] = shape.is_valid
    result["ok"] = result["ok"] and shape.is_valid
    return result


def _verify_stl(path: str, reference: float) -> dict:
    import vtk

    reader = vtk.vtkSTLReader()
    reader.SetFileName(path)
    clean = vtk.vtkCleanPolyData()  # merge duplicate STL vertices before topology checks
    clean.SetInputConnection(reader.GetOutputPort())
    clean.Update()
    mesh = clean.GetOutput()

    edges = vtk.vtkFeatureEdges()
    edges.SetInputData(mesh)
    edges.BoundaryEdgesOn()
    edges.NonManifoldEdgesOn()
    edges.FeatureEdgesOff()
    edges.ManifoldEdgesOff()
    edges.Update()
    open_edges = edges.GetOutput().GetNumberOfCells()

    mass = vtk.vtkMassProperties()
    mass.SetInputData(mesh)
    result = _volume_check(mass.GetVolume(), reference, 0.005)
    result["triangles"] = mesh.GetNumberOfPolys()
    result["open_or_nonmanifold_edges"] = open_edges
    result["ok"] = result["ok"] and open_edges == 0
    return result


def _verify_3mf(path: str, reference: float) -> dict:
    shapes = Mesher().read(path)
    volume = sum(abs(s.volume) for s in shapes)
    result = _volume_check(volume, reference, 0.005)
    result["objects"] = len(shapes)
    result["ok"] = result["ok"] and len(shapes) == 1
    return result
