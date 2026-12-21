"""Shared styling, cartographic furniture and GeoJSON helpers for Task 26 maps.

matplotlib is imported lazily so the rest of the repository (and the test
suite under interpreters without matplotlib) can import this module without
side effects. The Agg backend is forced; nothing here opens a window.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

import numpy as np

# --------------------------------------------------------------------------
# Palette
# --------------------------------------------------------------------------

INK = "#1d1d1b"
MUTED = "#5b5b57"
GRID = "#b9b6ae"
FRAME = "#2b2b28"

#: Observed dry-season surface state colours (raster code -> hex). Codes are
#: the frozen Sentinel-1 engineering-class observation codes, never
#: ecosystem classes.
STATE_COLOURS: dict[int, str] = {
    0: "#c8553d",  # unsupported observation (absent from this raster)
    1: "#1f6fb4",  # observed_open_water
    2: "#e6e0cd",  # observed_no_open_water
    255: "#ffffff",  # outside_aoi (absent from this raster)
}
STATE_EDGE_COLOURS: dict[int, str] = {
    0: "#7a2b1c",
    1: "#123f68",
    2: "#8f8a7a",
    255: "#999999",
}

#: Navigation / location-map colours.
LAND_NEIGHBOUR = "#eeebe4"
LAND_NEIGHBOUR_EDGE = "#b9b2a6"
LAND_NIGERIA = "#ffffff"
STATE_EDGE = "#b3ada1"
CROSS_RIVER_FILL = "#f6c48a"
CROSS_RIVER_EDGE = "#8a5520"
NIGERIA_EDGE = "#333333"
RIVER_COLOUR = "#2f7fb5"
LAKE_FILL = "#a9d3e8"
LAKE_EDGE = "#5b9bbd"
AOI_RED = "#c62828"
OBU_ACCENT = "#e08a2e"

EPSG_GRID = "EPSG:6933"
EPSG_GEOGRAPHIC = "EPSG:4326"


class CartographyError(RuntimeError):
    """A map cannot be rendered from the supplied inputs."""


# --------------------------------------------------------------------------
# matplotlib bootstrap and style
# --------------------------------------------------------------------------


def pyplot():
    """Import matplotlib.pyplot with the Agg backend and print-safe defaults."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import patheffects  # noqa: F401  (import check for callers)

    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 9.0,
            "text.color": INK,
            "axes.edgecolor": FRAME,
            "axes.labelcolor": INK,
            "axes.linewidth": 0.8,
            "xtick.color": INK,
            "ytick.color": INK,
            "xtick.direction": "out",
            "ytick.direction": "out",
            "xtick.major.size": 3.0,
            "ytick.major.size": 3.0,
            "xtick.minor.size": 0.0,
            "ytick.minor.size": 0.0,
            "figure.facecolor": "white",
            "savefig.facecolor": "white",
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "axes.unicode_minus": False,
        }
    )
    return plt


def file_record(path: str | Path) -> dict:
    """Digest record for an output file."""
    p = Path(path)
    digest = hashlib.sha256()
    with p.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return {
        "path": p.as_posix(),
        "size_bytes": int(p.stat().st_size),
        "sha256": digest.hexdigest(),
    }


def save_figure(fig: Any, png: str | Path, pdf: str | Path | None, *, dpi: int = 300) -> dict:
    """Save one figure as a high-resolution PNG and a vector PDF layout."""
    png = Path(png)
    png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(png, dpi=dpi, facecolor="white")
    records: dict[str, Any] = {"png": file_record(png), "png_dpi": int(dpi)}
    if pdf is not None:
        pdf = Path(pdf)
        pdf.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(pdf, facecolor="white")
        records["pdf"] = file_record(pdf)
    return records


# --------------------------------------------------------------------------
# Graticule helpers
# --------------------------------------------------------------------------


def format_degree(value: float, axis: str) -> str:
    """Format a longitude/latitude tick label, e.g. ``8.30°E`` or ``6.08°N``."""
    hemisphere = ("E" if value >= 0 else "W") if axis == "x" else ("N" if value >= 0 else "S")
    magnitude = abs(float(value))
    text = f"{magnitude:.2f}".rstrip("0").rstrip(".")
    if "." not in text:
        text += ".0"
    return f"{text}°{hemisphere}"


def _tick_chain(lo: float, hi: float, step: float) -> list[float]:
    start = np.ceil((lo - 1e-12) / step) * step
    ticks: list[float] = []
    value = float(start)
    while value <= hi + 1e-12:
        ticks.append(round(value, 10))
        value += step
    return ticks


def projected_graticule_ticks(
    extent: Sequence[float], *, step_deg: float = 0.02
) -> tuple[list[float], list[float], list[float], list[float]]:
    """Lon/lat tick values and their projected coordinates in the grid CRS.

    ``extent`` follows the ``imshow`` order ``(left, right, bottom, top)``.
    EPSG:6933 is a cylindrical equal-area projection, so meridians and
    parallels are straight lines: a graticule is a set of constant-x and
    constant-y lines. Returns ``(lon_values, lon_x, lat_values, lat_y)``.
    """
    from pyproj import Transformer

    left, right, bottom, top = (float(v) for v in extent)
    if not (right > left and top > bottom):
        raise CartographyError(
            f"Extent must be ordered (left, right, bottom, top); got {tuple(extent)}."
        )
    inverse = Transformer.from_crs(EPSG_GRID, EPSG_GEOGRAPHIC, always_xy=True)
    forward = Transformer.from_crs(EPSG_GEOGRAPHIC, EPSG_GRID, always_xy=True)
    lon_w, lat_s = inverse.transform(left, bottom)
    lon_e, lat_n = inverse.transform(right, top)
    lon_values = _tick_chain(min(lon_w, lon_e), max(lon_w, lon_e), step_deg)
    lat_values = _tick_chain(min(lat_s, lat_n), max(lat_s, lat_n), step_deg)
    lon_x = [float(forward.transform(lon, 0.0)[0]) for lon in lon_values]
    lat_y = [float(forward.transform(0.0, lat)[1]) for lat in lat_values]
    return lon_values, lon_x, lat_values, lat_y


def apply_projected_graticule(
    ax: Any,
    extent: Sequence[float],
    *,
    step_deg: float = 0.02,
    label_bottom: bool = True,
    label_left: bool = True,
    fontsize: float = 7.2,
    grid_kwargs: Mapping[str, Any] | None = None,
) -> dict:
    """Draw a degree graticule on a projected (EPSG:6933) map axes."""
    lon_values, lon_x, lat_values, lat_y = projected_graticule_ticks(
        extent, step_deg=step_deg
    )
    xlim = ax.get_xlim()
    ylim = ax.get_ylim()
    keep_x = [(v, x) for v, x in zip(lon_values, lon_x) if xlim[0] < x < xlim[1]]
    keep_y = [(v, y) for v, y in zip(lat_values, lat_y) if ylim[0] < y < ylim[1]]
    ax.set_xticks([x for _, x in keep_x])
    ax.set_yticks([y for _, y in keep_y])
    ax.set_xticklabels(
        [format_degree(v, "x") for v, _ in keep_x] if label_bottom else [],
        fontsize=fontsize,
    )
    ax.set_yticklabels(
        [format_degree(v, "y") for v, _ in keep_y] if label_left else [],
        fontsize=fontsize,
    )
    style = {
        "color": GRID,
        "linestyle": (0, (1.2, 2.2)),
        "linewidth": 0.55,
        "alpha": 0.95,
        "zorder": 4,
    }
    if grid_kwargs:
        style.update(dict(grid_kwargs))
    ax.grid(True, **style)
    ax.set_axisbelow(False)
    ax.tick_params(axis="both", which="major", labelsize=fontsize, length=2.6, pad=2.2)
    return {
        "lon_ticks": [v for v, _ in keep_x],
        "lat_ticks": [v for v, _ in keep_y],
        "step_deg": step_deg,
        "crs": EPSG_GRID,
    }


def apply_geographic_graticule(
    ax: Any,
    *,
    lon_ticks: Sequence[float],
    lat_ticks: Sequence[float],
    fontsize: float = 7.6,
    grid_kwargs: Mapping[str, Any] | None = None,
) -> dict:
    """Degree graticule on a geographic (EPSG:4326) map axes.

    The grid is drawn above polygon fills (``axisbelow=False``) so meridians
    and parallels stay readable across land and ocean.
    """
    ax.set_xticks(list(lon_ticks))
    ax.set_yticks(list(lat_ticks))
    ax.set_xticklabels([format_degree(v, "x") for v in lon_ticks], fontsize=fontsize)
    ax.set_yticklabels([format_degree(v, "y") for v in lat_ticks], fontsize=fontsize)
    style = {
        "color": "#8f8c84",
        "linestyle": (0, (1.2, 2.2)),
        "linewidth": 0.5,
        "alpha": 0.75,
        "zorder": 4.5,
    }
    if grid_kwargs:
        style.update(dict(grid_kwargs))
    ax.grid(True, **style)
    ax.set_axisbelow(False)
    ax.tick_params(axis="both", which="major", labelsize=fontsize, length=2.8, pad=2.4)
    return {
        "lon_ticks": [float(v) for v in lon_ticks],
        "lat_ticks": [float(v) for v in lat_ticks],
        "crs": EPSG_GEOGRAPHIC,
    }


# --------------------------------------------------------------------------
# Scale bars and north arrows
# --------------------------------------------------------------------------


def nice_length(target: float) -> float:
    """Largest 1/2/5 x 10^n value not exceeding ``target`` (target > 0)."""
    if target <= 0:
        raise ValueError("target must be positive")
    magnitude = 10.0 ** np.floor(np.log10(target))
    best = magnitude
    for multiple in (1.0, 2.0, 5.0):
        if magnitude * multiple <= target * (1.0 + 1e-9):
            best = magnitude * multiple
    return float(best)


def format_km(length_m: float) -> str:
    """Human-readable length label: ``2 km`` or ``500 m``."""
    if length_m >= 1000.0:
        km = length_m / 1000.0
        text = f"{km:.0f}" if abs(km - round(km)) < 1e-9 else f"{km:.1f}"
        return f"{text} km"
    return f"{length_m:.0f} m"


def draw_scale_bar(
    ax: Any,
    length_data: float,
    *,
    label: str,
    x0: float = 0.055,
    y0: float = 0.062,
    bar_height: float = 0.012,
    fontsize: float = 7.8,
    segments: int = 2,
) -> dict:
    """Alternating-segment scale bar drawn in axes-fraction coordinates."""
    from matplotlib.patches import Rectangle

    xlim = ax.get_xlim()
    span = float(xlim[1] - xlim[0])
    if span <= 0 or length_data <= 0:
        raise CartographyError("Scale bar needs positive data span and length.")
    frac = float(length_data) / span
    if frac > 0.6:
        raise CartographyError(
            f"Scale bar of {label} would cover {frac:.0%} of the map width."
        )
    # White backing plate keeps the bar readable over any fill.
    pad_x, pad_y = 0.014, 0.016
    ax.add_patch(
        Rectangle(
            (x0 - pad_x, y0 - pad_y),
            frac + 2 * pad_x,
            bar_height + pad_y + 0.034,
            transform=ax.transAxes,
            facecolor="white",
            edgecolor="#8c8c86",
            linewidth=0.5,
            alpha=0.92,
            zorder=8,
            clip_on=False,
        )
    )
    seg = frac / segments
    for index in range(segments):
        ax.add_patch(
            Rectangle(
                (x0 + index * seg, y0),
                seg,
                bar_height,
                transform=ax.transAxes,
                facecolor=INK if index % 2 == 0 else "white",
                edgecolor=INK,
                linewidth=0.7,
                zorder=9,
                clip_on=False,
            )
        )
    ax.text(
        x0 + frac / 2.0,
        y0 + bar_height + 0.008,
        label,
        transform=ax.transAxes,
        ha="center",
        va="bottom",
        fontsize=fontsize,
        color=INK,
        zorder=10,
        clip_on=False,
    )
    ax.text(
        x0,
        y0 - 0.004,
        "0",
        transform=ax.transAxes,
        ha="center",
        va="top",
        fontsize=fontsize - 1.0,
        color=MUTED,
        zorder=10,
        clip_on=False,
    )
    return {"length_data_units": float(length_data), "label": label, "segments": segments}


def metric_scale_bar(
    ax: Any,
    *,
    target_fraction: float = 0.30,
    x0: float = 0.055,
    y0: float = 0.062,
    fontsize: float = 7.8,
) -> dict:
    """Scale bar for a projected map whose axes units are metres."""
    xlim = ax.get_xlim()
    span_m = float(xlim[1] - xlim[0])
    if span_m <= 0:
        raise CartographyError("Map extent has no width.")
    length_m = nice_length(span_m * target_fraction)
    record = draw_scale_bar(
        ax, length_m, label=format_km(length_m), x0=x0, y0=y0, fontsize=fontsize
    )
    record["kind"] = "projected_metres"
    return record


def _metres_per_degree_lon(latitude: float) -> float:
    from pyproj import Geod

    geod = Geod(ellps="WGS84")
    _, _, distance = geod.inv(0.0, latitude, 1.0, latitude)
    return float(distance)


def geographic_scale_bar(
    ax: Any,
    *,
    latitude: float,
    target_fraction: float = 0.26,
    x0: float = 0.055,
    y0: float = 0.062,
    fontsize: float = 7.8,
) -> dict:
    """Scale bar for a geographic (degree) axes at a reference latitude."""
    xlim = ax.get_xlim()
    span_deg = float(xlim[1] - xlim[0])
    metres_per_deg = _metres_per_degree_lon(latitude)
    span_m = span_deg * metres_per_deg
    if span_m <= 0:
        raise CartographyError("Map extent has no width.")
    length_m = nice_length(span_m * target_fraction)
    length_deg = length_m / metres_per_deg
    record = draw_scale_bar(
        ax, length_deg, label=format_km(length_m), x0=x0, y0=y0, fontsize=fontsize
    )
    record.update(
        {
            "kind": "geographic_geodesic",
            "reference_latitude_deg": float(latitude),
            "metres_per_degree_lon": metres_per_deg,
        }
    )
    return record


def draw_north_arrow(
    ax: Any,
    *,
    x: float = 0.94,
    y: float = 0.935,
    size: float = 0.075,
    fontsize: float = 10.0,
) -> None:
    """North arrow in axes-fraction coordinates with a white backing circle."""
    from matplotlib.patches import Circle

    ax.add_patch(
        Circle(
            (x, y - size * 0.42),
            radius=size * 0.60,
            transform=ax.transAxes,
            facecolor="white",
            edgecolor="#8c8c86",
            linewidth=0.5,
            alpha=0.92,
            zorder=8,
            clip_on=False,
        )
    )
    ax.annotate(
        "N",
        xy=(x, y - size * 0.86),
        xytext=(x, y + size * 0.08),
        xycoords="axes fraction",
        textcoords="axes fraction",
        ha="center",
        va="center",
        fontsize=fontsize,
        fontweight="bold",
        color=INK,
        arrowprops=dict(
            arrowstyle="-|>", color=INK, linewidth=1.5, mutation_scale=11.0, shrinkA=4, shrinkB=3
        ),
        zorder=9,
        annotation_clip=False,
    )


# --------------------------------------------------------------------------
# GeoJSON helpers (no geopandas dependency)
# --------------------------------------------------------------------------


def load_geojson(path: str | Path) -> dict:
    """Load a GeoJSON FeatureCollection from disk."""
    with Path(path).open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if data.get("type") != "FeatureCollection":
        raise CartographyError(f"{path} is not a GeoJSON FeatureCollection.")
    return data


def polygon_rings(geometry: Mapping[str, Any] | None) -> list[list[list[float]]]:
    """Exterior rings of a Polygon / MultiPolygon geometry as coordinate lists."""
    if not geometry:
        return []
    kind = geometry.get("type")
    coords = geometry.get("coordinates") or []
    if kind == "Polygon":
        return [coords[0]] if coords else []
    if kind == "MultiPolygon":
        return [poly[0] for poly in coords if poly]
    return []


def line_parts(geometry: Mapping[str, Any] | None) -> list[list[list[float]]]:
    """Coordinate sequences of a LineString / MultiLineString geometry."""
    if not geometry:
        return []
    kind = geometry.get("type")
    coords = geometry.get("coordinates") or []
    if kind == "LineString":
        return [coords] if coords else []
    if kind == "MultiLineString":
        return [part for part in coords if part]
    return []


def add_geojson_polygons(
    ax: Any,
    collection: Mapping[str, Any],
    *,
    facecolor: str | Callable[[Mapping[str, Any]], str],
    edgecolor: str | Callable[[Mapping[str, Any]], str],
    linewidth: float | Callable[[Mapping[str, Any]], float] = 0.5,
    alpha: float = 1.0,
    zorder: float = 1.0,
    predicate: Callable[[Mapping[str, Any]], bool] | None = None,
    clip_path: Any | None = None,
) -> int:
    """Add GeoJSON polygon exteriors as matplotlib patches; returns count."""
    from matplotlib.patches import Polygon as MplPolygon

    added = 0
    for feature in collection.get("features") or []:
        props = feature.get("properties") or {}
        if predicate is not None and not predicate(props):
            continue
        fc = facecolor(props) if callable(facecolor) else facecolor
        ec = edgecolor(props) if callable(edgecolor) else edgecolor
        lw = linewidth(props) if callable(linewidth) else linewidth
        for ring in polygon_rings(feature.get("geometry")):
            patch = MplPolygon(
                np.asarray(ring, dtype=float),
                closed=True,
                facecolor=fc,
                edgecolor=ec,
                linewidth=lw,
                alpha=alpha,
                zorder=zorder,
                joinstyle="round",
            )
            ax.add_patch(patch)
            if clip_path is not None:
                patch.set_clip_path(clip_path)
            added += 1
    return added


def add_geojson_lines(
    ax: Any,
    collection: Mapping[str, Any],
    *,
    color: str,
    linewidth: float = 0.7,
    alpha: float = 1.0,
    zorder: float = 4.0,
    predicate: Callable[[Mapping[str, Any]], bool] | None = None,
) -> int:
    """Add GeoJSON linework through LineCollection; returns segment count."""
    from matplotlib.collections import LineCollection

    segments = []
    for feature in collection.get("features") or []:
        props = feature.get("properties") or {}
        if predicate is not None and not predicate(props):
            continue
        for part in line_parts(feature.get("geometry")):
            segments.append(np.asarray(part, dtype=float))
    if not segments:
        return 0
    ax.add_collection(
        LineCollection(
            segments, colors=color, linewidths=linewidth, alpha=alpha, zorder=zorder
        )
    )
    return len(segments)


def text_with_halo(ax: Any, x: float, y: float, text: str, **kwargs: Any) -> Any:
    """Place a text label with a thin white halo for legibility over fills."""
    import matplotlib.patheffects as path_effects

    kwargs.setdefault("zorder", 7)
    artist = ax.text(x, y, text, **kwargs)
    artist.set_path_effects(
        [path_effects.withStroke(linewidth=2.4, foreground="white", alpha=0.9)]
    )
    return artist
