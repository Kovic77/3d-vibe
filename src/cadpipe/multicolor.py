"""Multi-colour project 3MF for Anycubic Slicer Next (Orca/Bambu project format).

A model opts in by defining `colour_parts(p) -> {filament_number: Part}` (and optionally
`SLICER_OVERRIDES`). The parts become volumes of ONE object, each assigned to its filament,
and the project embeds settings exported by Anycubic Slicer Next itself
("Anycubic Kobra X 0.4 nozzle" + "0.20mm Standard" + 2x "Anycubic PETG"), so the file opens
ready to print. Lessons from testing with the slicer CLI:
  - Metadata/project_settings.config is mandatory (the slicer crashes without it);
  - per-filament lists must cover every filament, incl. flush_volumes_matrix (n x n);
  - the slicer GUI loads the embedded settings only from its own projects: the "Application"
    metadata must read "BambuStudio-<slicer version>" (what Anycubic Slicer Next writes itself,
    see APPLICATION); anything else is "not supported ... load geometry data only" and the
    print silently uses whatever presets are selected in the GUI.
"""

import json
import uuid
import zipfile
from pathlib import Path

import numpy as np
from build123d import Part

PROFILE = Path(__file__).with_name("profiles") / "kobra_x_0.4_2x_petg.json"
DEFAULT_COLOURS = ["#C9CED6", "#1C1C1C", "#D23C3C", "#2F6FD6"]
# Purge volume (mm3) when switching filament row -> column; going to a light colour needs more.
DEFAULT_FLUSH = 300
# Generator tag of the slicer's own project files (Anycubic Slicer Next is a Bambu Studio fork
# and writes "BambuStudio-2.0.0.3"); the profile was exported by that same slicer version.
APPLICATION = f"BambuStudio-{json.loads(PROFILE.read_text(encoding='utf-8'))['version']}"

CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
 <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
 <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
 <Default Extension="png" ContentType="image/png"/>
</Types>
"""
ROOT_RELS = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
</Relationships>
"""
MESH_PATH = "3D/Objects/object_1.model"
MODEL_RELS = f"""<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Target="/{MESH_PATH}" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
</Relationships>
"""
NS = (
    'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
    'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
    'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" '
    'requiredextensions="p"'
)


def _mesh(part: Part, tolerance: float = 0.01) -> tuple[np.ndarray, np.ndarray]:
    vertices, triangles = part.tessellate(tolerance, 0.1)
    v = np.array([[p.X, p.Y, p.Z] for p in vertices])
    v, inverse = np.unique(np.round(v, 5), axis=0, return_inverse=True)  # weld faces
    return v, inverse.reshape(-1)[np.array(triangles)]


def _mesh_object(object_id: int, v: np.ndarray, t: np.ndarray) -> str:
    verts = "\n".join(f'     <vertex x="{x:.5f}" y="{y:.5f}" z="{z:.5f}"/>' for x, y, z in v)
    tris = "\n".join(f'     <triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in t)
    return (
        f'  <object id="{object_id}" p:UUID="{uuid.uuid4()}" type="model">\n   <mesh>\n'
        f"    <vertices>\n{verts}\n    </vertices>\n    <triangles>\n{tris}\n    </triangles>\n"
        "   </mesh>\n  </object>\n"
    )


def _settings(filaments: int, overrides: dict) -> str:
    settings = json.loads(PROFILE.read_text(encoding="utf-8"))
    for key, value in list(settings.items()):
        per_filament = key.startswith(("filament_", "default_filament"))
        if per_filament and isinstance(value, list) and len(value) == 1:
            settings[key] = value * filaments
    settings["filament_colour"] = DEFAULT_COLOURS[:filaments]
    settings["filament_map"] = ["1"] * filaments  # single nozzle
    settings["flush_volumes_matrix"] = [
        "0" if i == j else str(DEFAULT_FLUSH) for i in range(filaments) for j in range(filaments)
    ]
    settings.update(overrides)
    return json.dumps(settings, indent=4, ensure_ascii=False)


def write_project(
    parts: dict[int, Part], name: str, path: Path, overrides: dict | None = None
) -> dict:
    """Write a one-object, multi-volume project 3MF centred on the Kobra X bed."""
    filaments = max(parts)
    if filaments > len(DEFAULT_COLOURS):
        raise ValueError("too many filaments")
    meshes = {f: _mesh(part) for f, part in parts.items()}
    lo = np.min([v.min(axis=0) for v, _ in meshes.values()], axis=0)
    hi = np.max([v.max(axis=0) for v, _ in meshes.values()], axis=0)
    bed = json.loads(PROFILE.read_text(encoding="utf-8"))["printable_area"]  # ["0x0", "260x0", ...]
    corners = np.array([[float(c) for c in xy.split("x")] for xy in bed])
    bed_centre = (corners.min(axis=0) + corners.max(axis=0)) / 2
    shift = np.array(
        [bed_centre[0] - (lo[0] + hi[0]) / 2, bed_centre[1] - (lo[1] + hi[1]) / 2, -lo[2]]
    )

    volume_ids = {f: i + 1 for i, f in enumerate(sorted(meshes))}
    object_id = len(volume_ids) + 1
    objects_xml = "".join(_mesh_object(volume_ids[f], *meshes[f]) for f in sorted(meshes))
    components = "".join(
        f'    <component p:path="/{MESH_PATH}" objectid="{vid}" p:UUID="{uuid.uuid4()}" '
        'transform="1 0 0 0 1 0 0 0 1 0 0 0" />\n'
        for vid in volume_ids.values()
    )
    transform = f"1 0 0 0 1 0 0 0 1 {shift[0]:.4f} {shift[1]:.4f} {shift[2]:.4f}"
    model = (
        f'<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" {NS}>\n'
        f' <metadata name="Application">{APPLICATION}</metadata>\n'
        ' <metadata name="BambuStudio:3mfVersion">1</metadata>\n'
        f' <metadata name="Title">{name}</metadata>\n <resources>\n'
        f'  <object id="{object_id}" p:UUID="{uuid.uuid4()}" type="model">\n'
        f"   <components>\n{components}   </components>\n  </object>\n </resources>\n"
        f' <build p:UUID="{uuid.uuid4()}">\n'
        f'  <item objectid="{object_id}" p:UUID="{uuid.uuid4()}" transform="{transform}" printable="1" />\n'
        " </build>\n</model>\n"
    )
    mesh_file = (
        f'<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" {NS}>\n'
        ' <metadata name="BambuStudio:3mfVersion">1</metadata>\n'
        f" <resources>\n{objects_xml} </resources>\n <build/>\n</model>\n"
    )
    part_xml = "".join(
        f'    <part id="{vid}" subtype="normal_part">\n'
        f'      <metadata key="name" value="{name} filament {f}"/>\n'
        '      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>\n'
        f'      <metadata key="extruder" value="{f}"/>\n    </part>\n'
        for f, vid in volume_ids.items()
    )
    model_settings = (
        '<?xml version="1.0" encoding="UTF-8"?>\n<config>\n'
        f'  <object id="{object_id}">\n    <metadata key="name" value="{name}"/>\n'
        '    <metadata key="extruder" value="1"/>\n'
        f"{part_xml}  </object>\n"
        '  <plate>\n    <metadata key="plater_id" value="1"/>\n    <model_instance>\n'
        f'      <metadata key="object_id" value="{object_id}"/>\n'
        '      <metadata key="instance_id" value="0"/>\n    </model_instance>\n  </plate>\n'
        "</config>\n"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", CONTENT_TYPES)
        z.writestr("_rels/.rels", ROOT_RELS)
        z.writestr("3D/_rels/3dmodel.model.rels", MODEL_RELS)
        z.writestr("3D/3dmodel.model", model)
        z.writestr(MESH_PATH, mesh_file)
        z.writestr("Metadata/model_settings.config", model_settings)
        z.writestr("Metadata/project_settings.config", _settings(filaments, overrides or {}))
    return {f: round(part.volume, 3) for f, part in parts.items()}
