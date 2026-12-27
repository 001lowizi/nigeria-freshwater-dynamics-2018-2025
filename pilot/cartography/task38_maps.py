"""Publication sheets for the OBU diagnostics, public context and coverage audit.

Use the processing state for every measured quantity. The map panels share
pixel extents and north-up orientation. Legends sit outside the mapped area,
including on the point map where overprinting could hide candidate sites.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

import numpy as np

from pilot.acquisition.task38_sources import GDW_ATTRIBUTION, WORLDCOVER_ATTRIBUTION
from pilot.cartography.common import (
    apply_geographic_graticule, apply_projected_graticule, pyplot, save_figure,
)
from pilot.processing import task38_core as core

INK = "#163448"
TEAL = "#006e73"
MUTED = "#466171"
RULE = "#c6d4d8"
RIVER = "#18588c"
RED = "#ad3826"
GLWD = {0: "#fcfbf5", 4: "#9dcfee", 12: "#488271", 14: "#93b766", 26: "#385035", 33: "#efdeb3"}
WC = {10: "#528667", 20: "#b6af65", 30: "#cfdda3", 40: "#f0c260", 50: "#b85b51",
      60: "#ada89a", 80: "#236797", 90: "#926da6"}
STATES = {0: core.SUPPORT_COLOURS[13], 1: core.SUPPORT_COLOURS[11], 2: core.SUPPORT_COLOURS[12],
          3: core.SUPPORT_COLOURS[10], 255: "#ffffff"}
TARGETS = {
    1: ("o", "#114992", "Rivers and streams"),
    2: ("s", "#007c79", "Natural lakes and ponds"),
    3: ("^", "#b7381a", "Reservoirs and artificial impoundments"),
    4: ("v", "#487022", "Freshwater marshes"),
    5: ("D", "#744590", "Swamps and vegetated wetlands"),
    6: ("P", "#ac6100", "Seasonally inundated floodplains"),
}
HIGHLIGHT = {"Cross River": "#f6c594", "Ebonyi": "#b1d6b8"}
SOURCES = "HydroATLAS v1.0 (HydroSHEDS / HDX)   ·   GLWD v2 (Lehner et al., 2025)   ·   " + GDW_ATTRIBUTION


def _text(ax: Any, x: float, y: float, s: str, *, size: float = 9.0, color: str = INK,
          bold: bool = False, align: str = "left", **kwargs: Any) -> None:
    ax.text(x, y, s, transform=ax.transAxes, ha=align, va="center", fontsize=size,
            fontweight="bold" if bold else "normal", color=color, linespacing=1.36,
            clip_on=False, zorder=12, **kwargs)


def _line(ax: Any, x: float, x2: float, y: float, color: str = RULE, width: float = 0.8,
          style: str = "-") -> None:
    ax.plot([x, x2], [y, y], color=color, lw=width, ls=style, transform=ax.transAxes,
            solid_capstyle="butt", zorder=11, clip_on=False)


def _mark(ax: Any, x: float, y: float, color: str, marker: str = "s", *, size: float = 8) -> None:
    ax.plot([x], [y], marker=marker, ms=size, mec=INK, mew=0.45, mfc=color,
            transform=ax.transAxes, zorder=12, clip_on=False)


def _sheet(letter: str, section: str, title: str, subtitle: str, footer: str, source: str) -> Any:
    from matplotlib.lines import Line2D

    fig = pyplot().figure(figsize=(16, 10))
    fig.text(.043, .956, f"NIGERIA    /    INLAND FRESHWATER     •     {section.upper()}",
             size=9.4, weight="bold", color=TEAL)
    fig.text(.962, .956, f"TASK 38     /     MAP {letter}", size=9.4, weight="bold", color=TEAL, ha="right")
    fig.text(.042, .907, title, size=21, weight="bold", color=INK)
    fig.text(.043, .874, subtitle, size=10.6, color=MUTED)
    for y in (.85, .073):
        fig.add_artist(Line2D([.043, .962], [y, y], transform=fig.transFigure, lw=1.0, color=RULE))
    fig.text(.043, .046, footer, size=8.9, weight="bold", color=INK)
    fig.text(.043, .022, source, size=8.0, color=MUTED)
    return fig


def _panel(fig: Any, left: float, *, bottom: float = .101, height: float = .706) -> Any:
    ax = fig.add_axes([left, bottom, .962 - left, height])
    ax.set_axis_off()
    return ax


def _north(ax: Any) -> None:
    ax.annotate("", xy=(.993, 1.066), xytext=(.993, 1.014), xycoords="axes fraction",
                arrowprops={"arrowstyle": "-|>", "color": INK, "lw": 1.45, "mutation_scale": 12},
                annotation_clip=False)
    _text(ax, .963, 1.037, "N", size=8.8, bold=True, align="right")


def _scale(ax: Any, fraction: float, label: str, note: str) -> None:
    y = -.079
    _line(ax, 0, fraction, y, INK, 4)
    _line(ax, fraction / 2, fraction, y, "#b3c4ca", 4)
    _text(ax, fraction + .018, y, label, size=8.3, bold=True)
    _text(ax, 1, y, note, size=8.2, color=MUTED, align="right")


def _obu_axes(fig: Any, left: float, title: str, note: str) -> Any:
    from pyproj import Proj

    w, s, e, n = core.GRID_BOUNDS
    height = .633
    width = height * (e - w) / (n - s) * 10 / 16
    ax = fig.add_axes([left, .147, width, height], aspect="equal")
    ax.set(xlim=(w, e), ylim=(s, n))
    apply_projected_graticule(ax, (w, e, s, n), fontsize=8, grid_kwargs={"alpha": .65, "color": "#7d9195"})
    _text(ax, 0, 1.039, title, size=11.5, bold=True)
    _north(ax)
    # Equal-area grid metres are not ground metres. Correct the east-west
    # bar using projection scale at the pilot's central parallel.
    west, south, east, north = core.AOI_BOUNDS_WGS84
    scale = Proj(core.GRID_CRS).get_factors((west + east) / 2, (south + north) / 2).parallel_scale
    _scale(ax, 2000 * scale / (e - w), "2 km", note)
    return ax


def _image(ax: Any, array: np.ndarray, palette: Mapping[int, str]) -> None:
    from matplotlib.colors import to_rgba

    rgba = np.empty((*array.shape, 4), np.uint8)
    for value in np.unique(array):
        rgba[array == value] = np.rint(np.array(to_rgba(palette[int(value)])) * 255)
    w, s, e, n = core.GRID_BOUNDS
    ax.imshow(rgba, extent=(w, e, s, n), origin="upper", interpolation="none", zorder=1)


def _rivers(ax: Any, state: Mapping[str, Any], *, light: bool = False) -> None:
    state["basins_obu"].boundary.plot(ax=ax, linewidth=.85, linestyle="--", color="#766a54", zorder=3)
    river = state["river_obu"]
    widths = .39 + .21 * river["ORD_STRA"].clip(upper=7)
    river.plot(ax=ax, linewidth=widths, color=RIVER, alpha=.66 if light else .93, zorder=4)


def _observations(state: Mapping[str, Any]) -> Any:
    obs, support = state["observed"], state["support"]
    c = obs.counts
    dry, wet = c["dry_water_observed"], c["wet_water_observed"]
    near = support.counts["near_threshold_ambiguous"]
    total = c["grid_pixels"]
    fig = _sheet(
        "A", "Obubra   /   2018", "Water signatures in two observation windows",
        "Sentinel-1 VV γ⁰ below −17 dB   •   Dry: Jan–Mar 2018, 3 looks   /   Wet: Jul–Oct 2018, 10 looks   •   Obubra pilot cell, Cross River and Ebonyi",
        "These two windows cannot establish flooding, permanence or hydroperiod. The dry and wet radar terrain-correction chains differ.",
        f"Contains modified Copernicus Sentinel data (2018).   •   Task 22 and 27 composites   /   Task 37 fixed rule   •   EPSG:6933   /   20 m   /   {total:,} cells   •   Horizontal scales at 6.08°N.",
    )
    left = _obu_axes(fig, .052, "01    Observed state", "VV < −17 dB in each window")
    right = _obu_axes(fig, .396, "02    Threshold sensitivity", "Amber: within ±1 dB in either window")
    _image(left, obs.state_code, STATES)
    _image(right, support.support_code, core.SUPPORT_COLOURS)
    ax = _panel(fig, .726)
    for x, name, number in [(0, "DRY WINDOW", dry), (.54, "WET WINDOW", wet)]:
        _text(ax, x, .983, name, size=8.7, color=TEAL, bold=True)
        _text(ax, x, .922, f"{number:,}", size=18, bold=True)
        _text(ax, x, .875, f"{number * .0004:.3f} km²", color=MUTED)
    _text(ax, 0, .81, f"Wet − dry:  {wet - dry:+,} cells   ({(wet - dry) / dry:+.2%})", size=10.1, bold=True)
    _line(ax, 0, 1, .77)
    for x, title in [(0, "Water signature"), (.72, "Observed"), (1, "Clear")]:
        _text(ax, x, .721, title, bold=True, size=9.2, align="right" if x else "left")
    states = [(3, 10, "Both windows"), (1, 11, "Dry only"), (2, 12, "Wet only"), (0, 13, "Neither")]
    for i, (code, clear, label) in enumerate(states):
        y = .665 - .051 * i
        _mark(ax, .019, y, STATES[code])
        _text(ax, .072, y, label)
        for x, value in [(.72, c[core.OBSERVED_STATE_NAMES[code]]), (1, support.counts[core.SUPPORT_NAMES[clear]])]:
            _text(ax, x, y, f"{value:,}", align="right")
    _mark(ax, .019, .449, core.SUPPORT_COLOURS[5])
    _text(ax, .072, .449, "Near threshold", bold=True)
    _text(ax, 1, .449, f"{near:,}  ({near / total:.2%})", align="right", bold=True)
    _text(ax, 0, .381, f"Clear: both values outside [−18, −16] dB.\nInsufficient in either window: {c['insufficient']:,} cells.", color=MUTED, size=8.8)
    _line(ax, 0, 1, .33)
    _text(ax, 0, .287, "Near-threshold share of each state", size=10, bold=True)
    for i, (code, _, label) in enumerate(states):
        y = .235 - .049 * i
        ratio = support.crosstab[code].get(5, 0) / c[core.OBSERVED_STATE_NAMES[code]]
        _text(ax, 0, y, label, size=8.7)
        _line(ax, .41, .81, y, "#e7eceb", 6.2)
        _line(ax, .41, .41 + .40 * ratio, y, "#db8b0a", 6.2)
        _text(ax, 1, y, f"{ratio:.1%}", size=8.7, align="right")
    _text(ax, 0, .015, "Sensitivity to the rule is not an error rate.", color=RED, size=8.9, bold=True)
    return fig


def _context(state: Mapping[str, Any]) -> Any:
    glwd, wc = state["glwd"]["main_class"], state["worldcover"]
    river = state["river_obu"]
    fig = _sheet(
        "B", "Obubra   /   public context", "Hydrography, wetland context and land cover",
        "Obubra pilot cell   •   Static wetland typology and mapped reaches compared with 2021 land cover   •   Both grids aligned to EPSG:6933 at 20 m",
        "GLWD reports the largest wetland fraction, even in mostly dry cells. Its rice footprint is not paddy area. Sentinel-derived WorldCover cannot independently validate Sentinel observations.",
        "HydroATLAS v1.0 (HDX)   ·   GLWD v2 (Lehner et al.)   ·   GDW v1.0   ·   " + WORLDCOVER_ATTRIBUTION + "   ·   Scales at 6.08°N.",
    )
    left = _obu_axes(fig, .052, "01    GLWD v2 and HydroATLAS", "15″ wetland grid  /  nearest neighbour")
    right = _obu_axes(fig, .396, "02    ESA WorldCover 2021", "N06E006  /  10 m aggregated by mode")
    _image(left, glwd, GLWD)
    _rivers(left, state)
    _image(right, wc, WC)
    ax = _panel(fig, .726)
    _text(ax, 0, .986, "River and basin network", size=11, bold=True)
    _line(ax, 0, .084, .936, RIVER, 1.8)
    _text(ax, .115, .936, f"{len(river)} reaches   /   {river['len_in_aoi_utm32n_m'].sum() / 1000:.2f} km in UTM 32N", size=9.1)
    _line(ax, 0, .084, .892, "#766a54", 1.25, "--")
    _text(ax, .115, .892, f"{len(state['basins_obu'])} level-12 sub-basins", size=9.1)
    _text(ax, 0, .828, f"AOI intersections: {len(state['lake_obu'])} lake polygons, {len(state['barriers_obu'])} mapped\nbarriers and {len(state['reservoirs_obu'])} reservoir polygons.", color=MUTED)
    _line(ax, 0, 1, .777)
    glwd_labels = {0: "Dryland", 4: "Large river", 12: "Riverine forest / seasonal flood",
                   14: "Riverine forest / saturation", 26: "Tropical forested peatland", 33: "Rice paddies"}
    for top, name, data, labels, palette in [
        (.734, "GLWD main code  ·  c. 1984–2020", glwd, glwd_labels, GLWD),
        (.394, "WorldCover class  ·  2021", wc, core.WORLDCOVER_NAMES, WC),
    ]:
        _text(ax, 0, top, name, size=9.6, bold=True)
        _text(ax, 1, top, "% grid", size=8.0, align="right", color=MUTED, bold=True)
        counts = sorted(zip(*np.unique(data, return_counts=True)), key=lambda pair: -pair[1])
        for i, (code, count) in enumerate(counts):
            y = top - .052 - .041 * i
            _mark(ax, .018, y, palette[code])
            _text(ax, .073, y, f"{code:02d}   {labels[code]}", size=8.6)
            _text(ax, 1, y, f"{100 * count / data.size:.2f}", size=8.7, align="right")
    _line(ax, 0, 1, .442)
    _text(ax, 0, .002, "The two sources differ in date, scale and legend.", size=8.5, color=RED, bold=True)
    return fig


def _candidates(state: Mapping[str, Any]) -> Any:
    rows = state["enriched_rows"]
    pts = state["candidates_gdf"]
    n_match = sum(r["t38_ind_target_context_support"] for r in rows)
    n_verified = sum(r["t38_verified_label"] for r in rows)
    fig = _sheet(
        "C", "Obubra   /   evidence review", "Which candidate sites have matching public context?",
        f"Obubra pilot cell   •   {len(rows)} Task 37 candidate centres   /   {n_match} target-specific matches for review   /   {n_verified} independently verified labels   •   Symbols show sampling targets only.",
        "A filled symbol directs human review. A hollow symbol does not rule out an ecosystem. A mapped line cannot establish banks, origin, vegetation structure or 2018 inundation.",
        SOURCES + "   •   EPSG:6933   /   20 m grid   •   Scale at 6.08°N.",
    )
    ax = _obu_axes(fig, .056, "Candidate centres", "Reaches in blue  /  basin edges dashed")
    riverine = np.isin(state["glwd"]["main_class"], list(core.RIVER_CLASSES | core.RIVERINE_FLOODPLAIN_CLASSES))
    _image(ax, riverine, {0: "#f9f8f3", 1: "#c9e3f1"})
    _rivers(ax, state, light=True)
    for code, (marker, color, _) in TARGETS.items():
        group = pts[pts["candidate_target_class"].astype(int) == code]
        for hit in (False, True):
            sites = group[group["t38_ind_target_context_support"].astype(bool) == hit]
            ax.scatter(sites.geometry.x, sites.geometry.y, marker=marker, s=54 if hit else 32,
                       facecolor=color if hit else "white", edgecolor=INK if hit else color,
                       linewidth=.95 if hit else 1.3, clip_on=False, zorder=7 if hit else 6)
    panel = _panel(fig, .409)
    _text(panel, 0, .986, "Target stratum", size=11.5, bold=True)
    for x, title in [(.635, "Sites"), (.752, "Filled"), (.869, "Hollow"), (1, "Verified")]:
        _text(panel, x, .986, title, size=9.4, bold=True, align="right")
    _line(panel, 0, 1, .949)
    for i, (code, (marker, color, name)) in enumerate(TARGETS.items()):
        y = .91 - i * .051
        group = [r for r in rows if int(r["candidate_target_class"]) == code]
        matched = sum(r["t38_ind_target_context_support"] for r in group)
        verified = sum(r["t38_verified_label"] for r in group)
        _mark(panel, .012, y, color, marker, size=7.1)
        _text(panel, .04, y, f"T{code}    {name}", size=9.7)
        for x, n in zip((.635, .752, .869, 1), (len(group), matched, len(group) - matched, verified)):
            _text(panel, x, y, str(n), align="right", size=9.7, bold=x == .752 and n > 0)
    _line(panel, 0, 1, .612)
    _text(panel, 0, .568, "Context indicators", size=11.5, bold=True)
    for i, label in enumerate(["T1", "T2", "T3", "T4", "T5", "T6", "All"]):
        _text(panel, .49 + i * .085, .568, label, size=9.2, align="right", color=TEAL, bold=True)
    indicators = [
        ("RiverATLAS ≤ 20 grid m", "t38_river_within_20m"),
        ("RiverATLAS ≤ 50 grid m", "t38_river_within_50m"),
        ("RiverATLAS ≤ 100 grid m", "t38_river_within_100m"),
        ("GLWD river or riverine wetland", "t38_ind_glwd_riverine"),
        ("GLWD forested wetland", "t38_ind_glwd_woody_wetland"),
        ("GLWD rice paddies", "t38_ind_glwd_rice_paddy"),
        ("LakeATLAS polygon at centre", "t38_ind_lakeatlas_intersect"),
        ("GDW barrier ≤ 100 grid m", "t38_ind_gdw_within_100m"),
        ("Any non-rice indicator", "t38_context_excluding_rice"),
    ]
    for i, (label, field) in enumerate(indicators):
        y = .514 - i * .043
        _text(panel, 0, y, label, size=9.3)
        numbers = [sum(r[field] for r in rows if int(r["candidate_target_class"]) == t) for t in TARGETS]
        for j, n in enumerate([*numbers, sum(numbers)]):
            _text(panel, .49 + j * .085, y, str(n), size=9.3, align="right", bold=j == 6)
    _line(panel, 0, 1, .127)
    _text(panel, 0, .081, "Filled = target match for review     /     Hollow = no target match", size=10, bold=True, color=TEAL)
    _mark(panel, .012, .024, "#c9e3f1")
    _text(panel, .04, .024, "GLWD river or riverine footprint. Indicators overlap; managed rice does not support a natural-wetland target.", size=8.7, color=MUTED)
    return fig


def _coverage(state: Mapping[str, Any]) -> Any:
    from matplotlib.patches import Rectangle
    from pyproj import Geod

    cfg = state["national_config"]
    coverage = cfg["worldcover_2021_v200_tiles"]
    tiles = coverage["required_for_nigeria"]
    hydro = cfg["hydrosheds_national_subsets"]
    gdw = cfg["gdw_v1"]["nigeria_country_attribute_counts"]
    fig = _sheet(
        "D", "National coverage audit", "National source coverage and the Obubra pilot cell",
        "Nigeria, 36 states and the Federal Capital Territory   •   Coloured tile: acquired ESA WorldCover 2021   /   Dashed tiles: additional coverage required",
        "Coverage inventory only. National radar diagnostics need paired observations; a six-class ecosystem map also needs independently verified reference samples.",
        "geoBoundaries gbOpen (GRID3, 2022)   •   ESA WorldCover 2021 v200   •   " + SOURCES + "   •   WGS 84 (EPSG:4326).",
    )
    ax = fig.add_axes([.052, .147, .495, .633])
    ax.set_facecolor("#f3f6f6")
    state["adm0"].plot(ax=ax, facecolor="#fffdf5", edgecolor=INK, linewidth=1.0, zorder=1)
    state["adm1"].boundary.plot(ax=ax, color="#a19e92", linewidth=.55, zorder=3)
    states = state["adm1"]
    for name, color in HIGHLIGHT.items():
        states[states.shapeName == name].plot(ax=ax, color=color, edgecolor="#765632", lw=.75, zorder=3.1)
    state["adm0"].boundary.plot(ax=ax, color=INK, lw=1.15, zorder=4)
    for tile in tiles:
        lon, lat, e, n = tile["bounds_wgs84"]
        acquired = tile["acquired_for_task38"]
        color = TEAL if acquired else "#467292"
        ax.add_patch(Rectangle((lon, lat), e - lon, n - lat, lw=1.9 if acquired else .8,
                               linestyle="-" if acquired else "--", edgecolor=color,
                               facecolor="#18959338" if acquired else "none", zorder=6 if acquired else 5))
        ax.text(lon + .12, n - .13, tile["tile"], ha="left", va="top", color=color, size=7.6,
                weight="bold" if acquired else "normal", zorder=7,
                bbox={"facecolor": "white", "alpha": .84, "edgecolor": "none", "pad": 1.2})
    ax.set(xlim=(-.28, 15.28), ylim=(2.78, 15.22), aspect="equal")
    apply_geographic_graticule(ax, lon_ticks=list(range(0, 16, 3)), lat_ticks=list(range(3, 16, 3)),
                               fontsize=8, grid_kwargs={"alpha": .20})
    point = state["aoi_wgs"].centroid
    ax.scatter([point.x], [point.y], marker="*", s=132, facecolor=RED, edgecolor="white", lw=.6, zorder=8)
    ax.annotate("OBU", xy=(point.x, point.y), xytext=(9.8, 6.71), color=RED, fontsize=9, weight="bold",
                arrowprops={"arrowstyle": "-", "lw": 1.15, "color": RED, "shrinkB": 6}, zorder=9,
                bbox={"facecolor": "white", "edgecolor": "none", "pad": 1.3})
    _text(ax, 0, 1.039, "Nigeria and the 3° WorldCover grid", size=11.4, bold=True)
    _north(ax)
    metres_per_degree = Geod(ellps="WGS84").inv(0, 9, 1, 9)[2]
    _scale(ax, 200000 / (metres_per_degree * 15.56), "200 km at 9°N", "Tile codes refer to south-west corners")

    inset = fig.add_axes([.58, .565, .18, .213])
    _text(inset, 0, 1.118, "OBU boundary", size=10.8, bold=True)
    for name, color in HIGHLIGHT.items():
        states[states.shapeName == name].plot(ax=inset, color=color, edgecolor="#765632", lw=.75)
    state["river_near"].to_crs(4326).plot(ax=inset, linewidth=.57, color=RIVER)
    w, s, e, n = core.AOI_BOUNDS_WGS84
    inset.add_patch(Rectangle((w, s), e - w, n - s, facecolor="none", edgecolor=RED, lw=2, zorder=5))
    inset.set(xlim=(point.x - .12, point.x + .12), ylim=(point.y - .09, point.y + .09),
              xticks=[], yticks=[], aspect="equal")
    details = _panel(fig, .777, bottom=.565, height=.213)
    _text(details, 0, .94, "State overlap", size=10.5, bold=True)
    for i, row in enumerate(state["adm1_intersect"].itertuples()):
        _mark(details, .02, .725 - .18 * i, HIGHLIGHT[row.shapeName])
        _text(details, .093, .725 - .18 * i, f"{row.shapeName}   {row.overlap_km2:.2f} km²")
    _text(details, 0, .312, f"AOI   {state['aoi_6933'].area / 1e6:.3f} km²", color=RED, bold=True)
    _text(details, 0, .112, "Blue lines: RiverATLAS", color=RIVER)
    panel = _panel(fig, .582, bottom=.105, height=.409)
    _text(panel, 0, .964, "National inventory", size=11.5, bold=True)
    _text(panel, 1, .964, f"ADM0   {state['nigeria_area_km2']:,.0f} km²", size=9.3, align="right", color=TEAL, bold=True)
    _line(panel, 0, 1, .887)
    entries = [
        ("HydroATLAS v1.0", f"{hydro['riveratlas_reaches']:,} reaches, {hydro['lakeatlas_polygons']:,} lakes"),
        ("BasinATLAS", f"{hydro['basinatlas_lev12_polygons']:,} level-12 sub-basins"),
        ("Global Dam Watch", f"{gdw['barriers']} barriers, {gdw['reservoirs']} reservoirs¹"),
        ("GLWD v2", f"{sum(state['glwd_national'].values()):,} native cells inside ADM0²"),
        ("Ramsar RSIS", "No site geometry acquired (HTTP 403)"),
        ("WorldCover v200", f"{len(coverage['acquired'])} of {len(tiles)} tiles acquired   /   {len(coverage['missing'])} missing"),
    ]
    for i, (source, stats) in enumerate(entries):
        y = .815 - i * .104
        _text(panel, 0, y, source, size=9.8, bold=True)
        _text(panel, .403, y, stats, size=9.6)
    _line(panel, 0, 1, .215)
    _text(panel, 0, .132, f"¹ Nigeria in COUNTRY.   ² Includes {state['glwd_national'].get(255, 0):,} no-data cells; counts are not areas.", size=8.4, color=MUTED)
    _text(panel, 0, .032, "Only 3° tiles with positive area inside ADM0 are counted.", size=9, color=TEAL, bold=True)
    return fig


def build_task38_maps(root: str | Path, state: Mapping[str, Any]) -> dict[str, Any]:
    """Export four 300 dpi PNGs, four PDFs with vector text, and an inventory."""
    root = Path(root).resolve()
    plt = pyplot()
    maps: dict[str, Any] = {}
    files = []
    for stem, render in (
        ("map_A_observed_window_water_and_support", _observations),
        ("map_B_independent_hydrography_and_wetland_context", _context),
        ("map_C_candidate_independent_context_screening", _candidates),
        ("map_D_national_context_and_source_coverage", _coverage),
    ):
        fig = render(state)
        base = root / core.OUT_MAP_DIR_REL / stem
        try:
            # GeoPandas may add metre axis titles, but the ticks are WGS 84
            # graticule labels even on the projected panels.
            for ax in fig.axes:
                ax.set(xlabel="", ylabel="")
            fig.canvas.draw()
            for text in fig.texts + [t for ax in fig.axes for t in ax.texts]:
                b = text.get_window_extent(fig.canvas.get_renderer())
                if not (fig.bbox.contains(b.x0, b.y0) and fig.bbox.contains(b.x1, b.y1)):
                    raise ValueError(f"{stem}: text outside page: {text.get_text()}")
            save_figure(fig, base.with_suffix(".png"), base.with_suffix(".pdf"), dpi=300)
            maps[stem] = {"title": fig.texts[2].get_text()}
            for ext in ("png", "pdf"):
                record = core.file_record(base.with_suffix(f".{ext}"), root)
                maps[stem][ext] = record
                files.append({**record, "map": stem, "format": ext})
        finally:
            plt.close(fig)
    manifest = {
        "schema_version": "task38_map_products_manifest_v1", "generated_at_utc": core.utc_now(),
        "cell_id": core.CELL_ID, "dpi": 300, "png_width": 4800, "png_height": 3000,
        "crs": "EPSG:6933 for A-C; EPSG:4326 for D. All graticules in WGS 84 degrees.",
        "scales": "East-west ground distances at 6.08 degrees N (A-C) and 9 degrees N (D).",
        "scope": "Observed-window diagnostics, static context, review strata and source coverage only.",
        "attribution": [GDW_ATTRIBUTION, WORLDCOVER_ATTRIBUTION], "maps": maps, "files": files, "file_count": len(files),
        "total_bytes": sum(f["size_bytes"] for f in files), "labels_created": 0, "six_class_map_produced": False,
    }
    core.write_json(root / core.MAP_MANIFEST_REL, manifest)
    return manifest
