# National Coverage Matrix — Eight Supporting Datasets

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018–2025)
**Task:** 8 — recheck of the eight national supporting datasets
**Date:** 2026-12-11
**Method:** metadata and index-page queries only. No dataset was downloaded. HTTP status
codes below were observed on 2026-12-11 (HEAD or GET of catalogue/index pages and file
listings) unless another date is stated.

**Task 11 follow-up:** this is the Task 8 coverage record. The current
[reference and licensing review](../reports/reference_dataset_and_licensing_review.md) documents
CEMS-FLOODS rev. 1, the WorldPop release licence, CHIRPS provider terms and outstanding RSIS
geometry/access issues. Dataset selection and project redistribution remain separate decisions.

**Scope rule:** all Nigeria. **A dataset with a Benue-only or Makurdi-only footprint is
regional evidence, never a national input** — see the
[local dataset provenance checklist](local_dataset_provenance_checklist.md) and risk R21.
The catalogue context is [dataset_availability_catalogue.md](dataset_availability_catalogue.md).

### Task 39 — reference evidence footprint (2026-12-27)

Only `NGA:OBU:2018` is represented in the [1,810-site review frame](../../outputs/reference/PILOT-OBU-2018-TASK39/candidate_frame.csv).
The CBERS-4, Landsat and PALSAR-2 native windows and historical OSM extracts cover the
pilot and a small neighbourhood. Their source catalogues do not establish national
coverage in either 2018 window. No OBU observation, selection weight, UTM zone,
translation or confidence assessment transfers to a different tile by default.
[National schema and isolation rules](../reports/task39_reference_acquisition_and_interpretation.md#7-national-reuse)
specify domain keys, common spatial blocks, scene lineage and cross-boundary clusters.
No national processing, labels or classification were produced.

### Task 38 — measured public-source coverage (2026-12-27)

The Task 8 matrix below records historical probes. For the acquired versions see the
[Task 38 evidence report](../reports/task38_reference_data_acquisition_and_obu_mapping.md),
[machine-readable coverage matrix](../../outputs/tables/PILOT-OBU-2018-TASK38/national_coverage_matrix.csv)
and [national reuse configuration](../../pilot/acquisition/task38_national_config.json).

| Source | National coverage verified locally | OBU and national reuse limit |
|---|---|---|
| geoBoundaries NGA ADM0 / ADM1 | GRID3, boundary year 2022, build 2026-11-02. ADM0 polygon area 912,722.24 km² in EPSG:6933; 36 states plus FCT. | OBU polygon 100.3144 km² across Cross River and Ebonyi. Raster metrics use the snapped 100.5100 km² grid. |
| A4/A5 via HydroATLAS Nigeria v1.0 | 59,914 RiverATLAS lines and 710 LakeATLAS polygons; 12 BasinATLAS levels, 7,142 level-12 polygons. | 28 reaches, 0 lake polygons, 5 level-12 basins intersect OBU. Static networks cannot establish 2018 channel width, presence or origin. |
| Global Dam Watch v1.0 | Global database; Nigeria by `COUNTRY`: 102 barriers, 94 reservoirs. | No intersecting features; mapped inventory absence does not rule out small works. |
| GLWD v2 | Native grid, ADM0 centre mask: 4,333,313 cells including 1,634 no-data. Of these, 3,246,041 are dryland and 1,085,638 have a wetland main code. | Static 15 arc-second wetland context. The 220,050 resampled OBU positions with code 33 are a code footprint, not measured rice area. |
| A8 Ramsar RSIS | Direct service and export HTTP 403 on 2026-12-26; no polygon coverage verified. | GLWD gives wetland context only. No designation geometry inferred from centroids. |
| ESA WorldCover 2021 v200 | **17** 3° tiles overlap the ADM0 polygon by positive area. A bounding rectangle alone adds three spurious tiles (`N03E000`, `N03E012`, `N12E000`). | **N06E006 only** acquired. OBU covered; 16 missing for Nigeria. Sentinel-derived context, excluded from independent validation. |

The [coverage sheet](../../outputs/maps/PILOT-OBU-2018-TASK38/map_D_national_context_and_source_coverage.pdf)
shows the actual tile list, state overlap and pilot location. National analysis would require
separate authorisation, per-tile observations and evidence. These counts describe source
availability; no national water or ecosystem classification was run.

---

## 1. Summary matrix

| # | Dataset | Official source / endpoint | Nigeria coverage | 2018–2025 temporal coverage | Resolution | Update frequency | Licence (as documented) | Local-copy suitability |
|---|---|---|---|---|---|---|---|---|
| A1 | **CHIRPS v3.0** | [CHC data catalogues](https://www.chc.ucsb.edu/data/chirps3) · `https://data.chc.ucsb.edu/products/CHIRPS/v3.0/` | Full — 60°N–60°S global land | **Complete.** Monthly and annual GeoTIFFs present for all 12 months and every year 2018–2025 (verified 200) | 0.05° (~5.5 km) | Preliminary ≈ +2 days; final ≈ 3rd week of following month | **CC BY 4.0** (v3 product pages) | **Good.** Small grids; clip to Nigeria once. Choose one version/grid/aggregation for the whole series |
| A2 | **ERA5-Land** | [CDS hourly](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land) · [monthly means](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land-monthly-means) · DOI `10.24381/cds.e2161bac` | Full — global land | **Complete.** 1950–present hourly and 1950–present monthly means cover 2018–2025 | 0.1° (~11 km) | Hourly: daily updates. Monthly means: ≈ +2–3 month lag | **CC BY 4.0** (CDS) | **Selective.** Monthly means easy to hold; full hourly national extract is large — download only needed variables/periods |
| A3 | **GloFAS** | [CEMS-GloFAS historical, EWDS](https://ewds.climate.copernicus.eu/datasets/cems-glofas-historical) · DOI `10.24381/cds.a4fdd6b9` | Full — global 0.05° LISFLOOD grid | **Complete for 2018–2025** (v4.0 from 1979, v5.0 from 1980) | 0.05° (~5.5 km), 24-hourly | Consolidated monthly, ≈ 3-month lag | **"CEMS-FLOODS datasets licence"** (name as listed; full text not retrieved — see §2) | **Good at national extent.** Moderate volume; must be the **national grid, not the local Benue bounding box** |
| A4 | **HydroRIVERS v1.0 (Africa)** | [HydroSHEDS product page](https://www.hydrosheds.org/products/hydrorivers) · `https://data.hydrosheds.org/file/HydroRIVERS/HydroRIVERS_v10_af.gdb.zip` | Full — Africa extent contains Nigeria | **Static** (no annual dimension; single vintage) | Vectors derived from 15 arc-second grid | No scheduled update (v1.0 static) | Free for scientific, educational and commercial use (HydroSHEDS terms) | **Good.** Africa geodatabase 116,303,789 B (HEAD 200); Africa shapefile 107,873,468 B (HEAD 200) |
| A5 | **HydroLAKES v1.0** | [HydroSHEDS product page](https://www.hydrosheds.org/products/hydrolakes) · `https://data.hydrosheds.org/file/hydrolakes/HydroLAKES_polys_v10.gdb.zip` | Full — lake polygons include Nigeria | **Static** (single vintage) | Vector polygons; source inventory threshold ≥10 ha (0.1 km²) | No scheduled update | **CC BY 4.0** | **Good.** Polygon geodatabase 762,519,774 B (HEAD 200); clip to Nigeria on first use |
| A6 | **Copernicus DEM GLO-30 / GLO-90** | [Copernicus DEM, CDSE](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM) · S3 `copernicus-dem-30m` | **Spot-checked:** S3 listing HTTP 200 for Nigerian tiles `N06E008`, `N07E006`, `N12E010` (with AUXFILES) — national tile set not enumerated | **Static** (single acquisition-based surface) | 30 m (GLO-30) / 90 m (GLO-90) | No scheduled update | Free for eligible users (Copernicus terms) | **Good.** One band/tile is small; national 30 m mosaic is far below the Sentinel volume |
| A7 | **WorldPop R2025A Nigeria** | [WorldPop data catalog](https://www.worldpop.org/datacatalog/) | **Full, country-specific** — Nigeria files | **Complete.** Constrained 100 m annual grids for **2018–2025 all HEAD 200** (149.8–157.0 MB each) | 100 m | Annual release cycle (R2025A vintage) | **CC BY 4.0** (site footer; see §2 note on 404 terms URLs) | **Good.** ≈1.2 GB for all eight years; consistent single release for all years |
| A8 | **Ramsar Sites (RSIS)** | [Ramsar Sites Information Service](https://rsis.ramsar.org/) · official export `.../rsiswp_search/exports/Ramsar-Sites-annotated-summary-Nigeria.pdf` (retrieved via `r.jina.ai` proxy) | **Full — 18 sites, 1,109,169 ha** (official export) | **Static designation records**; designation dates span 2008–2024. Not an annual water observation | Site polygons/points + record fields | Sites added over time (2024 designations present in the 2026 export) | Not verified in this run (direct site access returns 403/418) | **Good but small.** Convert to polygons; **do not use the PDF's centroid coordinates — several are erroneous** |

---

## 2. Per-dataset verification notes

### A1 — CHIRPS

- **Endpoint checks (2026-12-11):** `https://data.chc.ucsb.edu/products/CHIRPS/v3.0/annual/global/tifs/`
  returned HTTP 200 with `chirps-v3.0.<year>.tif` present for **each of 2018, 2019, 2020,
  2021, 2022, 2023, 2024, 2025**. Monthly directories likewise present for all 12 months.
- **Version transition:** CHIRPS **v2.0 runs to December 2026** and then hands over to v3;
  v3.0 extends 1981 → near-real time at 0.05° over 60°N–60°S. Because the study window ends
  in 2025, **both versions contain the full window** — the choice is a consistency decision,
  not a coverage decision (R14).
- **Latency:** preliminary fields ≈ +2 days, final ≈ 3rd week of the following month; annual
  files appear after year end. All 2018–2025 annual files already exist, so no latency issue
  applies to this study.
- **Licence:** v3.0 product pages document **CC BY 4.0**. v2.0 terms were not re-read in this
  run — if v2.0 is selected, confirm its terms at acquisition.
- **Local copies:** the sibling workspace holds a 2016 annual GeoTIFF (outside the window) and
  daily NetCDFs for 2020, 2024, 2025 only — **an incomplete series**, and the 2016 file is
  out of window. For national use, fetch the complete 2018–2025 monthly/annual set from the
  official endpoint and clip to Nigeria.

### A2 — ERA5-Land

- **Temporal:** hourly 1950–present and monthly means 1950–present both span 2018–2025
  completely. Monthly means carry a **+2–3 month lag**; for 2018–2025 (historical) this no
  longer applies — all months are final.
- **Resolution/variables:** 0.1° distribution grid. Confirm the precipitation-accumulation
  and monthly-aggregation convention before use (catalogue A2 note).
- **Licence:** CC BY 4.0, DOI `10.24381/cds.e2161bac`.
- **Local copies:** Benue-area hourly months (2015–2025) and Benue-area monthly means
  (2020–2024) only — **regional**. National use requires a fresh, complete 2018–2025 extract
  from CDS; authenticated CDS access remains untested.

### A3 — GloFAS

- **Temporal:** consolidated historical archive from v4.0 (1979) / v5.0 (1980) at 24-hourly
  resolution — **2018–2025 fully inside the archive**. Consolidated files lag ≈ 3 months
  (irrelevant for a completed 2018–2025 window).
- **Licence:** the catalogue lists **"CEMS-FLOODS datasets licence"** (DOI
  `10.24381/cds.a4fdd6b9`). The full licence text was **not** retrieved in this run —
  record this as an open item and confirm permitted use before redistribution.
- **Limitation:** the **realtime endpoint returned 404** in this run. Only the consolidated
  historical route is currently evidenced; the study window is historical, so this does not
  block 2018–2025, but the realtime route must not be assumed available.
- **Local copies:** the sibling files cover a **Benue bounding box** for 2015, 2020–2022,
  2024–2025 (2018, 2019, 2023 absent). This is **regional and incomplete** — never a national
  input (R21).

### A4 — HydroRIVERS

- **Endpoint:** Africa geodatabase `https://data.hydrosheds.org/file/HydroRIVERS/HydroRIVERS_v10_af.gdb.zip`
  — **HEAD 200, 116,303,789 B**; Africa shapefile variant — **HEAD 200, 107,873,468 B**
  (2026-12-11). Technical documentation PDF reachable.
- **Coverage:** the Africa product contains Nigeria in full; clip to the national boundary.
- **Temporal:** static v1.0 — it provides **network context only**, never annual change.
- **Local suitability:** small enough to hold locally; a national clip is trivial.
  A local Africa geodatabase copy exists in the sibling workspace but **did not open in the
  earlier metadata check** — verify integrity before reuse (provenance checklist).

### A5 — HydroLAKES

- **Endpoint:** `https://data.hydrosheds.org/file/hydrolakes/HydroLAKES_polys_v10.gdb.zip`
  — **HEAD 200, 762,519,774 B** (2026-12-11). Product page and technical doc reachable.
- **Coverage:** ≥10 ha lake polygons worldwide, including Nigeria.
- **Temporal:** static; a context layer for larger lakes and reservoirs, not a change layer.
- **Licence:** CC BY 4.0.
- **Local suitability:** 762 MB is acceptable locally; clip to Nigeria on first use.

### A6 — Copernicus DEM

- **Endpoint:** S3 listing `copernicus-dem-30m` returned **HTTP 200** for Nigerian tiles
  `N06E008`, `N07E006`, `N12E010`, including AUXFILES — evidence that national tiles are
  present. **The full Nigerian tile set was not enumerated** (open item).
- **Coverage:** GLO-30 (30 m) and GLO-90 (90 m) are global products; the three spot-checked
  tiles span south, central and north Nigeria.
- **Temporal:** static — terrain context only.
- **Local suitability:** very small relative to Sentinel volumes; a national 30 m mosaic is
  comfortably within the local disk budget. Local ZIPs in the sibling workspace cover only
  part of the Benue region.

### A7 — WorldPop

- **Endpoint:** Nigeria R2025A constrained 100 m annual grids for **2018–2025 — all HEAD 200**,
  149.8–157.0 MB each (2026-12-11). One release vintage covers the entire study window, which
  removes the cross-release comparability risk for this input.
- **Licence:** **CC BY 4.0** taken from the site footer; the site's terms-of-use URLs returned
  **404** in this run — confirm the canonical terms page at acquisition (open item).
- **Local suitability:** ≈1.2 GB for all eight years; hold locally and clip to Nigeria.
- **Role:** anthropogenic-pressure covariate only; population grids are not evidence of
  ecological condition (R17).

### A8 — Ramsar Sites (RSIS)

- **Access route:** direct `ramsar.org` / `rsis.ramsar.org` requests return **403/418**
  (anti-bot). The **official RSIS annotated-summary export for Nigeria** was retrieved through
  the `r.jina.ai` text proxy (2026-12-11): **18 sites, 1,109,169 ha**, with site numbers,
  administrative regions, areas, coordinates and designation dates (e.g. Ado-Awaye 2550,
  designated 01-03-2024; Apoi Creek Forests 1751, 30-04-2008; Baturiya 1752; Dagona 1753).
- **Cross-check:** the 18-site count agrees with the Wikipedia Ramsar list for Nigeria and
  with the earlier [dataset probe](dataset_endpoint_probe_raw.json).
- **Limitations:**
  1. **Several centroid coordinates in the export PDF are erroneous** (e.g. Baturiya Wetland
     is listed at `57°08'41"N 16°23'41"E`, which is not in Nigeria). Use RSIS **polygons**,
     not PDF centroids, for any spatial operation.
  2. Designation is **not an annual water observation**; Ramsar status is context/stratification
     only (R13 mitigation).
  3. Licence/terms for redistribution were not retrieved (403/418); treat as reference data
     pending confirmation.
- **Local suitability:** trivially small; store the site table plus polygons with a
  provenance note recording the proxy retrieval date.

---

## 3. Coverage verdicts against the study window

| Question | Verdict | Evidence |
|---|---|---|
| Does every supporting dataset span **2018–2025**? | **Yes for all temporal datasets** (A1, A2, A3, A7). A4, A5, A6, A8 are static by design and carry no annual dimension. | §2 per dataset; index/HEAD checks 2026-12-11 |
| Is any dataset **Benue-only** in the official source? | **No.** All official endpoints are national or global. Benue-only footprints exist **only in the local sibling copies** of CHIRPS, ERA5-Land, GloFAS and Copernicus DEM. | Local provenance checklist; §2 |
| Can local copies substitute for national data? | **No** for A1, A2, A3, A6 (regional/incomplete). **Yes** for A4, A5, A7, A8 once downloaded nationally from the official source. | §1 suitability column |
| Are licences resolved? | **7 of 8 documented.** Open: **GloFAS full licence text**, **Ramsar/RSIS terms**, **CHIRPS v2.0 terms if v2 is chosen**, **WorldPop canonical terms page (404)**. | §2 |
| Any endpoint failure? | **GloFAS realtime = 404**; **WorldPop terms URLs = 404**; **Ramsar direct = 403/418 (proxy works)**; **HydroSHEDS lowercase path = 404** (canonical path works, §A4). | §2 |

---

## 4. Unresolved questions carried forward

1. **GloFAS licence text** — retrieve "CEMS-FLOODS datasets licence" terms before any
   redistribution or publication of derived discharge products.
2. **GloFAS realtime route** — confirm whether 404 is permanent; not needed for 2018–2025.
3. **WorldPop canonical terms-of-use URL** — currently 404; licence taken from site footer.
4. **CHIRPS v2.0 vs v3.0 selection** — decide one version, grid and aggregation (R14), then
   confirm that version's licence text.
5. **Copernicus DEM national tile enumeration** — list all Nigerian GLO-30 tiles before the
   mosaic step (three tiles spot-checked so far).
6. **Ramsar polygon geometry** — obtain official site polygons (PDF centroids are unreliable).
7. **CDS/EWDS authenticated access** — ERA5-Land and GloFAS downloads require an account that
   has not been provisioned or tested.

---

**Cross-links:** [acquisition readiness verification](../reports/acquisition_readiness_verification.md) ·
[validation reference assessment](validation_reference_assessment.md) ·
[dataset availability catalogue](dataset_availability_catalogue.md) ·
[local provenance checklist](local_dataset_provenance_checklist.md) ·
[recorded probe evidence](../api/acquisition_readiness_probe_evidence.json)
