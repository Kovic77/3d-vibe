"""Slicer settings shared by models' SLICER_OVERRIDES (single-filament project 3MFs).

The embedded project profile (cadpipe/profiles/kobra_x_0.4_2x_petg.json) is PETG. A
model printed in PLA adds `**KOBRA_X_PLA`: the filament settings of Anycubic Slicer Next's
system preset "Anycubic PLA @Anycubic Kobra X 0.4 nozzle" (version 1.3.2609.02) that
differ from that profile, as one-entry lists (one filament).

Sandbox note: plain data only, importable inside the build123d-mcp `execute()` sandbox.
"""

KOBRA_X_PLA = {
    "filament_settings_id": ["Anycubic PLA @Anycubic Kobra X 0.4 nozzle"],
    "filament_type": ["PLA"],
    "filament_density": ["1.24"],
    "filament_max_volumetric_speed": ["13"],
    "filament_retraction_length": ["1.3"],
    "filament_wipe_distance": ["2"],
    "pressure_advance": ["0.036"],
    "nozzle_temperature": ["205"],
    "nozzle_temperature_BRASS": ["220"],
    "nozzle_temperature_HS": ["205"],
    "nozzle_temperature_initial_layer": ["215"],
    "nozzle_temperature_initial_layer_BRASS": ["220"],
    "nozzle_temperature_initial_layer_HS": ["220"],
    "nozzle_temperature_range_low": ["190"],
    "nozzle_temperature_range_high": ["230"],
    "temperature_vitrification": ["54"],
    "hot_plate_temp": ["60"],
    "hot_plate_temp_initial_layer": ["60"],
    "textured_plate_temp": ["60"],
    "textured_plate_temp_initial_layer": ["60"],
    "cool_plate_temp": ["35"],
    "cool_plate_temp_initial_layer": ["35"],
    "close_fan_the_first_x_layers": ["1"],
    "fan_cooling_layer_time": ["100"],
    "fan_cooling_layer_time_BRASS": ["80"],
    "fan_cooling_layer_time_HS": ["80"],
    "fan_max_speed": ["100"],
    "fan_max_speed_BRASS": ["90"],
    "fan_max_speed_HS": ["100"],
    "fan_min_speed": ["80"],
    "fan_min_speed_BRASS": ["60"],
    "fan_min_speed_HS": ["60"],
    "overhang_fan_speed": ["100"],
    "slow_down_layer_time": ["8"],
}


def nozzle_temperatures(temperature: int, initial_layer: int) -> dict:
    """All nozzle temperature keys (the slicer reads the nozzle-type ones: Kobra X hardened
    steel = _HS, so set them all)."""
    return {
        f"nozzle_temperature{layer}{nozzle}": [str(t)]
        for layer, t in (("", temperature), ("_initial_layer", initial_layer))
        for nozzle in ("", "_BRASS", "_HS")
    }


def pla_functional(colour: str, wall_loops: int = 4, infill: str = "20%") -> dict:
    """Kobra X PLA settings for functional parts. Arachne lays exactly `wall_loops` lines, so
    walls up to FDM.wall_for_lines(wall_loops) are pure perimeters (snap beams, posts,
    thin walls) with no gap fill. Gyroid infill: the nozzle never crosses lines laid in the
    same layer. Give every model that shares a plate (one filament) the same dict."""
    return {
        **KOBRA_X_PLA,
        "wall_loops": str(wall_loops),
        "wall_generator": "arachne",
        "sparse_infill_density": infill,
        "sparse_infill_pattern": "gyroid",
        "filament_colour": [colour],
    }


def per_filament(settings: dict, filaments: int) -> dict:
    """Repeat one-entry per-filament lists (e.g. KOBRA_X_PLA) for a multi-colour project:
    the slicer needs one entry per filament."""
    return {
        k: v * filaments if isinstance(v, list) and len(v) == 1 else v for k, v in settings.items()
    }


# Speeds of Anycubic Slicer Next's system preset "0.20mm High Quality @Anycubic Kobra X 0.4
# nozzle" (version 1.3.2512.05) that differ from the embedded 0.20mm Standard profile: slow
# outer walls give crisp edges and lettering. Top surface slower still (150 in the preset).
KOBRA_X_HIGH_QUALITY = {
    "outer_wall_speed": "60",
    "inner_wall_speed": "150",
    "gap_infill_speed": "50",
    "internal_solid_infill_speed": "200",
    "top_surface_speed": "100",
    "default_acceleration": "4000",
}

# Ironing for the smoothest flat tops in PLA: 0.1 mm spacing at 15 mm/s (Anycubic's own
# fine presets, e.g. "0.08mm Standard @Anycubic Kobra 3", "0.12mm High Quality @Kobra X"),
# 15 % flow for 0.2 mm layers (8 % in the 0.12 mm preset), and an inset of half a line so
# the ironing pass never runs over an edge and smears it (keeps raised lettering crisp).
IRONING_FINE = {
    "ironing_type": "top",
    "ironing_flow": "15%",
    "ironing_spacing": "0.1",
    "ironing_speed": "15",
    "ironing_inset": "0.2",
}
