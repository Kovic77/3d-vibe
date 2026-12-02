"""Headless shaded previews (iso / front / side / top) with VTK.

Front looks along +Y (sees the XZ plane), side looks along -X (sees the YZ
plane), top looks down -Z. Z is up in every view except top.
"""

from pathlib import Path

import vtk
from build123d import Part, Vector
from PIL import Image, ImageDraw

VIEWS = {
    # name: (camera direction from part centre, view-up)
    "iso": ((1.0, -1.0, 0.8), (0, 0, 1)),
    "front": ((0.0, -1.0, 0.0), (0, 0, 1)),
    "side": ((1.0, 0.0, 0.0), (0, 0, 1)),
    "top": ((0.0, 0.0, 1.0), (0, 1, 0)),
}

PART_COLOR = (0.30, 0.55, 0.85)
EDGE_COLOR = (0.08, 0.10, 0.15)
BACKGROUND = (1.0, 1.0, 1.0)


def _polydata(part: Part, tolerance: float) -> vtk.vtkPolyData:
    vertices, triangles = part.tessellate(tolerance, angular_tolerance=0.2)
    points = vtk.vtkPoints()
    for v in vertices:
        points.InsertNextPoint(v.X, v.Y, v.Z)
    cells = vtk.vtkCellArray()
    for tri in triangles:
        cells.InsertNextCell(3, tri)
    poly = vtk.vtkPolyData()
    poly.SetPoints(points)
    poly.SetPolys(cells)
    normals = vtk.vtkPolyDataNormals()
    normals.SetInputData(poly)
    normals.SetFeatureAngle(30)
    normals.Update()
    return normals.GetOutput()


def _edges_polydata(part: Part, tolerance: float) -> vtk.vtkPolyData:
    """True B-rep edges (not mesh edges), discretised to polylines."""
    points = vtk.vtkPoints()
    lines = vtk.vtkCellArray()
    for edge in part.edges():
        n = max(2, int(edge.length / max(tolerance * 20, 0.2)) + 1)
        n = min(n, 200)
        ids = []
        for i in range(n):
            p = edge.position_at(i / (n - 1))
            ids.append(points.InsertNextPoint(p.X, p.Y, p.Z))
        lines.InsertNextCell(len(ids), ids)
    poly = vtk.vtkPolyData()
    poly.SetPoints(points)
    poly.SetLines(lines)
    return poly


def render_views(
    part: Part,
    out_dir: Path,
    name: str,
    views: tuple[str, ...] = ("iso", "front", "side", "top"),
    size: int = 900,
) -> list[Path]:
    """Render each view to <out_dir>/<name>_<view>.png plus <name>_sheet.png (2x2)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    bb = part.bounding_box()
    diag = max(bb.diagonal, 1e-6)
    tolerance = max(diag / 2000, 0.005)

    surface_mapper = vtk.vtkPolyDataMapper()
    surface_mapper.SetInputData(_polydata(part, tolerance))
    surface_mapper.SetResolveCoincidentTopologyToPolygonOffset()
    surface = vtk.vtkActor()
    surface.SetMapper(surface_mapper)
    surface.GetProperty().SetColor(*PART_COLOR)
    surface.GetProperty().SetSpecular(0.2)

    edge_mapper = vtk.vtkPolyDataMapper()
    edge_mapper.SetInputData(_edges_polydata(part, tolerance))
    edges = vtk.vtkActor()
    edges.SetMapper(edge_mapper)
    edges.GetProperty().SetColor(*EDGE_COLOR)
    edges.GetProperty().SetLineWidth(2.0)

    renderer = vtk.vtkRenderer()
    renderer.AddActor(surface)
    renderer.AddActor(edges)
    renderer.SetBackground(*BACKGROUND)
    renderer.UseFXAAOn()

    window = vtk.vtkRenderWindow()
    window.SetOffScreenRendering(1)
    window.AddRenderer(renderer)
    window.SetSize(size, size)

    centre = bb.center()
    paths = []
    for view in views:
        direction, up = VIEWS[view]
        camera = renderer.GetActiveCamera()
        camera.SetFocalPoint(centre.X, centre.Y, centre.Z)
        camera.SetPosition(
            centre.X + direction[0] * diag * 3,
            centre.Y + direction[1] * diag * 3,
            centre.Z + direction[2] * diag * 3,
        )
        camera.SetViewUp(*up)
        camera.ParallelProjectionOn()
        renderer.ResetCamera()
        camera.SetParallelScale(_fit_scale(bb, direction, up))
        renderer.ResetCameraClippingRange()
        window.Render()

        grab = vtk.vtkWindowToImageFilter()
        grab.SetInput(window)
        grab.ReadFrontBufferOff()
        grab.Update()
        writer = vtk.vtkPNGWriter()
        path = out_dir / f"{name}_{view}.png"
        writer.SetFileName(str(path))
        writer.SetInputConnection(grab.GetOutputPort())
        writer.Write()
        paths.append(path)
    window.Finalize()

    paths.append(_contact_sheet(paths, out_dir / f"{name}_sheet.png", name, bb.size))
    return paths


def _fit_scale(bb, direction, up, margin: float = 1.12) -> float:
    """Parallel scale (half view height) that fits the projected bbox in a square image."""
    view_dir = Vector(*direction).normalized()
    up_vec = (Vector(*up) - view_dir * Vector(*up).dot(view_dir)).normalized()
    right = view_dir.cross(up_vec)
    centre = bb.center()
    half_extent = 0.0
    for x in (bb.min.X, bb.max.X):
        for y in (bb.min.Y, bb.max.Y):
            for z in (bb.min.Z, bb.max.Z):
                offset = Vector(x, y, z) - centre
                half_extent = max(half_extent, abs(offset.dot(up_vec)), abs(offset.dot(right)))
    return max(half_extent, 1e-3) * margin


def _contact_sheet(paths: list[Path], out: Path, name: str, bbox_size) -> Path:
    tiles = [Image.open(p).convert("RGB") for p in paths]
    w, h = tiles[0].size
    cols = 2
    rows = (len(tiles) + 1) // 2
    header = 40
    sheet = Image.new("RGB", (w * cols, h * rows + header), "white")
    draw = ImageDraw.Draw(sheet)
    sx, sy, sz = bbox_size
    draw.text((12, 12), f"{name}   bbox {sx:.2f} x {sy:.2f} x {sz:.2f} mm", fill="black")
    for i, (tile, path) in enumerate(zip(tiles, paths)):
        x, y = (i % cols) * w, (i // cols) * h + header
        sheet.paste(tile, (x, y))
        draw.text((x + 12, y + 8), path.stem.rsplit("_", 1)[-1], fill="black")
    sheet.save(out)
    return out
