"""Map A - observed 2018 dry-season surface-water distribution (Task 26).

The map draws the verified ``observed_dry_surface_state_20m.tif`` codes with
the exact frozen labels. It is explicitly labelled as an observed
dry-season surface-water map and never as a six-class ecosystem
classification: the Task 24 fit was refused and no class raster exists.
"""

from __future__ import annotations

import textwrap
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np

from pilot.cartography.common import (
    FRAME,
    INK,
    MUTED,
    STATE_COLOURS,
    STATE_EDGE_COLOURS,
    apply_projected_graticule,
    draw_north_arrow,
    metric_scale_bar,
    pyplot,
    save_figure,
)
from pilot.cartography.inputs import (
    DATA_PERIOD,
    DATA_WINDOW_EXCLUSIVE_END,
    OBSERVED_DESCRIPTIONS,
    STATE_LAYER,
)

TITLE = "Observed dry-season surface water — Obubra pilot cell (OBU), Nigeria"
SUBTITLE = (
    "PILOT-OBU-2018-DRY  ·  Sentinel-1 observed surface state  ·  "
    "data period 2018-01-01 to 2018-03-31 (dry season)  ·  20 m grid, EPSG:6933"
)
KICKER = "MAP A  ·  OBSERVED DRY-SEASON SURFACE WATER (NOT A SIX-CLASS CLASSIFICATION)"


def state_rgb(observed: np.ndarray, colours: Mapping[int, str] = STATE_COLOURS) -> np.ndarray:
    """RGB image for observed-state codes; unknown codes are an error."""
    from matplotlib.colors import to_rgb

    observed = np.asarray(observed)
    rgb = np.zeros((*observed.shape, 3), dtype=np.float32)
    for code in np.unique(observed):
        code_int = int(code)
        if code_int not in colours:
            raise ValueError(f"Observed-state code {code_int} has no map colour.")
        rgb[observed == code] = to_rgb(colours[code_int])
    return rgb


class _TextFlow:
    """Top-down text layout inside an invisible axes used as a side panel."""

    def __init__(
        self,
        ax: Any,
        *,
        fig_width_in: float,
        fig_height_in: float,
        box: Sequence[float],
        top: float = 1.0,
    ) -> None:
        self.ax = ax
        self.y = float(top)
        self.width_pt = float(box[2]) * fig_width_in * 72.0
        self.height_pt = float(box[3]) * fig_height_in * 72.0

    def _advance(self, lines: int, size: float, gap: float) -> None:
        self.y -= (lines * size * 1.34 + gap) / self.height_pt

    def text(
        self,
        value: str,
        *,
        size: float = 8.4,
        weight: str = "normal",
        color: str = INK,
        indent: float = 0.0,
        gap: float = 2.2,
        wrap: bool = True,
        prefix: str = "",
        style: str = "normal",
    ) -> None:
        width_chars = max(24, int((self.width_pt * (1.0 - indent)) / (size * 0.525)))
        if wrap:
            lines = textwrap.wrap(
                value, width=width_chars, break_long_words=False, break_on_hyphens=False
            )
        else:
            lines = [value]
        if not lines:
            return
        if prefix:
            lines[0] = prefix + lines[0]
            lines[1:] = [" " * len(prefix) + line for line in lines[1:]]
        body = "\n".join(lines)
        self.ax.text(
            indent,
            self.y,
            body,
            transform=self.ax.transAxes,
            ha="left",
            va="top",
            fontsize=size,
            fontweight=weight,
            color=color,
            style=style,
            linespacing=1.34,
            zorder=5,
        )
        self._advance(len(lines), size, gap)

    def space(self, points: float) -> None:
        self.y -= points / self.height_pt

    def separator(self, *, gap_before: float = 3.0, gap_after: float = 5.0) -> None:
        self.space(gap_before)
        self.ax.plot(
            [0.0, 1.0],
            [self.y, self.y],
            transform=self.ax.transAxes,
            color="#c9c6bd",
            linewidth=0.7,
            zorder=4,
            clip_on=False,
        )
        self.space(gap_after)


def _legend_entry(flow: _TextFlow, ax: Any, row: Mapping[str, Any], *, dim: bool = False) -> None:
    from matplotlib.patches import Rectangle

    code = int(row["code"])
    label = str(row["label"])
    description = OBSERVED_DESCRIPTIONS.get(code, label)
    pixels = int(row["pixels"])
    area_km2 = float(row["area_km2"])
    fraction = float(row["fraction_of_layer"])
    swatch_w, swatch_h = 0.055, 0.030
    y_top = flow.y
    if dim:
        face = "white"
        edge = "#8c8c86"
        text_colour = MUTED
        body = f"{description} — not present in this raster: 0 px (0.000 km², 0.00 % of AOI)."
    else:
        face = STATE_COLOURS[code]
        edge = STATE_EDGE_COLOURS.get(code, FRAME)
        text_colour = INK
        body = (
            f"{description} — {area_km2:.3f} km² ({fraction * 100.0:.2f} % of the AOI; "
            f"{pixels:,} px)."
        )
    ax.add_patch(
        Rectangle(
            (0.0, y_top - swatch_h + 0.006),
            swatch_w,
            swatch_h,
            transform=ax.transAxes,
            facecolor=face,
            edgecolor=edge,
            linewidth=0.7,
            zorder=6,
            clip_on=False,
        )
    )
    flow.text(
        f"{code}  {label}",
        size=9.4,
        weight="bold",
        color=text_colour,
        indent=0.075,
        gap=0.6,
        wrap=False,
    )
    flow.text(body, size=8.2, color=text_colour, indent=0.075, gap=4.0)


def observed_legend_rows(statistics: Sequence[Mapping[str, Any]]) -> list[dict]:
    """Legend rows that mirror the raster codes and the Task 24 CSV exactly."""
    rows: list[dict] = []
    for row in statistics:
        code = int(row["code"])
        rows.append(
            {
                "code": code,
                "label": str(row["label"]),
                "description": OBSERVED_DESCRIPTIONS.get(code, str(row["label"])),
                "colour_hex": STATE_COLOURS[code],
                "present_in_raster": int(row["pixels"]) > 0,
                "pixels": int(row["pixels"]),
                "area_km2": float(row["area_km2"]),
                "fraction_of_layer": float(row["fraction_of_layer"]),
            }
        )
    return rows


def write_observed_map(
    *,
    observed: np.ndarray,
    profile: Mapping[str, Any],
    statistics: Sequence[Mapping[str, Any]],
    aoi_bounds_wgs84: Sequence[float],
    output_png: str | Path,
    output_pdf: str | Path | None = None,
    dpi: int = 300,
    generated_on: str = "2026-12-21",
) -> dict:
    """Render Map A (PNG + PDF) from the verified observed-state raster."""
    plt = pyplot()
    from matplotlib.patches import Rectangle

    observed = np.asarray(observed)
    if observed.dtype != np.uint8 or observed.ndim != 2:
        raise ValueError("Map A expects the single-band uint8 observed-state array.")
    left, bottom, right, top = (float(v) for v in profile["bounds"])
    extent = (left, right, bottom, top)
    transform = [float(v) for v in profile["transform"]]
    grid = {
        "crs": str(profile["crs"]),
        "width": int(profile["width"]),
        "height": int(profile["height"]),
        "transform": transform,
        "resolution_m": abs(transform[0]),
    }
    rgb = state_rgb(observed)
    west, south, east, north = (float(v) for v in aoi_bounds_wgs84)

    fig = plt.figure(figsize=(12.6, 10.4))
    fig.text(0.058, 0.975, KICKER, fontsize=9.4, fontweight="bold", color="#1f6fb4", va="top")
    fig.text(0.058, 0.946, TITLE, fontsize=18.0, fontweight="bold", color=INK, va="top")
    fig.text(0.058, 0.913, SUBTITLE, fontsize=9.6, color=MUTED, va="top")

    # --- main map ---------------------------------------------------------
    ax = fig.add_axes([0.06, 0.12, 0.44, 0.72])
    ax.imshow(
        rgb,
        extent=extent,
        origin="upper",
        interpolation="nearest",
        zorder=1,
        aspect="equal",
    )
    ax.set_xlim(left, right)
    ax.set_ylim(bottom, top)
    graticule = apply_projected_graticule(ax, extent, step_deg=0.02, fontsize=7.4)

    # AOI boundary: the grid is exactly the approved AOI, drawn as a crisp frame.
    ax.add_patch(
        Rectangle(
            (left, bottom),
            right - left,
            top - bottom,
            fill=False,
            edgecolor=FRAME,
            linewidth=1.25,
            zorder=6,
        )
    )
    for spine in ax.spines.values():
        spine.set_edgecolor(FRAME)
        spine.set_linewidth(0.9)
    ax.set_xlabel("Longitude (degrees, WGS 84 graticule)", fontsize=8.2, labelpad=4)
    ax.set_ylabel("Latitude (degrees, WGS 84 graticule)", fontsize=8.2, labelpad=4)

    draw_north_arrow(ax, x=0.94, y=0.935)
    scale_bar = metric_scale_bar(ax, target_fraction=0.34, x0=0.06, y0=0.065)

    # --- side panel -------------------------------------------------------
    panel_box = [0.548, 0.075, 0.425, 0.735]
    panel = fig.add_axes(panel_box)
    panel.set_xlim(0.0, 1.0)
    panel.set_ylim(0.0, 1.0)
    panel.axis("off")

    flow = _TextFlow(panel, fig_width_in=12.6, fig_height_in=10.4, box=panel_box)
    flow.text(
        "Legend — observed surface state (raster codes)",
        size=10.6,
        weight="bold",
        wrap=False,
        gap=3.5,
    )
    present = [row for row in statistics if int(row["pixels"]) > 0]
    absent = [row for row in statistics if int(row["pixels"]) == 0]
    for row in present:
        _legend_entry(flow, panel, row, dim=False)
    if absent:
        flow.text(
            "Absent from this raster (0 pixels; listed for completeness):",
            size=8.0,
            weight="bold",
            color=MUTED,
            gap=1.4,
        )
        for row in absent:
            _legend_entry(flow, panel, row, dim=True)
    flow.separator(gap_before=2.0, gap_after=6.0)

    flow.text("Map information", size=10.2, weight="bold", wrap=False, gap=3.2)
    info_lines = [
        (
            "Layer",
            f"{STATE_LAYER} — single-band uint8 raster; nodata 255; band name observed_surface_state.",
        ),
        (
            "Grid",
            f"{grid['width']} × {grid['height']} px, 20 m × 20 m; CRS {grid['crs']} "
            "(WGS 84 / NSIDC EASE-Grid 2.0 Global).",
        ),
        ("Projected extent", f"{left:,.0f}–{right:,.0f} m E, {bottom:,.0f}–{top:,.0f} m N."),
        (
            "Geographic extent",
            f"{west:.6f}–{east:.6f}°E, {south:.6f}–{north:.6f}°N (approved OBU AOI; "
            "251,275 px = 100.510 km²; 1 px = 400 m²).",
        ),
        ("Data period", f"{DATA_PERIOD}; window end exclusive {DATA_WINDOW_EXCLUSIVE_END}."),
        (
            "Observed state",
            "Frozen Sentinel-1 gamma-nought engineering water class from 3 ascending R030 "
            "looks (2018-01-31, 2018-02-12, 2018-02-24), half-month median composite.",
        ),
        (
            "Supporting stack",
            "Sentinel-2 L2A dates 2018-01-05, 2018-01-25 and 2018-01-30 plus the Sentinel-1 "
            "composite form the Task 22 observation stack and the 14-band feature stack.",
        ),
        (
            "Provenance",
            "Task 22 stack manifest and Task 24 classification manifest; all inputs SHA-256 "
            "re-verified; Task 26 cartography — no acquisition, no reprocessing.",
        ),
        ("Map date", f"{generated_on}. Data: Copernicus Sentinel-1 / Sentinel-2 (2018) via CDSE."),
    ]
    for key, value in info_lines:
        flow.text(f"{key}: {value}", size=8.3, gap=0.6)
    flow.space(3.0)

    flow.separator(gap_before=1.0, gap_after=6.0)
    flow.text("Notes and limitations", size=10.2, weight="bold", wrap=False, gap=3.2)
    notes = [
        "Observed dry-season surface water only — NOT a six-class ecosystem classification. "
        "No ecosystem labels, reference samples, accuracy assessment or national results are implied.",
        "The Task 24 supervised fit was refused before fitting (no independent reference samples; "
        "one dry-season window cannot evidence the six legend classes): no class raster, "
        "probability raster or accuracy figure exists.",
        "Single dry-season window: standing water is observed; water permanence resolves to "
        "INSUFFICIENT for every pixel.",
        "The frozen Sentinel-1 engineering class is a radar water proxy, not a ground-truthed "
        "shoreline. Co-registration uncertainty up to ±3 px (about 60 m) and C-band sub-canopy "
        "limits apply.",
        "Codes 0 (unsupported_observation) and 255 (outside_aoi) have 0 pixels: every grid pixel "
        "lies inside the approved OBU AOI.",
    ]
    for note in notes:
        flow.text(note, size=8.2, color=INK, indent=0.0, gap=2.4, prefix="• ")
    if flow.y < 0.0:
        raise RuntimeError("Map A side panel overflowed its axes; shorten the notes.")

    # --- footer -----------------------------------------------------------
    footer = (
        "Data: Copernicus Sentinel-1 GRD and Sentinel-2 L2A (2018), processed on the frozen 20 m EPSG:6933 pilot lattice "
        "(Task 22). Observed surface state and area statistics: Task 24 classification stage (fit refused). Cartography: Task 26. "
        "Coordinates: WGS 84; graticule labels in decimal degrees. Single-cell pilot — no national or regional inference."
    )
    fig.text(
        0.058, 0.018, textwrap.fill(footer, width=208), fontsize=7.4, color=MUTED,
        ha="left", va="bottom", linespacing=1.4,
    )

    output_png = Path(output_png)
    records = save_figure(fig, output_png, output_pdf, dpi=dpi)
    plt.close(fig)

    return {
        "map": "A",
        "title": TITLE,
        "subtitle": SUBTITLE,
        "kicker": KICKER,
        "data_period": DATA_PERIOD,
        "crs": grid["crs"],
        "extent_projected": [left, bottom, right, top],
        "extent_wgs84": [west, south, east, north],
        "graticule": graticule,
        "scale_bar": scale_bar,
        "north_arrow": True,
        "legend": observed_legend_rows(statistics),
        "notes": notes,
        **records,
    }
