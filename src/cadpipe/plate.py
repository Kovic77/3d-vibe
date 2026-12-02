"""Single-filament (PETG) print plate: several canonical models laid out on ONE Kobra X bed, as a
project 3MF for Anycubic Slicer Next (same project format and embedded settings as
`multicolor`). Each model becomes its own object (move/rotate them separately in the
slicer), all on filament 1. Models are placed in their modelled print orientation,
side by side along Y with `gap` between bounding boxes, the group centred on the bed.
"""

import json
import uuid
import zipfile
from pathlib import Path

import numpy as np
from build123d import Part

from cadpipe.multicolor import (
    APPLICATION,
    CONTENT_TYPES,
    MESH_PATH,
    MODEL_RELS,
    NS,
    PROFILE,
    ROOT_RELS,
    _mesh,
    _mesh_object,
    _settings,
)

# The embedded profile is the verified 2x PETG project. A plate uses ONE filament, so the
# per-filament lists are cut to one entry: a project with a single PETG filament cannot be
# remapped to a different filament by the slicer's printer sync.
PROFILE_FILAMENTS = 2
# Two-entry lists in the profile that are machine settings, not per-filament.
MACHINE_LISTS = {"machine_max_junction_deviation", "start_end_points"}
FILAMENT_COLOUR = "#C9CED6"


def single_filament_settings(overrides: dict) -> str:
    settings = json.loads(_settings(PROFILE_FILAMENTS, {}))
    for key, value in settings.items():
        if isinstance(value, list) and len(value) == PROFILE_FILAMENTS and key not in MACHINE_LISTS:
            settings[key] = value[:1]
    settings["filament_colour"] = [FILAMENT_COLOUR]
    settings["filament_map"] = ["1"]
    settings["flush_volumes_matrix"] = ["0"]
    settings.update(overrides)
    return json.dumps(settings, indent=4, ensure_ascii=False)


def bed_corners() -> np.ndarray:
    bed = json.loads(PROFILE.read_text(encoding="utf-8"))["printable_area"]  # ["0x0", "260x0", ...]
    return np.array([[float(c) for c in xy.split("x")] for xy in bed])


def layout(sizes: list[np.ndarray], gap: float) -> list[np.ndarray]:
    """Bed-coordinate offsets placing each bbox (min corner at origin) side by side in Y."""
    corners = bed_corners()
    lo, hi = corners.min(axis=0), corners.max(axis=0)
    total_y = sum(s[1] for s in sizes) + gap * (len(sizes) - 1)
    max_x = max(s[0] for s in sizes)
    if total_y > hi[1] - lo[1] or max_x > hi[0] - lo[0]:
        raise ValueError(f"parts do not fit the bed: {max_x:.1f} x {total_y:.1f} mm")
    y = (lo[1] + hi[1]) / 2 - total_y / 2
    offsets = []
    for s in sizes:
        offsets.append(np.array([(lo[0] + hi[0]) / 2 - s[0] / 2, y, 0.0]))
        y += s[1] + gap
    return offsets


def write_plate(
    parts: dict[str, Part], name: str, path: Path, gap: float = 15.0, overrides: dict | None = None
) -> dict:
    meshes = {n: _mesh(p) for n, p in parts.items()}
    names = list(meshes)
    sizes = [meshes[n][0].max(axis=0) - meshes[n][0].min(axis=0) for n in names]
    offsets = layout(sizes, gap)

    mesh_ids = {n: i + 1 for i, n in enumerate(names)}
    object_ids = {n: len(names) + i + 1 for i, n in enumerate(names)}
    objects_xml = "".join(_mesh_object(mesh_ids[n], *meshes[n]) for n in names)
    resources, items, placement = "", "", {}
    for n, offset in zip(names, offsets):
        shift = offset - meshes[n][0].min(axis=0)  # bbox min corner -> offset, bottom on Z=0
        shift[2] = -meshes[n][0].min(axis=0)[2]
        placement[n] = shift
        resources += (
            f'  <object id="{object_ids[n]}" p:UUID="{uuid.uuid4()}" type="model">\n'
            f'   <components>\n    <component p:path="/{MESH_PATH}" objectid="{mesh_ids[n]}" '
            f'p:UUID="{uuid.uuid4()}" transform="1 0 0 0 1 0 0 0 1 0 0 0" />\n'
            "   </components>\n  </object>\n"
        )
        items += (
            f'  <item objectid="{object_ids[n]}" p:UUID="{uuid.uuid4()}" '
            f'transform="1 0 0 0 1 0 0 0 1 {shift[0]:.4f} {shift[1]:.4f} {shift[2]:.4f}" '
            'printable="1" />\n'
        )
    model = (
        f'<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" {NS}>\n'
        f' <metadata name="Application">{APPLICATION}</metadata>\n'
        ' <metadata name="BambuStudio:3mfVersion">1</metadata>\n'
        f' <metadata name="Title">{name}</metadata>\n <resources>\n{resources} </resources>\n'
        f' <build p:UUID="{uuid.uuid4()}">\n{items} </build>\n</model>\n'
    )
    mesh_file = (
        f'<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" {NS}>\n'
        ' <metadata name="BambuStudio:3mfVersion">1</metadata>\n'
        f" <resources>\n{objects_xml} </resources>\n <build/>\n</model>\n"
    )
    objects_cfg = "".join(
        f'  <object id="{object_ids[n]}">\n    <metadata key="name" value="{n}"/>\n'
        '    <metadata key="extruder" value="1"/>\n'
        f'    <part id="{mesh_ids[n]}" subtype="normal_part">\n'
        f'      <metadata key="name" value="{n}"/>\n'
        '      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>\n'
        '      <metadata key="extruder" value="1"/>\n    </part>\n  </object>\n'
        for n in names
    )
    instances = "".join(
        f'    <model_instance>\n      <metadata key="object_id" value="{object_ids[n]}"/>\n'
        '      <metadata key="instance_id" value="0"/>\n    </model_instance>\n'
        for n in names
    )
    model_settings = (
        f'<?xml version="1.0" encoding="UTF-8"?>\n<config>\n{objects_cfg}'
        f'  <plate>\n    <metadata key="plater_id" value="1"/>\n{instances}  </plate>\n</config>\n'
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", CONTENT_TYPES)
        z.writestr("_rels/.rels", ROOT_RELS)
        z.writestr("3D/_rels/3dmodel.model.rels", MODEL_RELS)
        z.writestr("3D/3dmodel.model", model)
        z.writestr(MESH_PATH, mesh_file)
        z.writestr("Metadata/model_settings.config", model_settings)
        z.writestr("Metadata/project_settings.config", single_filament_settings(overrides or {}))
    return {
        n: {
            "volume_mm3": round(parts[n].volume, 1),
            "bed_min": [round(float(v), 2) for v in meshes[n][0].min(axis=0) + placement[n]],
            "bed_max": [round(float(v), 2) for v in meshes[n][0].max(axis=0) + placement[n]],
        }
        for n in names
    }
