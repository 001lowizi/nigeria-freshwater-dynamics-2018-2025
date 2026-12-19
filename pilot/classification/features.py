"""Feature frame for the pilot classification stage (Task 24).

Assembles the model matrix **only** from features that the approved
observations actually support on the frozen 20 m EPSG:6933 lattice of one
pilot cell, read back from the Task 22 observation stack and the staged DEM.

Rules enforced here:

* every input raster is re-hashed against the stack manifest before use and
  must share the stack's grid (CRS, transform, shape); nothing is resampled,
  substituted or invented;
* observation-support counts and the valid-observation fraction are loaded for
  gating and reporting but **excluded from the feature columns**, as the
  frozen methodology requires (support is a gate, not a predictor);
* features that the approved window cannot supply (seasonal water occurrence,
  wet-season floodplain expansion, land-cover/structure layers) are recorded
  explicitly in ``MISSING_FEATURES`` and simply absent from the frame - never
  imputed, never proxied by model output.
"""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from typing import Mapping

import numpy as np
import rasterio
from rasterio.transform import Affine

from pilot.processing.errors import ProcessingError

#: Model columns, in frozen order. Reflectance and indices come from the
#: frozen optical chain; VV/VH from the single dB conversion of the linear
#: gamma-nought median; terrain from the staged Copernicus DEM on the same
#: lattice; ``channel_proximity_m`` from the engineering water class (a
#: rasterised channel proxy - see MISSING_FEATURES for its limits).
FEATURE_COLUMNS: tuple[str, ...] = (
    "B02",
    "B03",
    "B04",
    "B08",
    "B11",
    "B12",
    "NDWI",
    "MNDWI",
    "NDVI",
    "VV_dB",
    "VH_dB",
    "elevation_m",
    "slope_deg",
    "channel_proximity_m",
)

#: Features the methodology would want but the approved data cannot supply.
#: Each entry names the feature, why it is missing and what evidence would be
#: needed. Nothing here is substituted by a proxy silently.
MISSING_FEATURES: tuple[Mapping[str, str], ...] = (
    {
        "feature": "seasonal_water_occurrence",
        "reason": (
            "Permanence needs at least two distinct seasons of valid "
            "observation; PILOT-OBU-2018-DRY contains one dry-season window "
            "(2018-01-01..2018-03-31) only, so permanence resolves to "
            "INSUFFICIENT for every pixel."
        ),
        "evidence_needed": "Approved wet-season window(s) for the same cell.",
    },
    {
        "feature": "wet_season_floodplain_expansion",
        "reason": (
            "Class 6 (seasonally inundated floodplain) is defined by "
            "seasonal expansion/retreat; no wet-season observation exists "
            "for this cell/window."
        ),
        "evidence_needed": "Approved wet-season window(s) for the same cell.",
    },
    {
        "feature": "hydrological_network_context",
        "reason": (
            "No vector river network or flow-direction layer exists in the "
            "repository; channel_proximity_m is only a rasterised proxy "
            "derived from the Sentinel-1 water class."
        ),
        "evidence_needed": (
            "Independently mapped hydrography (e.g. HydroRIVERS/NIHSA) "
            "cleared for use as a feature layer."
        ),
    },
    {
        "feature": "land_cover_canopy_structure",
        "reason": (
            "No land-cover/vegetation-structure layer exists in the "
            "repository; marsh (4) vs swamp (5) separation and the "
            "natural-vs-reservoir origin split both need it."
        ),
        "evidence_needed": (
            "An approved independent land-cover or canopy layer, or "
            "wet-season optical evidence of vegetation type."
        ),
    },
    {
        "feature": "engineered_structure_layer",
        "reason": (
            "No dam/embankment layer exists in the repository, so class 3 "
            "cannot be evidenced against class 2 from imagery alone."
        ),
        "evidence_needed": "Dam/impoundment records or structure mapping.",
    },
    {
        "feature": "VV_minus_VH_ratio",
        "reason": (
            "Frozen rule: the polarisation-ratio derivative is kept only "
            "with blocked development skill evidence beyond VV/VH; no such "
            "evidence exists for this pilot."
        ),
        "evidence_needed": "Blocked development skill evaluation (not run).",
    },
    {
        "feature": "observation_counts_as_predictors",
        "reason": (
            "Frozen methodology: eligible/valid acquisition counts, bin "
            "counts and the valid-observation fraction are gating and "
            "evaluation variables, excluded from the feature columns."
        ),
        "evidence_needed": "n/a - excluded by the frozen specification.",
    },
    {
        "feature": "coherence_and_texture",
        "reason": "Not in the frozen baseline feature set for this stage.",
        "evidence_needed": "n/a - excluded by the frozen specification.",
    },
)

#: Files the frame is built from, relative to the repository root.
STACK_MANIFEST = Path("docs/datasets/task22_PILOT-OBU-2018-DRY_stack.json")
DEM_PATH = Path(
    "data/interim/PILOT-OBU-2018-DRY/dem/"
    "Copernicus_DSM_COG_10_N06_00_E008_00_DEM_20m_6933_ellipsoidal.tif"
)

_FEATURE_BANDS: dict[str, tuple[str, tuple[str, ...]]] = {
    "data/processed/PILOT-OBU-2018-DRY/S2_features_composite_20m.tif": (
        "optical composite",
        ("B02", "B03", "B04", "B08", "B11", "B12", "NDWI", "MNDWI", "NDVI"),
    ),
    "data/processed/PILOT-OBU-2018-DRY/S1_gamma0_composite_db.tif": (
        "radar composite",
        ("VV_dB", "VH_dB"),
    ),
    "data/processed/PILOT-OBU-2018-DRY/observation_support_20m.tif": (
        "observation support",
        ("optical_acquisitions", "optical_bins", "radar_acquisitions", "radar_bins"),
    ),
    "data/processed/PILOT-OBU-2018-DRY/S1_engineering_water_class_20m.tif": (
        "engineering water class",
        ("engineering_water_class",),
    ),
    "data/processed/PILOT-OBU-2018-DRY/S2_20180105/S2_quality_20m.tif": (
        "quality 2018-01-05",
        ("SCL", "dark_flag", "joint_valid", "in_aoi"),
    ),
}


@dataclass(frozen=True)
class GridSpec:
    """The frozen lattice contract every input must satisfy."""

    crs: str
    transform: Affine
    width: int
    height: int
    aoi_pixels: int

    @property
    def shape(self) -> tuple[int, int]:
        return (self.height, self.width)

    def describe(self) -> dict:
        return {
            "crs": self.crs,
            "transform": [self.transform.a, self.transform.b, self.transform.c,
                          self.transform.d, self.transform.e, self.transform.f],
            "width": self.width,
            "height": self.height,
            "resolution_m": self.transform.a,
            "aoi_pixels": self.aoi_pixels,
        }


def _hash(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _stack_grid(manifest: Mapping) -> GridSpec:
    grid = manifest["recipe"]["target_grid"]
    try:
        aoi_pixels = int(manifest["g7_assessment"]["per_pixel"]["pixels_in_aoi"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ProcessingError(
            "Stack manifest does not record g7_assessment.per_pixel."
            "pixels_in_aoi; the AOI coverage check cannot be evidenced."
        ) from exc
    return GridSpec(
        crs=grid["crs"],
        transform=Affine(*grid["transform"]),
        width=grid["width"],
        height=grid["height"],
        aoi_pixels=aoi_pixels,
    )


def _verify_grid(spec: GridSpec, path: Path, label: str) -> None:
    with rasterio.open(path) as ds:
        if (ds.crs is None or ds.crs.to_string() != spec.crs
                or ds.width != spec.width or ds.height != spec.height
                or tuple(ds.transform)[:6] != tuple(spec.transform)[:6]):
            raise ProcessingError(
                f"{label} {path} is not on the frozen grid: got "
                f"{ds.crs} {ds.width}x{ds.height} {tuple(ds.transform)[:6]}, "
                f"expected {spec.crs} {spec.width}x{spec.height} "
                f"{tuple(spec.transform)[:6]}."
            )


def _read_stack_outputs(
    root: Path, manifest: Mapping, spec: GridSpec
) -> tuple[dict[str, np.ndarray], dict[str, str]]:
    """Read and hash-check the stack outputs the features come from."""
    recorded: dict[str, str] = {}
    for rec in manifest["outputs"]:
        name = rec.get("path") or rec.get("name")
        if not name:
            raise ProcessingError(
                "Stack manifest output entry has neither a path nor a name."
            )
        recorded[name.replace("\\", "/")] = rec["sha256"]

    arrays: dict[str, np.ndarray] = {}
    digests: dict[str, str] = {}
    for rel, (label, band_names) in _FEATURE_BANDS.items():
        if rel not in recorded:
            raise ProcessingError(
                f"Stack manifest does not record {rel!r}; refusing to read an "
                "unprovenanced feature input."
            )
        path = root / rel
        if not path.exists():
            raise ProcessingError(f"Feature input missing: {path}")
        actual = _hash(path)
        if actual != recorded[rel]:
            raise ProcessingError(
                f"{label} {rel} SHA-256 disagrees with the stack manifest; "
                "refusing to build features from modified inputs."
            )
        _verify_grid(spec, path, label)
        digests[rel] = actual
        with rasterio.open(path) as ds:
            data = ds.read()
        if data.shape[1:] != spec.shape:
            raise ProcessingError(f"{label} {rel} has unexpected shape {data.shape}.")
        if data.shape[0] != len(band_names):
            raise ProcessingError(
                f"{label} {rel} has {data.shape[0]} bands, expected "
                f"{len(band_names)} ({', '.join(band_names)})."
            )
        for index, name in enumerate(band_names):
            if name in arrays:
                raise ProcessingError(f"Duplicate feature band name {name!r}.")
            arrays[name] = data[index].astype(np.float64)
    return arrays, digests


def _terrain(root: Path, spec: GridSpec) -> tuple[np.ndarray, np.ndarray, str]:
    """Elevation and slope from the staged DEM on the frozen lattice."""
    path = root / DEM_PATH
    if not path.exists():
        raise ProcessingError(f"Staged DEM missing: {path}")
    _verify_grid(spec, path, "DEM")
    with rasterio.open(path) as ds:
        elevation = ds.read(1).astype(np.float64)
        nodata = ds.nodata
    if nodata is not None:
        elevation = np.where(elevation == nodata, np.nan, elevation)
    spacing = abs(spec.transform.a)
    rows, cols = np.gradient(elevation, spacing, spacing)
    slope = np.degrees(np.arctan(np.hypot(rows, cols)))
    return elevation, slope, _hash(path)


def _channel_proximity(
    engineering_class: np.ndarray, in_aoi: np.ndarray, spacing: float
) -> np.ndarray:
    """Distance (m) to the nearest rasterised channel-proxy pixel.

    The proxy is the frozen Sentinel-1 engineering water class inside the
    AOI. It is a *proxy*: it may contain still-water bodies as well as
    channels, and it carries the Sentinel-1 geolocation limitation
    (co-registration up to +/-3 pixels). Recorded as such in the manifest.
    """
    from scipy import ndimage

    water = (engineering_class == 1) & in_aoi
    if not water.any():
        return np.full(engineering_class.shape, np.nan, dtype=np.float64)
    distances = ndimage.distance_transform_edt(~water) * spacing
    return distances.astype(np.float64)


def build_feature_frame(
    root: str | Path, *, stack_manifest: str | Path | None = None
) -> tuple[dict[str, np.ndarray], GridSpec, dict, dict[str, np.ndarray]]:
    """Build the feature frame for one pilot cell.

    Returns ``(columns, grid, manifest, context)`` where ``columns`` maps
    every ``FEATURE_COLUMNS`` entry to a float64 array of the frozen shape,
    ``context`` carries the non-predictor arrays the stage still needs
    (AOI mask, engineering water class, observation-support counts), and
    ``manifest`` records grid, input digests, missing features and derived
    layers for provenance. Raises ``ProcessingError`` before returning if any
    input is absent, modified or off-grid.
    """
    root = Path(root)
    manifest_path = Path(stack_manifest) if stack_manifest else root / STACK_MANIFEST
    if not manifest_path.exists():
        raise ProcessingError(f"Stack manifest missing: {manifest_path}")
    raw = manifest_path.read_bytes()
    manifest = json.loads(raw)
    if manifest.get("cell_id") != "PILOT-OBU-2018-DRY":
        raise ProcessingError(
            f"Stack manifest cell_id {manifest.get('cell_id')!r} is not "
            "PILOT-OBU-2018-DRY."
        )
    spec = _stack_grid(manifest)

    arrays, digests = _read_stack_outputs(root, manifest, spec)
    elevation, slope, dem_digest = _terrain(root, spec)
    digests[str(DEM_PATH)] = dem_digest

    in_aoi = arrays["in_aoi"] > 0
    if int(in_aoi.sum()) != spec.aoi_pixels:
        raise ProcessingError(
            f"AOI mask covers {int(in_aoi.sum())} pixels, expected "
            f"{spec.aoi_pixels} from the stack recipe."
        )
    spacing = abs(spec.transform.a)
    proximity = _channel_proximity(arrays["engineering_water_class"], in_aoi, spacing)

    columns: dict[str, np.ndarray] = {}
    for name in ("B02", "B03", "B04", "B08", "B11", "B12", "NDWI", "MNDWI", "NDVI",
                 "VV_dB", "VH_dB"):
        columns[name] = arrays[name]
    columns["elevation_m"] = elevation
    columns["slope_deg"] = slope
    columns["channel_proximity_m"] = proximity

    for name, values in columns.items():
        if values.shape != spec.shape:
            raise ProcessingError(
                f"Feature {name} has shape {values.shape}, expected {spec.shape}."
            )
        if not np.isfinite(values[in_aoi]).all():
            bad = int((in_aoi & ~np.isfinite(values)).sum())
            raise ProcessingError(
                f"Feature {name} has {bad} non-finite value(s) inside the AOI; "
                "the frame must not carry silent gaps."
            )

    provenance = {
        "cell_id": manifest["cell_id"],
        "stack_manifest": str(manifest_path.as_posix()),
        "stack_manifest_sha256": sha256(raw).hexdigest(),
        "grid": spec.describe(),
        "aoi_pixels": int(in_aoi.sum()),
        "feature_columns": list(FEATURE_COLUMNS),
        "input_sha256": dict(sorted(digests.items())),
        "derived_layers": {
            "slope_deg": "numpy gradient of the staged DEM at 20 m spacing",
            "channel_proximity_m": (
                "Euclidean distance to the nearest Sentinel-1 engineering "
                "water-class pixel inside the AOI (rasterised channel proxy; "
                "may include still water; +/-3 px Sentinel-1 geolocation "
                "limitation preserved)"
            ),
        },
        "excluded_as_predictors": [
            "optical_acquisitions", "optical_bins", "radar_acquisitions",
            "radar_bins", "valid_fraction (both dates)",
            "SCL", "dark_flag", "joint_valid", "in_aoi",
        ],
        "excluded_reason": (
            "Frozen methodology: observation support is a gating/evaluation "
            "variable, not a predictor."
        ),
        "missing_features": [dict(item) for item in MISSING_FEATURES],
        "polarisation_ratio_included": False,
    }
    context = {
        "in_aoi": in_aoi,
        "engineering_water_class": arrays["engineering_water_class"],
        "optical_acquisitions": arrays["optical_acquisitions"],
        "optical_bins": arrays["optical_bins"],
        "radar_acquisitions": arrays["radar_acquisitions"],
        "radar_bins": arrays["radar_bins"],
        "joint_valid": arrays["joint_valid"],
        "elevation_m": elevation,
        "slope_deg": slope,
        "channel_proximity_m": proximity,
    }
    return columns, spec, provenance, context
