"""Publication map rendering for a valid pilot classification (Task 24).

This module is only reachable once ``run_pilot_classification`` has a real
classified raster: it renders the class codes with the frozen legend colours
onto the study-area boundary, with scale bar, north arrow, CRS/resolution,
data period, acquisition provenance and an explicit observed-vs-inferred
note. It refuses to draw a map from a raster that carries no legend class,
so an intermediate layer can never be presented as a classification.

matplotlib is imported lazily (it is not part of the minimal test
environment); the backend is forced to Agg so no display is needed.
"""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from typing import Mapping, Sequence

import numpy as np
import rasterio

from pilot.classification.legend import CLASS_NODATA, CLASS_WITHHELD, LEGEND, EcosystemClass
from pilot.processing.errors import ProcessingError

#: Frozen legend colours (RGB 0-1), fixed for every product of this stage.
CLASS_COLOURS: Mapping[int, tuple[float, float, float]] = {
    1: (0.26, 0.49, 0.83),   # river/stream - blue
    2: (0.10, 0.65, 0.80),   # lake/pond - cyan
    3: (0.45, 0.30, 0.65),   # reservoir - violet
    4: (0.55, 0.74, 0.30),   # marsh - light green
    5: (0.15, 0.42, 0.22),   # swamp - deep green
    6: (0.89, 0.76, 0.36),   # floodplain - sand
    CLASS_WITHHELD: (0.72, 0.72, 0.72),  # evidence withheld - grey
}


def legend_entries(present_codes: Sequence[int]) -> list[tuple[int, str, tuple]]:
    """Legend rows for the class codes actually present in a raster."""
    rows: list[tuple[int, str, tuple]] = []
    for code in sorted(set(int(c) for c in present_codes)):
        if code == CLASS_NODATA:
            continue
        if code == CLASS_WITHHELD:
            rows.append((code, "Evidence withheld", CLASS_COLOURS[CLASS_WITHHELD]))
            continue
        if code not in {int(member) for member in EcosystemClass}:
            raise ProcessingError(f"Class code {code} is not in the frozen legend.")
        rows.append(
            (code, LEGEND[EcosystemClass(code)].name, CLASS_COLOURS[code])
        )
    return rows


def _record(path: Path) -> dict:
    return {
        "path": path.as_posix(),
        "size_bytes": path.stat().st_size,
        "sha256": sha256(path.read_bytes()).hexdigest(),
    }


def _rgb(class_array: np.ndarray) -> np.ndarray:
    """Colourise class codes; nodata becomes white."""
    rgb = np.ones((*class_array.shape, 3), dtype=np.float64)
    codes = np.unique(class_array)
    for code in codes:
        colour = CLASS_COLOURS.get(int(code))
        if colour is None:
            if int(code) == CLASS_NODATA:
                continue
            raise ProcessingError(f"Class code {code} has no frozen legend colour.")
        rgb[class_array == code] = colour
    return rgb


def write_classification_map(
    *,
    class_path: str | Path,
    output_png: str | Path,
    output_pdf: str | Path | None = None,
    aoi_bounds_wgs84: Sequence[float] | None = None,
    title: str = "Freshwater ecosystem classification - pilot cell",
    data_period: str = "2018-01-01 to 2018-03-31 (dry season)",
    acquisition_provenance: str = (
        "Sentinel-1 GRD and Sentinel-2 L2A acquisitions of the approved "
        "window, processed on the frozen 20 m EPSG:6933 lattice"
    ),
    resolution_m: float = 20.0,
    observed_vs_inferred: str = (
        "Class labels are model inferences trained on independent reference "
        "samples; the input observations are the Sentinel-1/Sentinel-2 "
        "acquisitions of the stated period. Water permanence is reported "
        "separately as an attribute."
    ),
    notes: Sequence[str] = (),
) -> dict:
    """Render the classified raster to publication PNG (and optional PDF).

    Raises ``ProcessingError`` when the raster carries no legend class or is
    not a single-band class code raster on a georeferenced grid.
    """
    class_path = Path(class_path)
    output_png = Path(output_png)
    if not class_path.exists():
        raise ProcessingError(f"Classified raster missing: {class_path}")
    with rasterio.open(class_path) as ds:
        if ds.count != 1:
            raise ProcessingError(
                f"{class_path.name} has {ds.count} bands; a class map needs "
                "exactly one."
            )
        data = ds.read(1)
        transform = ds.transform
        crs = ds.crs
        nodata = ds.nodata
    codes = {int(code) for code in np.unique(data)}
    if nodata is not None:
        codes.discard(int(nodata))
    legend_rows = legend_entries(sorted(codes))
    if not any(code >= 1 for code, _, _ in legend_rows):
        raise ProcessingError(
            f"{class_path.name} contains no mapped legend class; refusing to "
            "render an intermediate layer as a classification."
        )

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch, Rectangle

    height, width = data.shape
    left = transform.c
    top = transform.f
    right = left + width * transform.a
    bottom = top + height * transform.e

    fig, ax = plt.subplots(figsize=(9.5, 8.0), dpi=200)
    ax.imshow(
        _rgb(data),
        extent=(left, right, bottom, top),
        origin="upper",
        interpolation="nearest",
    )

    # Study-area boundary (WGS84 bounds projected into the raster CRS).
    if aoi_bounds_wgs84 is not None and len(aoi_bounds_wgs84) == 4:
        from rasterio.warp import transform_bounds

        west, south, east, north = (float(v) for v in aoi_bounds_wgs84)
        boundary = transform_bounds("EPSG:4326", crs, west, south, east, north)
        ax.add_patch(
            Rectangle(
                (boundary[0], boundary[2]),
                boundary[2] - boundary[0],
                boundary[3] - boundary[2],
                fill=False,
                edgecolor="black",
                linewidth=1.1,
                zorder=5,
            )
        )

    # North arrow.
    ax.annotate(
        "N",
        xy=(0.965, 0.90),
        xycoords="axes fraction",
        ha="center",
        va="center",
        fontsize=12,
        fontweight="bold",
        arrowprops=dict(arrowstyle="-|>", color="black", linewidth=1.6),
        annotation_clip=False,
    )

    # Scale bar: a round metric length that fits in ~35% of the map width.
    span_m = abs(right - left)
    target = span_m * 0.35
    magnitude = 10 ** np.floor(np.log10(target))
    for multiple in (1, 2, 5, 10):
        if magnitude * multiple <= target:
            bar_m = magnitude * multiple
            break
    else:
        bar_m = magnitude
    bar_pixels = bar_m / abs(transform.a)
    bar_fraction = bar_pixels / width
    x0, x1 = 0.06, 0.06 + bar_fraction
    ax.plot(
        [x0, x1], [0.075, 0.075],
        transform=ax.transAxes, color="black", linewidth=2.4,
        solid_capstyle="butt", zorder=6,
    )
    ax.text(
        (x0 + x1) / 2, 0.095,
        f"{int(bar_m)} m",
        transform=ax.transAxes, ha="center", va="bottom",
        fontsize=9, zorder=6,
    )

    ax.set_title(title, fontsize=14, fontweight="bold", pad=12)
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_edgecolor("black")

    subtitle = (
        f"CRS {crs.to_string() if crs else 'unknown'} | "
        f"resolution {resolution_m:g} m | data period {data_period}"
    )
    fig.text(0.5, 0.945, subtitle, ha="center", fontsize=9.5)

    ax.legend(
        handles=[
            Patch(facecolor=colour, edgecolor="black", linewidth=0.6, label=label)
            for _, label, colour in legend_rows
        ],
        loc="upper left",
        bbox_to_anchor=(0.0, -0.015),
        ncol=2,
        fontsize=8.5,
        frameon=False,
        title="Legend (inferred classes)",
        title_fontsize=9,
    )

    footnote = [
        f"Acquisition provenance: {acquisition_provenance}.",
        f"Observed vs inferred: {observed_vs_inferred}",
    ]
    footnote.extend(f"Note: {note}" for note in notes)
    fig.text(0.02, 0.012, "\n".join(footnote), ha="left", va="bottom", fontsize=7.2)

    output_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_png, bbox_inches="tight")
    records = {"png": _record(output_png)}
    if output_pdf is not None:
        output_pdf = Path(output_pdf)
        fig.savefig(output_pdf, bbox_inches="tight")
        records["pdf"] = _record(output_pdf)
    plt.close(fig)
    records["legend"] = [
        {"code": code, "label": label, "colour_rgb": list(colour)}
        for code, label, colour in legend_rows
    ]
    return records
