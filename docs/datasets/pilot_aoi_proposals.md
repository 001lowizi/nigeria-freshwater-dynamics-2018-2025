# Pilot AOI Proposals — Exact 10 km × 10 km Test Areas

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018–2025)
**Task:** 9 — resolve the provisional pilot-scope details (AOI geometries)
**Date:** 2026-12-11
**Status:** **Geometries approved (G1), execution not authorised.** The exact polygons below
were approved unchanged. Site names: **OBU = Obubra, LOK = Lokoja, NGU = Nguru**. The national
containment finding is approved for that purpose; state-level attribution remains limited.
The Task 9 tile checks used anonymous STAC metadata (§5), without imagery acquisition.

**Cross-references:** [researcher approval register](../reports/researcher_approval_register.md) ·
[pre-pilot gate checklist](../reports/pre_pilot_gate_checklist.md) ·
[controlled pilot design](../reports/controlled_pilot_design.md) ·
[acquisition readiness verification](../reports/acquisition_readiness_verification.md)

---

## 1. Construction rule (identical for all three AOIs)

| Element | Specification |
|---|---|
| **Centres** | The three Task-8 probe coordinates, so that all existing point-based evidence (cloud statistics, revisit counts, continuity probes) applies directly to the AOI centres |
| **Shape** | Square, 10,000 m × 10,000 m, axis-aligned in the projected CRS |
| **Construction CRS** | **EPSG:32632** — WGS 84 / UTM zone 32N (all three centres fall inside zone 32N: 6 °E–12 °E) |
| **Method** | Centre projected to EPSG:32632, then ±5,000 m in easting and northing; corners transformed back to **EPSG:4326** |
| **Publication CRS** | **EPSG:4326** (WGS 84 geographic), coordinates in decimal degrees |
| **Tooling** | `pyproj` 3.8.0 + `shapely` in the workspace root virtual environment (Python 3.10.11), run 2026-12-11 |
| **Round-off** | Coordinates below are rounded to **6 decimal places** (≈0.11 m at the equator) — well below the 10 m Sentinel pixel |

A square drawn in UTM is not exactly axis-aligned in latitude/longitude, so the four corners
differ slightly in latitude along the same edge (e.g. OBU south edge 6.034714 °N to
6.034825 °N). This is expected and is why both the projected bounds and the geographic
corners are given.

---

## 2. AOI OBU — humid south

| Property | Value |
|---|---|
| Centre (EPSG:4326) | **8.330000 °E, 6.080000 °N** (round-trips exactly from the projection) |
| Centre (EPSG:32632) | E 425860.697, N 672093.869 |
| Projected bounds (E min, N min, E max, N max) | 420860.697, 667093.869, 430860.697, 677093.869 |
| Projected area | 100,000,000 m² (exactly 100 km²) |
| Geodesic area (WGS 84 ellipsoid) | **100,066,426.8 m² (100.07 km²)** |
| Geodesic perimeter | 40,013.3 m |
| Geographic bounding box | 8.284757 °E, 6.034714 °N → 8.375235 °E, 6.125283 °N |
| Within Nigeria (ADM1 union) | **Yes — 100 % of the AOI area inside** |
| MGRS tile | **T32NMM** (centre and all four corners; single-tile staging) |
| Dominant relative orbit (metadata sample) | R036 |

**Corner coordinates (EPSG:4326, W → E along the south edge, counter-clockwise):**

```
SW  8.284757, 6.034714
SE  8.375235, 6.034825
NE  8.375131, 6.125283
NW  8.284757, 6.125170
```

**WKT (EPSG:4326):**

```
POLYGON((8.284757 6.034714, 8.375235 6.034825, 8.375131 6.125283, 8.284757 6.125170, 8.284757 6.034714))
```

**Justification:** the hardest optical case. Task-8 measurements show a wet-season (Jul–Oct)
median cloud cover of 93.6 % (2018) and 98.1 % (2025) with **zero scenes ≤40 % cloud**, while
the dry season supplies 4–7 scenes ≤20 %. This cell proves whether the SAR-led wet-season
design works where optical fails.

---

## 3. AOI LOK — central floodplain

| Property | Value |
|---|---|
| Centre (EPSG:4326) | **6.740000 °E, 7.800000 °N** (round-trips exactly) |
| Centre (EPSG:32632) | E 250767.293, N 862855.007 |
| Projected bounds | 245767.293, 857855.007, 255767.293, 867855.007 |
| Projected area | 100,000,000 m² (exactly 100 km²) |
| Geodesic area | **99,926,273.8 m² (99.93 km²)** |
| Geodesic perimeter | 39,985.2 m |
| Geographic bounding box | 6.694437 °E, 7.754564 °N → 6.785553 °E, 7.845434 °N |
| Within Nigeria (ADM1 union) | **Yes — 100 % of the AOI area inside** |
| MGRS tile | **T32NKP (primary)**; the two **western** corners also intersect **T31NHJ** |
| Dominant relative orbit (metadata sample) | R079 |

**Corner coordinates (EPSG:4326):**

```
SW  6.694933, 7.754564
SE  6.785553, 7.755045
NE  6.785077, 7.845434
NW  6.694437, 7.844947
```

**WKT (EPSG:4326):**

```
POLYGON((6.694933 7.754564, 6.785553 7.755045, 6.785077 7.845434, 6.694437 7.844947, 6.694933 7.754564))
```

**Justification:** the transitional case. Dry season is well supplied (7 scenes ≤20 % cloud
in 2025), wet season is optically unusable (median 85 % in 2018), so this cell tests the
mixed optical/SAR rule rather than either extreme.

> **Staging consequence (must be reflected in the pilot manifest):** the western edge of this
> AOI lies in a Sentinel-2 **tile-overlap zone**. Products from both `T32NKP` and `T31NHJ`
> intersect the AOI, so a single-tile download would under-sample the western strip. The
> manifest must request **both tiles** for LOK, or the overlap must be documented as an
> intentional exclusion before the run.

---

## 4. AOI NGU — drier north

| Property | Value |
|---|---|
| Centre (EPSG:4326) | **10.460000 °E, 12.880000 °N** (round-trips exactly) |
| Centre (EPSG:32632) | E 658415.656, N 1424315.419 |
| Projected bounds | 653415.656, 1419315.419, 663415.656, 1429315.419 |
| Projected area | 100,000,000 m² (exactly 100 km²) |
| Geodesic area | **100,017,910.7 m² (100.02 km²)** |
| Geodesic perimeter | 40,003.6 m |
| Geographic bounding box | 10.413676 °E, 12.834541 °N → 10.506341 °E, 12.925453 °N |
| Within Nigeria (ADM1 union) | **Yes — 100 % of the AOI area inside** |
| MGRS tile | **T32PPV** (centre and all four corners; single-tile staging) |
| Dominant relative orbit (metadata sample) | R036 |

**Corner coordinates (EPSG:4326):**

```
SW  10.413676, 12.835053
SE  10.505801, 12.834541
NE  10.506341, 12.924937
NW  10.414183, 12.925453
```

**WKT (EPSG:4326):**

```
POLYGON((10.413676 12.835053, 10.505801 12.834541, 10.506341 12.924937, 10.414183 12.925453, 10.413676 12.835053))
```

**Justification:** the best-supplied optical case — 2025 wet season gives 11 scenes ≤40 %
cloud at the centre, and Landsat gives 7 of 7 clear scenes in the 2025 dry season. This cell
establishes the upper bound of what the routes can achieve when observation supply is not the
limiting factor.

---

## 5. How tile membership was established

Anonymous STAC metadata searches (`stac.dataspace.copernicus.eu/v1/search`, collection
`sentinel-2-l2a`, window 2025-05-01 → 2025-08-01, `limit=20`, `fields.include=["id"]`) were
run at the **centre and all four corners** of each AOI on 2026-12-11. The MGRS tile was read
from the returned product identifiers. **No asset was downloaded**; only item identifiers were
requested.

| AOI | Centre | SW | SE | NE | NW | Verdict |
|---|---|---|---|---|---|---|
| OBU | T32NMM | T32NMM | T32NMM | T32NMM | T32NMM | single tile |
| LOK | T32NKP | **T32NKP + T31NHJ** | T32NKP | T32NKP | **T32NKP + T31NHJ** | **dual tile** |
| NGU | T32PPV | T32PPV | T32PPV | T32PPV | T32PPV | single tile |

Five queries initially returned HTTP 429 (documented WAF concurrency limit) and were re-issued
sequentially; all fifteen point checks ultimately returned HTTP 200. Because MGRS 100 km
squares are convex, all four corners sharing a tile is sufficient to place the whole square
inside that tile.

---

## 6. Spatial consistency across the three AOIs

| Consistency criterion | Result |
|---|---|
| Same construction rule | Yes — centre ±5,000 m in EPSG:32632 for all three |
| Same CRS | Yes — constructed in EPSG:32632, published in EPSG:4326 |
| Same nominal size | Yes — 100 km² projected for all three; geodesic areas 99.93–100.07 km² (±0.07 %) |
| All inside Nigeria | Yes — 100 % ADM1-union containment for all three |
| All in one UTM zone | Yes — zone 32N for all three (no cross-zone measurement artefacts) |
| Separation | OBU–LOK 258.9 km · LOK–NGU 693.8 km · OBU–NGU 787.3 km (no spatial overlap, well separated across the climatic gradient) |
| Centres identical to Task-8 probe points | Yes — round-trip through the projection reproduces 8.33/6.08, 6.74/7.80, 10.46/12.88 exactly |
| Coverage of climatic gradient | Humid south (OBU) → central (LOK) → drier north (NGU), as required by the pilot design |

**Containment test method:** each AOI polygon was tested against the union of the ADM1
polygons in the local file
`flood cross river/data/raw/admin/geoboundaries_Nigeria_ADM1.geojson` (union bounds
2.6926–14.6780 °E, 4.2702–13.8857 °N, all component polygons valid). The researcher approved
this local geoBoundaries/GRID3 file for national containment. For precise border/state use,
retain the limitations in the [AOI review §7](../reports/aoi_scientific_representativeness_review.md#7-administrative-boundary-provenance-task-10-4)
and [provenance checklist](local_dataset_provenance_checklist.md), including the apparent
Cross River/Ebonyi overlap of OBU. Selection of a national production mask is a separate decision.

---

## 7. Limitations and open items

1. **Approval covers these exact geometries.** A revised centre or boundary would require a
   new approval. The remaining [gate requirements](../reports/pre_pilot_gate_checklist.md)
   and separate execution authorisation still apply.
2. **Centres are inherited from metadata probe points**, chosen for contrasting conditions.
   The three cells are technical test areas, not a probability sample for national inference.
3. **No imagery was inspected** when choosing these locations; nothing here says what the
   terrain, land cover or water within each AOI looks like.
4. **Tile membership is sampled, not proven for all dates.** The checks used one three-month
   window in 2025; tile assignment is a geometric property of the mission and is stable, but a
   given acquisition date may come from a neighbouring tile in overlap zones.
5. **LOK uses both approved tiles** (§3), reconciled in the [manifest](pilot_workload_manifest_proposal.md).
6. **Containment is the approved boundary use** (§6); state attribution needs independent confirmation.
7. **Geodesic and projected areas differ by up to 0.07 %** — irrelevant at 10 m pixels, but
   recorded so that area-based credit or volume estimates use one convention consistently.

---

**Researcher approval record** ([Task 11 register](../reports/researcher_approval_register.md#2-task-10-approvals-and-pilot-scope)):

| Item | Decision | Date |
|---|---|---|
| OBU AOI geometry (§2) | **Approved unchanged** | 2026-12-11 |
| LOK AOI geometry (§3), including dual-tile staging | **Approved unchanged** | 2026-12-11 |
| NGU AOI geometry (§4) | **Approved unchanged** | 2026-12-11 |
| Construction rule for any re-centred AOI (§1) | No re-centred AOI approved | — |
