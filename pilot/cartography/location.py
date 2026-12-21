"""Map C - Nigeria / Cross River State / Africa study-area location map.

The location map uses only pinned Natural Earth v5.1.2 base geometry (public
domain) plus the approved OBU AOI rectangle. It carries no surface-water,
observed-state or classification data: it exists to place the pilot cell in
its national and regional context.
"""

from __future__ import annotations

import hashlib
import json
import textwrap
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np

from pilot.cartography.common import (
    AOI_RED,
    CROSS_RIVER_EDGE,
    CROSS_RIVER_FILL,
    FRAME,
    INK,
    LAKE_EDGE,
    LAKE_FILL,
    LAND_NEIGHBOUR,
    LAND_NEIGHBOUR_EDGE,
    LAND_NIGERIA,
    MUTED,
    NIGERIA_EDGE,
    OBU_ACCENT,
    RIVER_COLOUR,
    STATE_EDGE,
    CartographyError,
    add_geojson_lines,
    add_geojson_polygons,
    apply_geographic_graticule,
    draw_north_arrow,
    geographic_scale_bar,
    load_geojson,
    pyplot,
    save_figure,
    text_with_halo,
)

ASSETS_DIR = Path(__file__).resolve().parent / "assets" / "natural_earth"
PROVENANCE_NAME = "PROVENANCE.json"

#: Pinned extracts used by Map C and the Natural Earth source layer each one
#: is filtered from. Hashes are checked against PROVENANCE.json on every run.
ASSET_FILES: dict[str, dict[str, str]] = {
    "nigeria_admin0_50m.geojson": {
        "role": "Nigeria national outline (admin-0)",
        "source_layer": "ne_50m_admin_0_countries",
    },
    "nigeria_admin1_10m.geojson": {
        "role": "Nigeria states (admin-1), Cross River State highlighted",
        "source_layer": "ne_10m_admin_1_states_provinces",
    },
    "west_africa_admin0_50m.geojson": {
        "role": "Neighbouring countries around Nigeria",
        "source_layer": "ne_50m_admin_0_countries",
    },
    "west_africa_rivers_50m.geojson": {
        "role": "Major rivers (Niger, Benue and neighbours)",
        "source_layer": "ne_50m_rivers_lake_centerlines",
    },
    "west_africa_lakes_50m.geojson": {
        "role": "Lakes and reservoirs (Lake Chad, Kainji Reservoir)",
        "source_layer": "ne_50m_lakes",
    },
    "africa_admin0_50m.geojson": {
        "role": "Africa regional context",
        "source_layer": "ne_50m_admin_0_countries",
    },
}

KICKER = "MAP C  ·  STUDY-AREA LOCATION — OBU PILOT CELL, CROSS RIVER STATE, NIGERIA (LOCATION REFERENCE ONLY)"
TITLE = "Study-area location — Obubra pilot cell (OBU), Cross River State, Nigeria"
SUBTITLE = (
    "Location reference only — no surface-water, observed-state or classification data are shown on this map  ·  "
    "Natural Earth v5.1.2 base geometry  ·  WGS 84 (EPSG:4326)"
)

#: Panel extents as (lon_min, lon_max, lat_min, lat_max) in WGS 84 degrees.
PANELS: dict[str, dict[str, Any]] = {
    "nigeria": {
        "title": "Nigeria — national context and OBU pilot cell location",
        "subtitle": "Natural Earth 1:50m admin-0 countries and 1:10m admin-1 states; Cross River State highlighted",
        "extent": (2.45, 14.95, 3.90, 14.15),
        "lon_ticks": (3.0, 5.0, 7.0, 9.0, 11.0, 13.0),
        "lat_ticks": (4.0, 6.0, 8.0, 10.0, 12.0, 14.0),
        "reference_latitude": 8.5,
        "scale_fraction": 0.24,
        "scale_x0": 0.78,
        "tick_fontsize": 7.8,
        "title_fontsize": 10.4,
    },
    "cross_river": {
        "title": "Cross River State — OBU pilot cell location",
        "subtitle": "Natural Earth 1:10m admin-1 states; Cross River State highlighted; OBU AOI in red",
        "extent": (7.62, 9.74, 4.45, 7.14),
        "lon_ticks": (8.0, 8.5, 9.0, 9.5),
        "lat_ticks": (4.5, 5.0, 5.5, 6.0, 6.5, 7.0),
        "reference_latitude": 5.8,
        "scale_fraction": 0.25,
        "scale_x0": 0.06,
        "tick_fontsize": 7.4,
        "title_fontsize": 10.4,
    },
    "africa": {
        "title": "Africa — regional context",
        "subtitle": "Natural Earth 1:50m admin-0 countries; Nigeria highlighted",
        "extent": (-19.0, 53.0, -36.0, 38.0),
        "lon_ticks": (-20.0, -10.0, 0.0, 10.0, 20.0, 30.0, 40.0, 50.0),
        "lat_ticks": (-30.0, -20.0, -10.0, 0.0, 10.0, 20.0, 30.0),
        "reference_latitude": 5.0,
        "scale_fraction": 0.28,
        "scale_x0": 0.06,
        "tick_fontsize": 6.2,
        "title_fontsize": 9.8,
    },
}

LEGEND_ENTRIES: tuple[dict[str, str], ...] = (
    {"key": "nigeria", "label": "Nigeria (national outline)"},
    {"key": "cross_river", "label": "Cross River State"},
    {"key": "other_states", "label": "Other Nigerian states"},
    {"key": "neighbours", "label": "Neighbouring countries"},
    {"key": "water", "label": "Rivers and lakes"},
    {"key": "obu", "label": "OBU pilot cell (approved AOI)"},
)

NOTES: tuple[str, ...] = (
    "Location reference only — no surface-water, observed-state or classification data are shown here. "
    "The observed 2018 dry-season surface-water map for this cell is Map A (separate sheet).",
    "OBU AOI (red): 8.284757–8.375235°E, 6.034714–6.125283°N — approved bounds of the frozen 20 m EPSG:6933 pilot grid "
    "(251,275 px = 100.510 km²); about 10 km across.",
    "Base geometry: Natural Earth v5.1.2 (public domain), pinned extracts with SHA-256 provenance; boundaries and names "
    "are cartographic reference only, not an authoritative delimitation.",
)


# --------------------------------------------------------------------------
# Pinned asset verification
# --------------------------------------------------------------------------


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_assets(assets_dir: str | Path = ASSETS_DIR) -> dict:
    """Check every pinned Natural Earth extract against PROVENANCE.json."""
    directory = Path(assets_dir)
    provenance_path = directory / PROVENANCE_NAME
    if not provenance_path.is_file():
        raise CartographyError(f"Natural Earth provenance file missing: {provenance_path}")
    provenance = json.loads(provenance_path.read_text(encoding="utf-8"))
    extracts = provenance.get("extracts") or {}
    records: list[dict] = []
    problems: list[str] = []
    for name, spec in ASSET_FILES.items():
        path = directory / name
        if not path.is_file():
            problems.append(f"{name}: missing")
            continue
        pin = extracts.get(name) or {}
        actual = _sha256_file(path)
        if not pin:
            problems.append(f"{name}: not pinned in {PROVENANCE_NAME}")
        elif actual != pin.get("sha256") or path.stat().st_size != pin.get("size_bytes"):
            problems.append(
                f"{name}: sha256/size mismatch (actual {actual}, {path.stat().st_size} B; "
                f"pinned {pin.get('sha256')}, {pin.get('size_bytes')} B)"
            )
        records.append(
            {
                "name": name,
                "path": f"pilot/cartography/assets/natural_earth/{name}",
                "role": spec["role"],
                "source_layer": spec["source_layer"],
                "source_url": (provenance.get("raw_downloads") or {})
                .get(_download_key(spec["source_layer"]), {})
                .get("url"),
                "size_bytes": int(path.stat().st_size),
                "sha256": actual,
                "pinned_in_provenance": bool(pin) and actual == pin.get("sha256"),
            }
        )
    if problems:
        raise CartographyError("Natural Earth asset verification failed: " + "; ".join(problems))
    return {
        "provenance_path": f"pilot/cartography/assets/natural_earth/{PROVENANCE_NAME}",
        "provenance_sha256": _sha256_file(provenance_path),
        "dataset": provenance.get("source"),
        "version": provenance.get("version"),
        "tag": provenance.get("tag"),
        "license": provenance.get("license"),
        "assets": records,
        "all_verified": True,
    }


def _download_key(source_layer: str) -> str:
    mapping = {
        "ne_50m_admin_0_countries": "countries_50m",
        "ne_10m_admin_1_states_provinces": "states_10m",
        "ne_50m_rivers_lake_centerlines": "rivers_50m",
        "ne_50m_lakes": "lakes_50m",
    }
    return mapping.get(source_layer, source_layer)


def load_assets(assets_dir: str | Path = ASSETS_DIR) -> dict[str, dict]:
    """Verify and load every pinned Natural Earth extract."""
    directory = Path(assets_dir)
    verify_assets(directory)
    return {name: load_geojson(directory / name) for name in ASSET_FILES}


# --------------------------------------------------------------------------
# Small layout helpers
# --------------------------------------------------------------------------


def _aspect_for_extent(extent: Sequence[float]) -> float:
    lon_min, lon_max, lat_min, lat_max = (float(v) for v in extent)
    mean_lat = 0.5 * (lat_min + lat_max)
    return float((lon_max - lon_min) * np.cos(np.deg2rad(mean_lat)) / (lat_max - lat_min))


def _setup_geo_axes(ax: Any, extent: Sequence[float]) -> None:
    lon_min, lon_max, lat_min, lat_max = (float(v) for v in extent)
    ax.set_xlim(lon_min, lon_max)
    ax.set_ylim(lat_min, lat_max)
    ax.set_aspect(_aspect_for_extent(extent), adjustable="box")
    for spine in ax.spines.values():
        spine.set_edgecolor(FRAME)
        spine.set_linewidth(0.9)


def _panel_heading(ax: Any, title: str, subtitle: str, *, title_size: float) -> None:
    ax.set_title(title, loc="left", fontsize=title_size, fontweight="bold", pad=13.5, color=INK)
    ax.text(
        0.0, 1.008, subtitle, transform=ax.transAxes, ha="left", va="bottom",
        fontsize=6.9, color=MUTED,
    )


def _obu_bounds(aoi_bounds_wgs84: Sequence[float]) -> tuple[float, float, float, float]:
    west, south, east, north = (float(v) for v in aoi_bounds_wgs84)
    if not (east > west and north > south):
        raise CartographyError(f"Invalid OBU AOI bounds: {tuple(aoi_bounds_wgs84)}")
    return west, south, east, north


def _draw_obu_marker(
    ax: Any,
    bounds: Sequence[float],
    *,
    label_xy: tuple[float, float],
    target_xy: tuple[float, float] | None = None,
    label: str = "OBU pilot cell",
    fontsize: float = 7.8,
    min_size_deg: float = 0.0,
) -> dict:
    """Red AOI rectangle with optional minimum visual size and leader label."""
    from matplotlib.patches import Rectangle

    west, south, east, north = _obu_bounds(bounds)
    cx, cy = 0.5 * (west + east), 0.5 * (south + north)
    half_w = max(0.5 * (east - west), 0.5 * min_size_deg)
    half_h = max(0.5 * (north - south), 0.5 * min_size_deg)
    ax.add_patch(
        Rectangle(
            (cx - half_w, cy - half_h), 2 * half_w, 2 * half_h, fill=False,
            edgecolor=AOI_RED, linewidth=1.35, zorder=7.5, joinstyle="miter",
        )
    )
    target = target_xy if target_xy is not None else (east, north)
    ax.annotate(
        label,
        xy=target,
        xytext=label_xy,
        fontsize=fontsize,
        fontweight="bold",
        color=AOI_RED,
        ha="left",
        va="center",
        zorder=9,
        arrowprops=dict(arrowstyle="-|>", color=AOI_RED, linewidth=1.1, mutation_scale=8.5,
                        shrinkA=2, shrinkB=2),
        annotation_clip=False,
    )
    artist = ax.texts[-1]
    import matplotlib.patheffects as path_effects

    artist.set_path_effects(
        [path_effects.withStroke(linewidth=2.4, foreground="white", alpha=0.95)]
    )
    return {
        "aoi_bounds_wgs84": [west, south, east, north],
        "marker_half_width_deg": half_w,
        "marker_half_height_deg": half_h,
        "minimum_visual_size_deg": float(min_size_deg),
    }


# --------------------------------------------------------------------------
# Legend and notes panel
# --------------------------------------------------------------------------


def _draw_legend_panel(
    fig: Any,
    box: Sequence[float],
    *,
    fig_width_in: float,
    fig_height_in: float,
) -> None:
    from matplotlib.patches import Rectangle

    ax = fig.add_axes(list(box))
    ax.set_xlim(0.0, 1.0)
    ax.set_ylim(0.0, 1.0)
    ax.axis("off")
    width_pt = float(box[2]) * fig_width_in * 72.0
    height_pt = float(box[3]) * fig_height_in * 72.0

    ax.text(0.0, 0.985, "Legend", transform=ax.transAxes, ha="left", va="top",
            fontsize=10.4, fontweight="bold", color=INK)

    columns = (0.0, 0.52)
    rows = (0.85, 0.72, 0.59)
    sw_w, sw_h = 0.042, 0.105
    for index, entry in enumerate(LEGEND_ENTRIES):
        col = columns[index % 2]
        row = rows[index // 2]
        key = entry["key"]
        if key == "nigeria":
            face, edge, lw = LAND_NIGERIA, NIGERIA_EDGE, 1.1
        elif key == "cross_river":
            face, edge, lw = CROSS_RIVER_FILL, CROSS_RIVER_EDGE, 1.0
        elif key == "other_states":
            face, edge, lw = LAND_NIGERIA, STATE_EDGE, 0.6
        elif key == "neighbours":
            face, edge, lw = LAND_NEIGHBOUR, LAND_NEIGHBOUR_EDGE, 0.7
        elif key == "water":
            face, edge, lw = LAKE_FILL, RIVER_COLOUR, 0.9
        else:
            face, edge, lw = "none", AOI_RED, 1.35
        ax.add_patch(
            Rectangle(
                (col, row - sw_h / 2.0), sw_w, sw_h, transform=ax.transAxes,
                facecolor=face, edgecolor=edge, linewidth=lw, zorder=5, clip_on=False,
            )
        )
        if key == "water":
            ax.plot(
                [col, col + sw_w], [row, row], transform=ax.transAxes,
                color=RIVER_COLOUR, linewidth=1.1, zorder=6, clip_on=False,
            )
        ax.text(
            col + sw_w + 0.014, row, entry["label"], transform=ax.transAxes,
            ha="left", va="center", fontsize=8.2, color=INK,
        )

    # Divider then notes.
    y = 0.485
    ax.plot([0.0, 1.0], [y, y], transform=ax.transAxes, color="#c9c6bd", linewidth=0.7,
            zorder=4, clip_on=False)
    y -= 6.0 / height_pt
    ax.text(0.0, y, "Notes and limitations", transform=ax.transAxes, ha="left", va="top",
            fontsize=9.6, fontweight="bold", color=INK)
    y -= 14.0 / height_pt
    size = 7.0
    chars_per_line = max(60, int(width_pt / (size * 0.505)))
    for note in NOTES:
        lines = textwrap.wrap(note, width=chars_per_line, break_long_words=False,
                              break_on_hyphens=False)
        lines[0] = "• " + lines[0]
        lines[1:] = ["   " + line for line in lines[1:]]
        ax.text(0.0, y, "\n".join(lines), transform=ax.transAxes, ha="left", va="top",
                fontsize=size, color=INK, linespacing=1.34, zorder=5)
        y -= (len(lines) * size * 1.34 + 1.5) / height_pt
    if y < -0.02:
        raise RuntimeError("Map C legend/notes panel overflowed its axes; shorten the notes.")


# --------------------------------------------------------------------------
# Main renderer
# --------------------------------------------------------------------------


def write_location_map(
    *,
    aoi_bounds_wgs84: Sequence[float],
    output_png: str | Path,
    output_pdf: str | Path | None = None,
    dpi: int = 300,
    generated_on: str = "2026-12-21",
    assets_dir: str | Path = ASSETS_DIR,
) -> dict:
    """Render Map C (PNG + PDF): Nigeria, Cross River State and Africa panels."""
    plt = pyplot()
    assets_meta = verify_assets(assets_dir)
    assets = load_assets(assets_dir)
    west, south, east, north = _obu_bounds(aoi_bounds_wgs84)
    centre = (0.5 * (west + east), 0.5 * (south + north))

    fig = plt.figure(figsize=(14.0, 10.2))
    fig.text(0.045, 0.978, KICKER, fontsize=8.6, fontweight="bold", color=AOI_RED, va="top")
    fig.text(0.045, 0.954, TITLE, fontsize=17.4, fontweight="bold", color=INK, va="top")
    fig.text(0.045, 0.930, SUBTITLE, fontsize=9.2, color=MUTED, va="top")

    panel_meta: dict[str, dict] = {}

    # ------------------------------------------------------------------
    # Panel 1 - Nigeria national context
    # ------------------------------------------------------------------
    spec = PANELS["nigeria"]
    ax = fig.add_axes([0.045, 0.31, 0.535, 0.55])
    _setup_geo_axes(ax, spec["extent"])

    add_geojson_polygons(
        ax,
        assets["west_africa_admin0_50m.geojson"],
        facecolor=LAND_NEIGHBOUR,
        edgecolor=LAND_NEIGHBOUR_EDGE,
        linewidth=0.55,
        zorder=1.0,
        predicate=lambda p: p.get("ADMIN") != "Nigeria",
    )
    add_geojson_polygons(
        ax,
        assets["nigeria_admin0_50m.geojson"],
        facecolor=LAND_NIGERIA,
        edgecolor=NIGERIA_EDGE,
        linewidth=1.0,
        zorder=2.0,
    )
    add_geojson_polygons(
        ax,
        assets["west_africa_lakes_50m.geojson"],
        facecolor=LAKE_FILL,
        edgecolor=LAKE_EDGE,
        linewidth=0.5,
        zorder=2.2,
    )
    add_geojson_polygons(
        ax,
        assets["nigeria_admin1_10m.geojson"],
        facecolor="none",
        edgecolor=STATE_EDGE,
        linewidth=0.4,
        zorder=2.5,
        predicate=lambda p: p.get("name") != "Cross River",
    )
    add_geojson_polygons(
        ax,
        assets["nigeria_admin1_10m.geojson"],
        facecolor=CROSS_RIVER_FILL,
        edgecolor=CROSS_RIVER_EDGE,
        linewidth=0.95,
        zorder=3.0,
        predicate=lambda p: p.get("name") == "Cross River",
    )
    add_geojson_lines(
        ax,
        assets["west_africa_rivers_50m.geojson"],
        color=RIVER_COLOUR,
        linewidth=0.8,
        alpha=0.9,
        zorder=3.5,
    )
    graticule = apply_geographic_graticule(
        ax, lon_ticks=spec["lon_ticks"], lat_ticks=spec["lat_ticks"],
        fontsize=spec["tick_fontsize"],
    )
    ax.set_xlabel("Longitude (degrees, WGS 84)", fontsize=8.0, labelpad=3)
    ax.set_ylabel("Latitude (degrees, WGS 84)", fontsize=8.0, labelpad=3)

    text_with_halo(ax, 8.3, 9.55, "Nigeria", fontsize=14.0, fontweight="bold", color="#6b675e",
                   ha="center", va="center", alpha=0.9)
    for name, lon, lat, ha in (
        ("Benin", 3.05, 9.1, "center"),
        ("Niger", 6.9, 13.15, "center"),
        ("Chad", 13.75, 12.6, "center"),
        ("Cameroon", 13.15, 6.75, "center"),
    ):
        text_with_halo(ax, lon, lat, name, fontsize=8.0, color="#77736a", ha=ha, va="center",
                       style="italic")
    text_with_halo(ax, 6.3, 4.30, "Gulf of Guinea", fontsize=7.8, color="#4f7f9c",
                   ha="center", va="center", style="italic")

    text_with_halo(ax, 10.55, 5.25, "Cross River State", fontsize=7.9, fontweight="bold",
                   color=CROSS_RIVER_EDGE, ha="left", va="center", zorder=9)
    ax.annotate(
        "", xy=(8.88, 5.72), xytext=(10.5, 5.28), zorder=8,
        arrowprops=dict(arrowstyle="-|>", color=CROSS_RIVER_EDGE, linewidth=1.0,
                        mutation_scale=8.0, shrinkA=1, shrinkB=1),
    )
    obu_meta = _draw_obu_marker(
        ax, (west, south, east, north), label_xy=(9.85, 7.25), target_xy=centre,
        fontsize=8.0, min_size_deg=0.085,
    )
    draw_north_arrow(ax, x=0.94, y=0.935, size=0.075)
    scale_bar = geographic_scale_bar(
        ax, latitude=spec["reference_latitude"], target_fraction=spec["scale_fraction"],
        x0=spec["scale_x0"], y0=0.062, fontsize=7.4,
    )
    _panel_heading(ax, spec["title"], spec["subtitle"], title_size=spec["title_fontsize"])
    panel_meta["nigeria"] = {
        "title": spec["title"],
        "extent_wgs84": list(spec["extent"]),
        "graticule": graticule,
        "scale_bar": scale_bar,
        "north_arrow": True,
        "obu_marker": obu_meta,
    }

    # ------------------------------------------------------------------
    # Panel 2 - Cross River State zoom
    # ------------------------------------------------------------------
    spec = PANELS["cross_river"]
    ax = fig.add_axes([0.60, 0.455, 0.365, 0.405])
    _setup_geo_axes(ax, spec["extent"])

    add_geojson_polygons(
        ax,
        assets["west_africa_admin0_50m.geojson"],
        facecolor=LAND_NEIGHBOUR,
        edgecolor=LAND_NEIGHBOUR_EDGE,
        linewidth=0.6,
        zorder=1.0,
        predicate=lambda p: p.get("ADMIN") != "Nigeria",
    )
    add_geojson_polygons(
        ax,
        assets["nigeria_admin0_50m.geojson"],
        facecolor=LAND_NIGERIA,
        edgecolor=NIGERIA_EDGE,
        linewidth=0.9,
        zorder=2.0,
    )
    add_geojson_polygons(
        ax,
        assets["west_africa_lakes_50m.geojson"],
        facecolor=LAKE_FILL,
        edgecolor=LAKE_EDGE,
        linewidth=0.5,
        zorder=2.2,
    )
    add_geojson_polygons(
        ax,
        assets["nigeria_admin1_10m.geojson"],
        facecolor="none",
        edgecolor=STATE_EDGE,
        linewidth=0.45,
        zorder=2.5,
        predicate=lambda p: p.get("name") != "Cross River",
    )
    add_geojson_polygons(
        ax,
        assets["nigeria_admin1_10m.geojson"],
        facecolor=CROSS_RIVER_FILL,
        edgecolor=CROSS_RIVER_EDGE,
        linewidth=1.05,
        zorder=3.0,
        predicate=lambda p: p.get("name") == "Cross River",
    )
    add_geojson_lines(
        ax,
        assets["west_africa_rivers_50m.geojson"],
        color=RIVER_COLOUR,
        linewidth=0.8,
        alpha=0.9,
        zorder=3.5,
    )
    graticule = apply_geographic_graticule(
        ax, lon_ticks=spec["lon_ticks"], lat_ticks=spec["lat_ticks"],
        fontsize=spec["tick_fontsize"],
    )
    ax.set_xlabel("Longitude (degrees, WGS 84)", fontsize=7.8, labelpad=3)
    ax.set_ylabel("Latitude (degrees, WGS 84)", fontsize=7.8, labelpad=3)

    text_with_halo(ax, 8.78, 5.42, "Cross River State", fontsize=9.4, fontweight="bold",
                   color=CROSS_RIVER_EDGE, ha="center", va="center", zorder=9)
    text_with_halo(ax, 9.43, 5.45, "Cameroon", fontsize=8.0, color="#77736a",
                   ha="center", va="center", style="italic")
    text_with_halo(ax, 9.0, 4.60, "Gulf of Guinea", fontsize=7.2, color="#4f7f9c",
                   ha="center", va="center", style="italic")
    obu_meta = _draw_obu_marker(
        ax, (west, south, east, north), label_xy=(8.50, 6.66), target_xy=centre,
        fontsize=8.4, min_size_deg=0.085,
    )
    # Small locator ring makes the ~10 km cell easy to find at state scale.
    ax.scatter(
        [centre[0]], [centre[1]], s=46, facecolors="none", edgecolors=AOI_RED,
        linewidths=0.9, zorder=7.0,
    )
    draw_north_arrow(ax, x=0.93, y=0.935, size=0.085, fontsize=9.0)
    scale_bar = geographic_scale_bar(
        ax, latitude=spec["reference_latitude"], target_fraction=spec["scale_fraction"],
        x0=spec["scale_x0"], y0=0.062, fontsize=7.2,
    )
    _panel_heading(ax, spec["title"], spec["subtitle"], title_size=spec["title_fontsize"])
    panel_meta["cross_river"] = {
        "title": spec["title"],
        "extent_wgs84": list(spec["extent"]),
        "graticule": graticule,
        "scale_bar": scale_bar,
        "north_arrow": True,
        "obu_marker": obu_meta,
    }

    # ------------------------------------------------------------------
    # Panel 3 - Africa regional context
    # ------------------------------------------------------------------
    spec = PANELS["africa"]
    ax = fig.add_axes([0.60, 0.075, 0.365, 0.285])
    _setup_geo_axes(ax, spec["extent"])

    add_geojson_polygons(
        ax,
        assets["africa_admin0_50m.geojson"],
        facecolor=LAND_NEIGHBOUR,
        edgecolor=LAND_NEIGHBOUR_EDGE,
        linewidth=0.35,
        zorder=1.0,
        predicate=lambda p: p.get("ADMIN") != "Nigeria",
    )
    add_geojson_polygons(
        ax,
        assets["africa_admin0_50m.geojson"],
        facecolor=OBU_ACCENT,
        edgecolor=NIGERIA_EDGE,
        linewidth=0.65,
        zorder=2.0,
        predicate=lambda p: p.get("ADMIN") == "Nigeria",
    )
    graticule = apply_geographic_graticule(
        ax, lon_ticks=spec["lon_ticks"], lat_ticks=spec["lat_ticks"],
        fontsize=spec["tick_fontsize"],
    )
    ax.set_xlabel("Longitude (degrees, WGS 84)", fontsize=6.8, labelpad=2)
    ax.set_ylabel("Latitude (degrees, WGS 84)", fontsize=6.8, labelpad=2)

    text_with_halo(ax, 16.5, 17.5, "Nigeria", fontsize=7.6, fontweight="bold", color=INK,
                   ha="left", va="center", zorder=9)
    ax.annotate(
        "", xy=(10.2, 11.6), xytext=(16.0, 16.8), zorder=8,
        arrowprops=dict(arrowstyle="-|>", color=INK, linewidth=0.8, mutation_scale=7.0,
                        shrinkA=1, shrinkB=1),
    )
    text_with_halo(ax, 20.0, 8.0, "Africa", fontsize=8.6, fontweight="bold", color="#8a857a",
                   ha="center", va="center", alpha=0.85)
    draw_north_arrow(ax, x=0.925, y=0.93, size=0.085, fontsize=8.2)
    scale_bar = geographic_scale_bar(
        ax, latitude=spec["reference_latitude"], target_fraction=spec["scale_fraction"],
        x0=spec["scale_x0"], y0=0.065, fontsize=6.8,
    )
    _panel_heading(ax, spec["title"], spec["subtitle"], title_size=spec["title_fontsize"])
    panel_meta["africa"] = {
        "title": spec["title"],
        "extent_wgs84": list(spec["extent"]),
        "graticule": graticule,
        "scale_bar": scale_bar,
        "north_arrow": True,
    }

    # ------------------------------------------------------------------
    # Legend, notes and footer
    # ------------------------------------------------------------------
    _draw_legend_panel(
        fig, [0.045, 0.04, 0.52, 0.225], fig_width_in=14.0, fig_height_in=10.2
    )

    footer = (
        "Base geometry: Natural Earth v5.1.2 (public domain) — admin-0 countries 1:50m, admin-1 states 1:10m (Nigeria only), "
        "rivers and lakes 1:50m; pinned extracts with SHA-256 provenance in pilot/cartography/assets/natural_earth/PROVENANCE.json. "
        "WGS 84 graticule in decimal degrees; scale bars computed on the WGS 84 ellipsoid at the reference latitude shown. "
        f"Cartography: Task 26 · {generated_on}. Single-cell pilot context map — no national or regional surface-water inference."
    )
    fig.text(
        0.045, 0.014, textwrap.fill(footer, width=290), fontsize=6.9, color=MUTED,
        ha="left", va="bottom", linespacing=1.4,
    )

    output_png = Path(output_png)
    records = save_figure(fig, output_png, output_pdf, dpi=dpi)
    plt.close(fig)

    return {
        "map": "C",
        "title": TITLE,
        "subtitle": SUBTITLE,
        "kicker": KICKER,
        "crs": "EPSG:4326",
        "data_period": None,
        "location_reference_only": True,
        "surface_water_data_shown": False,
        "aoi_bounds_wgs84": [west, south, east, north],
        "panels": panel_meta,
        "legend": list(LEGEND_ENTRIES),
        "notes": list(NOTES),
        "assets": assets_meta,
        "png": records["png"],
        "pdf": records.get("pdf"),
        "png_dpi": records["png_dpi"],
    }
