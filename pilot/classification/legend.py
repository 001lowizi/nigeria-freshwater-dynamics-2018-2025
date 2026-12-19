"""Frozen freshwater ecosystem classification legend for the pilot (Task 24).

The legend is hierarchical and deliberately separates two different things:

* an **ecosystem class** (what kind of freshwater ecosystem a mapped unit is),
  coded 1-6 with 0 meaning "evidence withheld" and 255 meaning nodata/outside
  the AOI; and
* a **water permanence attribute** (how often water was observed), coded 1-4
  with 255 nodata. Permanence is an attribute of mapped water/wetland units,
  never a substitute for the ecosystem class.

Coastal and saline ecosystems are excluded from the primary legend in line with
the approved protocol: the fixed inland/coastal rule keeps tidal or brackish
transitions flagged and out of the primary classifier
(``unified_optical_sar_methodology_proposal.md`` §1, evidence table row
"type unresolved / tidal transition").

Every class documents how it is distinguished with satellite features,
hydrological context, temporal observations and independent reference evidence
(``ClassDefinition``). ``dry_window_support`` records, per class, whether the
approved PILOT-OBU-2018-DRY dry-season observations can support the pixel-level
distinction at all. Where they cannot, the class stays in the legend but the
workflow must not force a pixel-level assignment — the protocol requires the
claim to be restricted to observable states instead.

No class code, threshold or definition in this module changes the frozen
scoring configuration (``ENGINEERING_CONFIGURATION_SHA256``) or the 20 m
EPSG:6933 lattice; this legend governs the second-tier ecosystem
interpretation layer only.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
from typing import Mapping

CLASS_WITHHELD = 0
CLASS_NODATA = 255
PERMANENCE_NODATA = 255

#: Minimum distinct seasons of valid observation before any permanence value
#: other than ``INSUFFICIENT`` can be assigned. One season (the approved 2018
#: dry window) can never separate permanent from seasonal from intermittent.
MIN_DISTINCT_SEASONS = 2


class EcosystemClass(IntEnum):
    """Primary freshwater ecosystem classes of the frozen legend."""

    RIVER_STREAM = 1
    LAKE_POND = 2
    RESERVOIR_IMPOUNDMENT = 3
    FRESHWATER_MARSH = 4
    FRESHWATER_SWAMP = 5
    FLOODPLAIN_SEASONAL = 6


class WaterPermanence(IntEnum):
    """Water occurrence attribute, kept separate from the ecosystem class."""

    PERMANENT = 1
    SEASONAL = 2
    INTERMITTENT = 3
    INSUFFICIENT = 4


CLASS_ORDER: tuple[EcosystemClass, ...] = tuple(EcosystemClass)
PERMANENCE_ORDER: tuple[WaterPermanence, ...] = tuple(WaterPermanence)


@dataclass(frozen=True)
class ClassDefinition:
    """One legend class with its four evidence dimensions and support note."""

    code: int
    name: str
    definition: str
    satellite_features: str
    hydrological_context: str
    temporal_observations: str
    independent_reference: str
    dry_window_support: str


LEGEND: Mapping[EcosystemClass, ClassDefinition] = {
    EcosystemClass.RIVER_STREAM: ClassDefinition(
        code=1,
        name="River and stream ecosystems",
        definition=(
            "Inland freshwater flowing in a confined channel with connected "
            "upstream/downstream continuity. Wet-season water that spreads "
            "beyond the banks belongs to the floodplain class, not here."
        ),
        satellite_features=(
            "Narrow, linear, spatially connected low-backscatter corridor in "
            "VV/VH with open-water index response (high MNDWI/NDWI) along the "
            "channel centreline; banks break the water signature laterally."
        ),
        hydrological_context=(
            "Position on a connected drainage network with upstream/downstream "
            "continuity and a confined bank-to-bank cross-section; the "
            "decisive evidence is network connectivity, not the pixel value."
        ),
        temporal_observations=(
            "Present through the observed window with stage and width varying "
            "with discharge; a single dry-season window records the low-flow "
            "channel only and cannot show the wet-season envelope."
        ),
        independent_reference=(
            "Independently mapped hydrography (river network geometry) or "
            "higher-resolution imagery dated to the observation window, "
            "interpreted without seeing the map."
        ),
        dry_window_support=(
            "Not separable at pixel level from other standing-water classes "
            "with the approved feature stack: the network context layer is "
            "missing, so channel form cannot be evidenced per pixel."
        ),
    ),
    EcosystemClass.LAKE_POND: ClassDefinition(
        code=2,
        name="Natural lakes and ponds",
        definition=(
            "Natural standing freshwater in a closed basin, not impounded by "
            "an engineered structure. Origin (natural vs artificial) must be "
            "evidenced independently before this class is used."
        ),
        satellite_features=(
            "Contiguous open-water body with a closed shoreline in the "
            "composite indices (high MNDWI, low NDVI over the water face) and "
            "very low VV/VH return; shore geometry closes on itself."
        ),
        hydrological_context=(
            "Depressional or basin setting not created by a dam or embankment; "
            "no upstream valley reservoir morphology."
        ),
        temporal_observations=(
            "Water present across observed seasons; natural ponds may contract "
            "but retain a persistent core. Dry-window presence alone does not "
            "establish natural origin."
        ),
        independent_reference=(
            "Independent structure/origin evidence (absence of engineered "
            "works, basin geomorphology) from higher-resolution imagery or "
            "published lake inventories, interpreted without the map."
        ),
        dry_window_support=(
            "Standing-water form is observable, but natural-vs-reservoir "
            "origin cannot be evidenced from the approved features; the origin "
            "split needs independent reference evidence."
        ),
    ),
    EcosystemClass.RESERVOIR_IMPOUNDMENT: ClassDefinition(
        code=3,
        name="Reservoirs and artificial freshwater impoundments",
        definition=(
            "Freshwater stored behind an engineered structure (dam, embankment, "
            "weir) or in a constructed impoundment."
        ),
        satellite_features=(
            "Standing water with a shoreline that follows impoundment "
            "morphology (fingered drowned-valley outline, flat water surface "
            "level) and very low radar return over the water face."
        ),
        hydrological_context=(
            "Impounds a valley or channel behind a discrete engineered "
            "structure; the structure itself is the decisive evidence."
        ),
        temporal_observations=(
            "Level managed through the year; drawdown exposes former "
            "submerged terrain. Dry-season presence is common but not "
            "sufficient to establish artificial origin."
        ),
        independent_reference=(
            "Dam/embankment records or higher-resolution imagery showing the "
            "engineered structure, interpreted without the map. Where origin "
            "is unsupported the protocol requires the type to stay unresolved."
        ),
        dry_window_support=(
            "Not separable from natural standing water with the approved "
            "features: no structure layer exists in the feature stack, so the "
            "origin split cannot be evidenced per pixel."
        ),
    ),
    EcosystemClass.FRESHWATER_MARSH: ClassDefinition(
        code=4,
        name="Freshwater marshes",
        definition=(
            "Non-forested herbaceous freshwater wetland, shallowly or "
            "periodically inundated, without tree canopy."
        ),
        satellite_features=(
            "Intermediate index response — water signature mixed with "
            "vegetation (MNDWI not consistently high, NDVI moderately high, "
            "NDWI depressed by canopy/stand) and moderate radar return with "
            "inundation/soil-moisture effects rather than specular water."
        ),
        hydrological_context=(
            "Depressional, floodplain-margin or palustrine setting with "
            "shallow water table; not a confined channel and not a closed "
            "deep basin."
        ),
        temporal_observations=(
            "Seasonal inundation with a dry-phase contraction; vegetation "
            "persists while open water comes and goes. Hydroperiod evidence "
            "across seasons is required — a dry window does not erase a "
            "verified wetland type, nor can it confirm one."
        ),
        independent_reference=(
            "Wetland vegetation/extent evidence or dated field/photo records "
            "compatible with the support, interpreted without the map."
        ),
        dry_window_support=(
            "Herbaceous wetland with no open water in the dry window is "
            "indistinguishable from ordinary vegetated land in the approved "
            "features; the class needs wet-season and vegetation-structure "
            "evidence that is missing here."
        ),
    ),
    EcosystemClass.FRESHWATER_SWAMP: ClassDefinition(
        code=5,
        name="Freshwater swamps and vegetated wetlands",
        definition=(
            "Forested or woody freshwater wetland with persistent woody "
            "canopy over hydric soils, with or without surface water."
        ),
        satellite_features=(
            "Persistently high NDVI with canopy-like spectral response, "
            "depressed open-water indices, and radar returns shaped by canopy "
            "volume scattering; surface water beneath the canopy is largely "
            "invisible to C-band."
        ),
        hydrological_context=(
            "Low-lying, poorly drained floodplain margin, riverine fringe or "
            "depressional setting with persistent saturation."
        ),
        temporal_observations=(
            "Vegetation state persistent across the window; inundation under "
            "canopy cannot be confirmed or denied by the approved sensors "
            "(risk R9: C-band cannot reliably detect flooding beneath dense "
            "vegetation)."
        ),
        independent_reference=(
            "Independent forest/wetland mapping or field evidence of hydric "
            "soils and woody wetland vegetation, interpreted without the map."
        ),
        dry_window_support=(
            "Canopy and hydric context are not observable in the approved "
            "feature stack (no land-cover layer), and sub-canopy water is "
            "outside C-band capability; pixel-level assignment is unsupported."
        ),
    ),
    EcosystemClass.FLOODPLAIN_SEASONAL: ClassDefinition(
        code=6,
        name="Seasonally inundated freshwater floodplains",
        definition=(
            "Low-lying ground adjacent to a freshwater channel that is "
            "inundated during part of the year and exposed or vegetated "
            "during the rest."
        ),
        satellite_features=(
            "Dry-phase surface (soil/vegetation) adjacent to the channel in "
            "the dry window, with wet-season expansion expected beyond the "
            "mapped channel; index response in the dry window resembles "
            "floodplain vegetation or bare flats rather than open water."
        ),
        hydrological_context=(
            "Contiguous low ground beside a connected drainage network, "
            "below the channel bank level; adjacency to the network is "
            "decisive."
        ),
        temporal_observations=(
            "The defining evidence is seasonal expansion and retreat, which "
            "requires wet-season observation. The approved window contains "
            "dry-season observations only."
        ),
        independent_reference=(
            "Floodplain delineation, independent wet-season imagery or dated "
            "inundation records compatible with the support, interpreted "
            "without the map."
        ),
        dry_window_support=(
            "Fundamentally not observable in a single dry-season window: "
            "seasonality is the class definition and no wet-season "
            "observation exists for this cell/window."
        ),
    ),
}

#: Classes whose *pixel-level* distinction can be evidenced from the
#: approved dry-season window alone. Deliberately empty: every class in this
#: legend has a defining piece of evidence (seasonality, origin, network
#: context, canopy structure) that the single PILOT-OBU-2018-DRY window does
#: not observe, so no ecosystem class may be assigned per pixel from dry-
#: window observations alone. The classifier must not be fitted against this
#: legend; observable surface states remain reportable.
DRY_WINDOW_PIXEL_LEVEL_SUPPORTED: frozenset[EcosystemClass] = frozenset()

#: One-line statement of the binding limitation, quoted in reports.
DRY_WINDOW_LIMITATION = (
    "A single dry-season window observes standing water and dry-phase "
    "surface only; it cannot evidence seasonality, origin, network context "
    "or canopy structure, none of which the six legend classes can be "
    "defined without."
)

#: Fixed exclusion rules carried from the approved protocol.
EXCLUSION_RULES: tuple[str, ...] = (
    "Coastal and saline/brackish ecosystems are excluded from the primary "
    "legend; the fixed inland/coastal rule applies and tidal or brackish "
    "transitions stay flagged and unclassified rather than forced into a "
    "freshwater class.",
    "Flooded crops, brief event water and forest canopy require independent "
    "context before any ecosystem label is assigned.",
    "Persistence alone never establishes ecosystem type; where evidence is "
    "insufficient the pixel is withheld (code 0), not guessed.",
)


def ecosystem_class(code: int) -> EcosystemClass:
    """Return the legend class for ``code`` or raise ``ValueError``."""
    if type(code) is not int:
        raise ValueError(f"Class code must be an int, got {code!r}.")
    try:
        return EcosystemClass(code)
    except ValueError as exc:
        raise ValueError(
            f"Class code {code} is not in the frozen legend "
            f"({sorted(int(c) for c in CLASS_ORDER)})."
        ) from exc


def is_class_code(code: float) -> bool:
    """True for a mapped class code (1-6), False for withheld/nodata/other."""
    try:
        value = int(code)
    except (TypeError, ValueError, OverflowError):
        return False
    return value in {int(c) for c in CLASS_ORDER}


def permanence_from_counts(
    *,
    valid_dry: int,
    valid_wet: int,
    water_dry: int,
    water_wet: int,
) -> WaterPermanence | None:
    """Assign the permanence attribute from per-season observation counts.

    Returns ``None`` when the pixel has no detected water at all (the attribute
    does not apply and the caller writes nodata). ``INSUFFICIENT`` is returned
    whenever fewer than ``MIN_DISTINCT_SEASONS`` seasons carry valid
    observations — the approved 2018 dry window alone always yields
    ``INSUFFICIENT``, which is the honest result, not a failure.

    With both seasons observed: ``PERMANENT`` requires water in every valid
    observation, ``SEASONAL`` requires wet-season detections with none in the
    dry season, and any other detection pattern is ``INTERMITTENT``.
    """
    for name, value in (
        ("valid_dry", valid_dry),
        ("valid_wet", valid_wet),
        ("water_dry", water_dry),
        ("water_wet", water_wet),
    ):
        if type(value) is not int or value < 0:
            raise ValueError(f"{name} must be a non-negative int, got {value!r}.")
    if water_dry > valid_dry or water_wet > valid_wet:
        raise ValueError("Water detections cannot exceed valid observations.")
    if water_dry + water_wet == 0:
        return None
    if valid_dry == 0 or valid_wet == 0:
        return WaterPermanence.INSUFFICIENT
    if water_dry == valid_dry and water_wet == valid_wet:
        return WaterPermanence.PERMANENT
    if water_wet > 0 and water_dry == 0:
        return WaterPermanence.SEASONAL
    return WaterPermanence.INTERMITTENT
