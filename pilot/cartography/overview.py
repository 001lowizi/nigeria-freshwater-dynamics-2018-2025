"""Map B - observed surface water plus a supported-feature overview (Task 26).

Every panel is an existing, hash-verified Task 22/24 layer on the same frozen
20 m lattice. Nothing is modelled, classified or inferred: the six panels are
observed state, two Sentinel-2 spectral indices, Sentinel-1 VV backscatter,
elevation from the staged DEM and optical observation support. The figure
states explicitly that it is not a classification and that the Task 24 fit
was refused.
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
    apply_projected_graticule,
    draw_north_arrow,
    metric_scale_bar,
    pyplot,
    save_figure,
)
from pilot.cartography.inputs import DATA_PERIOD, OBSERVED_DESCRIPTIONS

KICKER = "MAP B  ·  SURFACE WATER + SUPPORTING FEATURE OVERVIEW (SUPPORTED DATA ONLY)"
TITLE = "Observed surface water and supporting features — Obubra pilot cell (OBU), Nigeria"
SUBTITLE = (
    "PILOT-OBU-2018-DRY  ·  Task 22 observation-stack layers on the frozen 20 m EPSG:6933 grid  ·  "
    "data period 2018-01-01 to 2018-03-31 (dry season)  ·  not a classification"
)

#: Continuous layers drawn on Map B. ``stretch`` is "robust" (2nd-98th
#: percentile display limits, outliers clipped and reported in the footer) or
#: "full" (exact data minimum and maximum).
CONTINUOUS_LAYERS: tuple[dict[str, Any], ...] = (
    {
        "key": "MNDWI",
        "panel": "(b)",
        "title": "MNDWI — Sentinel-2 median composite",
        "subtitle": "3 dates (2018-01-05, 2018-01-25, 2018-01-30); positive = water-like",
        "band": "MNDWI",
        "units": "dimensionless",
        "source_layer": "S2_features_composite_20m.tif (band 8)",
        "cmap": "RdBu",
        "center": 0.0,
        "stretch": "robust",
        "displayed_as": "diverging (red–blue, 0 centred)",
        "cbar_label": "MNDWI (dimensionless)",
    },
    {
        "key": "NDVI",
        "panel": "(c)",
        "title": "NDVI — Sentinel-2 median composite",
        "subtitle": "3 dates (2018-01-05, 2018-01-25, 2018-01-30); vegetation greenness",
        "band": "NDVI",
        "units": "dimensionless",
        "source_layer": "S2_features_composite_20m.tif (band 9)",
        "cmap": "YlGn",
        "center": None,
        "stretch": "robust",
        "displayed_as": "sequential (yellow–green)",
        "cbar_label": "NDVI (dimensionless)",
    },
    {
        "key": "VV_dB",
        "panel": "(d)",
        "title": "Sentinel-1 VV backscatter",
        "subtitle": "gamma-nought composite (dB); 3 ascending R030 looks; low = smooth/water",
        "band": "VV",
        "units": "dB",
        "source_layer": "S1_gamma0_composite_db.tif (band 1)",
        "cmap": "Greys_r",
        "center": None,
        "stretch": "robust",
        "displayed_as": "sequential (black–white)",
        "cbar_label": "VV gamma-nought (dB)",
    },
    {
        "key": "elevation_m",
        "panel": "(e)",
        "title": "Elevation",
        "subtitle": "Copernicus GLO-30 DEM (2021 release) on the frozen 20 m lattice",
        "band": "elevation_m",
        "units": "m",
        "source_layer": "Copernicus_DSM_COG_10_N06_00_E008_00_DEM_20m_6933_ellipsoidal.tif",
        "cmap": "terrain",
        "center": None,
        "stretch": "full",
        "displayed_as": "sequential (terrain)",
        "cbar_label": "Elevation (m above ellipsoid)",
    },
)

SUPPORT_COLOURS: tuple[str, ...] = ("#fdd9b5", "#f39a55", "#c2511d")
SUPPORT_LABELS: tuple[str, ...] = ("1", "2", "3")


def summarise_layers(
    layers: Mapping[str, np.ndarray], *, in_aoi: np.ndarray
) -> tuple[list[dict], dict[str, dict]]:
    """Summary statistics and display limits for every Map B layer.

    Returns ``(csv_rows, display)`` where ``display`` maps each layer key to
    its ``vmin``/``vmax``/``stretch``/colour-scale details.
    """
    mask = np.asarray(in_aoi, dtype=bool)
    rows: list[dict] = []
    display: dict[str, dict] = {}

    for spec in CONTINUOUS_LAYERS:
        values = np.asarray(layers[spec["key"]], dtype=np.float64)
        sample = values[mask & np.isfinite(values)]
        if sample.size == 0:
            raise ValueError(f"Layer {spec['key']} has no finite values inside the AOI.")
        p02, median, p98 = (float(v) for v in np.percentile(sample, [2.0, 50.0, 98.0]))
        vmin, vmax = float(sample.min()), float(sample.max())
        if spec["stretch"] == "robust":
            lo, hi = p02, p98
        else:
            lo, hi = vmin, vmax
        lo, hi = float(np.floor(lo * 100.0) / 100.0), float(np.ceil(hi * 100.0) / 100.0)
        if spec["center"] is not None:
            lo = min(lo, -abs(lo))
        rows.append(
            {
                "key": spec["key"],
                "band": spec["band"],
                "units": spec["units"],
                "source_layer": spec["source_layer"],
                "displayed_as": spec["displayed_as"],
                "stretch": (
                    "2nd-98th percentile (clipped)" if spec["stretch"] == "robust" else "full min-max"
                ),
                "min": round(vmin, 4),
                "p02": round(p02, 4),
                "median": round(median, 4),
                "p98": round(p98, 4),
                "max": round(vmax, 4),
                "mean": round(float(sample.mean()), 4),
                "valid_pixels": int(sample.size),
                "value_counts": "",
            }
        )
        display[spec["key"]] = {
            "vmin_data": vmin,
            "vmax_data": vmax,
            "p02": p02,
            "p50": median,
            "p98": p98,
            "vmin": lo,
            "vmax": hi,
            "stretch": spec["stretch"],
            "center": spec["center"],
            "clips_low": bool(vmin < lo),
            "clips_high": bool(vmax > hi),
        }

    support = np.asarray(layers["optical_acquisitions"])
    support_sample = support[mask & np.isfinite(support)]
    codes, counts = np.unique(support_sample.astype(np.int64), return_counts=True)
    if not set(int(c) for c in codes) <= {1, 2, 3}:
        raise ValueError(f"Unexpected optical_acquisitions codes: {codes.tolist()}.")
    rows.append(
        {
            "key": "optical_acquisitions",
            "band": "optical_acquisitions",
            "units": "count",
            "source_layer": "observation_support_20m.tif (band 1)",
            "displayed_as": "discrete (1/2/3 acquisitions per pixel)",
            "stretch": "discrete classes (no stretch)",
            "min": float(support_sample.min()),
            "p02": float(np.percentile(support_sample, 2.0)),
            "median": float(np.median(support_sample)),
            "p98": float(np.percentile(support_sample, 98.0)),
            "max": float(support_sample.max()),
            "mean": round(float(support_sample.mean()), 4),
            "valid_pixels": int(support_sample.size),
            "value_counts": "; ".join(f"{int(c)}={int(n)}" for c, n in zip(codes, counts)),
        }
    )
    display["optical_acquisitions"] = {
        "counts": {int(c): int(n) for c, n in zip(codes, counts)},
        "valid_pixels": int(support_sample.size),
    }
    return rows, display


def _panel_heading(ax: Any, title: str, subtitle: str) -> None:
    ax.set_title(title, loc="left", fontsize=9.4, fontweight="bold", pad=13.5, color=INK)
    ax.text(
        0.0, 1.010, subtitle, transform=ax.transAxes, ha="left", va="bottom",
        fontsize=7.1, color=MUTED,
    )


def _finish_axes(ax: Any, *, label_bottom: bool, label_left: bool) -> dict:
    for spine in ax.spines.values():
        spine.set_edgecolor(FRAME)
        spine.set_linewidth(0.8)
    return apply_projected_graticule(
        ax, ax.get_xlim() + ax.get_ylim(), step_deg=0.02, label_bottom=label_bottom,
        label_left=label_left, fontsize=6.2,
    )


def summary_statistics_csv_text(rows: Sequence[Mapping[str, Any]]) -> str:
    """Deterministic CSV text for the Map B layer summary table."""
    import csv
    import io

    fields = [
        "key", "band", "units", "source_layer", "displayed_as", "stretch", "min", "p02",
        "median", "p98", "max", "mean", "valid_pixels", "value_counts",
    ]
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({name: row.get(name) for name in fields})
    return buffer.getvalue()


def write_overview_map(
    *,
    layers: Mapping[str, np.ndarray],
    profile: Mapping[str, Any],
    aoi_bounds_wgs84: Sequence[float],
    statistics: Sequence[Mapping[str, Any]],
    output_png: str | Path,
    output_pdf: str | Path | None = None,
    dpi: int = 300,
    generated_on: str = "2026-12-21",
    summary_rows: Sequence[Mapping[str, Any]] | None = None,
) -> dict:
    """Render Map B (PNG + PDF) from the verified Task 22/24 layers."""
    plt = pyplot()
    from matplotlib.cm import ScalarMappable
    from matplotlib.colors import BoundaryNorm, ListedColormap, TwoSlopeNorm
    from matplotlib.patches import Rectangle

    left, bottom, right, top = (float(v) for v in profile["bounds"])
    extent = (left, right, bottom, top)
    observed = np.asarray(layers["observed_surface_state"])
    in_aoi = observed != 255
    rows = list(summary_rows) if summary_rows is not None else summarise_layers(layers, in_aoi=in_aoi)[0]
    _, display = summarise_layers(layers, in_aoi=in_aoi)

    fig = plt.figure(figsize=(14.8, 12.4))
    fig.text(0.045, 0.972, KICKER, fontsize=9.2, fontweight="bold", color="#1f6fb4", va="top")
    fig.text(0.045, 0.945, TITLE, fontsize=17.0, fontweight="bold", color=INK, va="top")
    fig.text(0.045, 0.917, SUBTITLE, fontsize=9.0, color=MUTED, va="top")

    gs = fig.add_gridspec(
        2, 3, left=0.045, right=0.945, top=0.878, bottom=0.135, wspace=0.25, hspace=0.13
    )
    axes = [fig.add_subplot(gs[r, c]) for r in range(2) for c in range(3)]

    def _base(ax: Any) -> None:
        ax.set_xlim(left, right)
        ax.set_ylim(bottom, top)
        ax.set_aspect("equal", adjustable="box")

    def _graticule(ax: Any, row: int, col: int) -> dict:
        for spine in ax.spines.values():
            spine.set_edgecolor(FRAME)
            spine.set_linewidth(0.8)
        if col == 0:
            ax.set_ylabel("Latitude (WGS 84)", fontsize=7.2, labelpad=2)
        if row == 1:
            ax.set_xlabel("Longitude (WGS 84)", fontsize=7.2, labelpad=2)
        return apply_projected_graticule(
            ax, (left, right, bottom, top), step_deg=0.02,
            label_bottom=(row == 1), label_left=(col == 0), fontsize=6.2,
        )

    def _style_colorbar(cb: Any, label: str) -> None:
        cb.ax.tick_params(labelsize=6.3, length=2.0, pad=1.5)
        cb.set_label(label, fontsize=7.0, labelpad=3)
        cb.outline.set_linewidth(0.5)

    # --- (a) observed dry-season surface water ----------------------------
    ax = axes[0]
    _base(ax)
    codes_present = sorted(int(c) for c in np.unique(observed) if int(c) in (1, 2))
    from matplotlib.colors import to_rgb

    rgb = np.zeros((*observed.shape, 3), dtype=np.float32)
    for code in np.unique(observed):
        rgb[observed == code] = to_rgb(STATE_COLOURS[int(code)])
    ax.imshow(rgb, extent=extent, origin="upper", interpolation="nearest", zorder=1)
    _panel_heading(
        ax,
        "(a) Observed dry-season surface water",
        "Sentinel-1 observed surface state; counts/areas from the Task 24 CSV",
    )
    graticule_a = _graticule(ax, 0, 0)
    ax.add_patch(
        Rectangle((left, bottom), right - left, top - bottom, fill=False,
                  edgecolor=FRAME, linewidth=1.1, zorder=6)
    )
    draw_north_arrow(ax, x=0.925, y=0.93, size=0.085, fontsize=8.5)
    scale_bar = metric_scale_bar(ax, target_fraction=0.30, x0=0.055, y0=0.055, fontsize=6.6)

    # Discrete colourbar keyed to the raster codes: ticks carry the exact labels.
    cmap_obs = ListedColormap([STATE_COLOURS[code] for code in codes_present])
    norm_obs = BoundaryNorm(np.arange(len(codes_present) + 1) - 0.5, cmap_obs.N)
    scalar = ScalarMappable(norm=norm_obs, cmap=cmap_obs)
    scalar.set_array([])
    cb = fig.colorbar(scalar, ax=ax, fraction=0.046, pad=0.03, ticks=list(range(len(codes_present))))
    by_code = {int(row["code"]): row for row in statistics}
    cb.ax.set_yticklabels(
        [
            f"{code} {by_code[code]['label']}\n"
            f"{by_code[code]['area_km2']:.3f} km² ({by_code[code]['fraction_of_layer'] * 100.0:.2f} %)"
            for code in codes_present
        ],
        fontsize=6.2,
    )
    cb.set_label("Observed state (raster code)", fontsize=7.0, labelpad=3)
    cb.outline.set_linewidth(0.5)

    # --- (b)-(e) continuous layers ----------------------------------------
    panel_positions = {"MNDWI": (0, 1), "NDVI": (0, 2), "VV_dB": (1, 0), "elevation_m": (1, 1)}
    graticules: dict[str, dict] = {"observed_surface_state": graticule_a}
    feature_notes: list[str] = []
    for spec in CONTINUOUS_LAYERS:
        row, col = panel_positions[spec["key"]]
        ax = axes[row * 3 + col]
        _base(ax)
        values = np.asarray(layers[spec["key"]], dtype=np.float32)
        values = np.where(in_aoi, values, np.nan)
        info = display[spec["key"]]
        cmap = plt.get_cmap(spec["cmap"]).copy()
        cmap.set_bad(color="#f4f2ec")
        if spec["center"] is not None:
            norm = TwoSlopeNorm(vcenter=float(spec["center"]), vmin=info["vmin"], vmax=info["vmax"])
            extend = "neither"
        else:
            norm = None
            extend = "both" if spec["stretch"] == "robust" else "neither"
        im = ax.imshow(
            values, extent=extent, origin="upper", cmap=cmap, norm=norm,
            vmin=None if norm is not None else info["vmin"],
            vmax=None if norm is not None else info["vmax"],
            interpolation="nearest", zorder=1,
        )
        _panel_heading(ax, f"{spec['panel']} {spec['title']}", spec["subtitle"])
        graticules[spec["key"]] = _graticule(ax, row, col)
        cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.03, extend=extend)
        label = spec["cbar_label"]
        if spec["stretch"] == "robust":
            label += "  ·  2nd–98th pct stretch"
        _style_colorbar(cb, label)
        lo_label = f"clipped below {info['vmin']:.2f} (data min {info['vmin_data']:.3f})"
        hi_label = f"clipped above {info['vmax']:.2f} (data max {info['vmax_data']:.3f})"
        parts = []
        if info["clips_low"]:
            parts.append(lo_label)
        if info["clips_high"]:
            parts.append(hi_label)
        if parts:
            feature_notes.append(f"{spec['key']}: " + "; ".join(parts) + ".")

    # --- (f) optical observation support ----------------------------------
    ax = axes[5]
    _base(ax)
    support = np.asarray(layers["optical_acquisitions"])
    cmap_sup = ListedColormap(list(SUPPORT_COLOURS))
    norm_sup = BoundaryNorm([0.5, 1.5, 2.5, 3.5], cmap_sup.N)
    im = ax.imshow(
        np.where(in_aoi, support, np.nan), extent=extent, origin="upper", cmap=cmap_sup,
        norm=norm_sup, interpolation="nearest", zorder=1,
    )
    _panel_heading(
        ax,
        "(f) Optical observation support",
        "Sentinel-2 acquisitions per pixel; Sentinel-1: 3 looks / 3 bins at every AOI pixel",
    )
    graticules["optical_acquisitions"] = _graticule(ax, 1, 2)
    counts = display["optical_acquisitions"]["counts"]
    cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.03, ticks=[1, 2, 3])
    cb.ax.set_yticklabels(
        [f"{code} acq.\n{counts.get(code, 0):,} px" for code in (1, 2, 3)],
        fontsize=6.2,
    )
    cb.set_label("Optical acquisitions per pixel", fontsize=7.0, labelpad=3)
    cb.outline.set_linewidth(0.5)

    # --- footer -----------------------------------------------------------
    vv = display["VV_dB"]
    footer_blocks = [
        (
            "Layers  Observed surface water (a): frozen Sentinel-1 gamma-nought engineering water class, 3 ascending R030 looks "
            "(2018-01-31, 2018-02-12, 2018-02-24). MNDWI (b) and NDVI (c): Sentinel-2 L2A median composite of 3 dates "
            "(2018-01-05, 2018-01-25, 2018-01-30). VV (d): Sentinel-1 gamma-nought composite. Elevation (e): Copernicus GLO-30 "
            "DEM (2021 release, pilot-only approved deviation) on the frozen lattice. Support (f): observation_support_20m.tif."
        ),
        (
            f"Grid and period  All panels: {profile['width']} × {profile['height']} px, 20 m × 20 m, EPSG:6933; approved OBU AOI "
            f"(251,275 px = 100.510 km²); data period {DATA_PERIOD}. Inputs SHA-256 re-verified against the Task 22 stack and "
            "Task 24 classification manifests; Task 26 cartography, no reprocessing."
        ),
        (
            "Context only — NOT a validated classification  The panels are observed or computed inputs from the Task 22 observation "
            "stack and 14-band feature stack (pilot_feature_stack_20m.tif). The Task 24 supervised fit was refused: no ecosystem "
            "labels, reference samples, accuracy values, water permanence or national results are implied."
        ),
        (
            "Limitations  Single dry-season window. Sentinel-1 co-registration uncertainty up to ±3 px (~60 m) and C-band sub-canopy "
            f"limits apply. MNDWI/NDVI/VV panels show a 2nd–98th percentile stretch and clip outliers "
            f"(MNDWI {display['MNDWI']['vmin_data']:.3f} to {display['MNDWI']['vmax_data']:.3f}; NDVI "
            f"{display['NDVI']['vmin_data']:.3f} to {display['NDVI']['vmax_data']:.3f}; VV {vv['vmin_data']:.2f} to "
            f"{vv['vmax_data']:.2f} dB). Optical support is 3 acquisitions on {counts.get(3, 0):,} px, 2 on {counts.get(2, 0)} px "
            f"and 1 on {counts.get(1, 0)} px; low-support pixels are retained and shown, never filled."
        ),
        (
            f"Cartography: Task 26 · {generated_on}. Data: Copernicus Sentinel-1 / Sentinel-2 (2018) via CDSE; DEM: Copernicus GLO-30. "
            "Coordinates: WGS 84; graticule labels in decimal degrees. Single-cell pilot — no national or regional inference."
        ),
    ]
    wrapped_blocks = [textwrap.fill(block, width=284) for block in footer_blocks]
    fig.text(
        0.045, 0.014, "\n".join(wrapped_blocks), ha="left", va="bottom", fontsize=7.1,
        color=MUTED, linespacing=1.45,
    )

    output_png = Path(output_png)
    records = save_figure(fig, output_png, output_pdf, dpi=dpi)
    plt.close(fig)

    legend = {
        "observed_surface_state": [
            {
                "code": int(row["code"]),
                "label": str(row["label"]),
                "description": OBSERVED_DESCRIPTIONS.get(int(row["code"]), str(row["label"])),
                "colour_hex": STATE_COLOURS[int(row["code"])],
                "present_in_raster": int(row["pixels"]) > 0,
                "pixels": int(row["pixels"]),
                "area_km2": float(row["area_km2"]),
                "fraction_of_layer": float(row["fraction_of_layer"]),
            }
            for row in statistics
        ],
        "optical_acquisitions": [
            {"acquisitions": code, "pixels": counts.get(code, 0), "colour_hex": SUPPORT_COLOURS[code - 1]}
            for code in (1, 2, 3)
        ],
        "continuous": {
            spec["key"]: {
                "vmin_display": display[spec["key"]]["vmin"],
                "vmax_display": display[spec["key"]]["vmax"],
                "vmin_data": display[spec["key"]]["vmin_data"],
                "vmax_data": display[spec["key"]]["vmax_data"],
                "cmap": spec["cmap"],
                "stretch": display[spec["key"]]["stretch"],
            }
            for spec in CONTINUOUS_LAYERS
        },
    }
    return {
        "map": "B",
        "title": TITLE,
        "subtitle": SUBTITLE,
        "kicker": KICKER,
        "data_period": DATA_PERIOD,
        "crs": str(profile["crs"]),
        "extent_projected": [left, bottom, right, top],
        "extent_wgs84": [float(v) for v in aoi_bounds_wgs84],
        "graticule": {"step_deg": 0.02, "crs": "EPSG:6933", "panels": graticules},
        "scale_bar": scale_bar,
        "north_arrow": True,
        "panels": [
            "observed_surface_state", "MNDWI", "NDVI", "VV_dB", "elevation_m", "optical_acquisitions"
        ],
        "legend": legend,
        "feature_summary_rows": rows,
        "feature_clip_notes": feature_notes,
        "notes": footer_blocks,
        **records,
    }
