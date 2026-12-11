# Acquisition Readiness Verification

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018–2025)
**Task:** 8 — read-only acquisition readiness verification and controlled-pilot planning
**Date:** 2026-12-11
**Status:** Verification complete. **No imagery was downloaded.** All results below come from
metadata/API queries only (catalogue counts, STAC item properties, asset listings, dataset
index pages). Every probe was anonymous: no credential, token, key or password was read,
printed, logged or stored at any point.

**Evidence file:** [`../api/acquisition_readiness_probe_evidence.json`](../api/acquisition_readiness_probe_evidence.json)
(recorded probe results, status codes and extracted fields). Prior raw rounds are preserved as
[`copernicus_probe_raw.json`](../api/copernicus_probe_raw.json),
[`copernicus_probe_round3_raw.json`](../api/copernicus_probe_round3_raw.json),
[`copernicus_probe_round5_raw.json`](../api/copernicus_probe_round5_raw.json),
[`copernicus_probe_round6_raw.json`](../api/copernicus_probe_round6_raw.json),
[`copernicus_probe_round7_raw.json`](../api/copernicus_probe_round7_raw.json),
[`copernicus_probe_round8_raw.json`](../api/copernicus_probe_round8_raw.json).

---

## 1. Scope and method

### 1.1 What was verified

| Question | How it was answered | Where reported |
|---|---|---|
| Is Sentinel-2 L2A discoverable for **all eight years** 2018–2025 over Nigeria? | OData `$count` per year and per quarter over the national screening rectangle | §2 |
| Is Sentinel-1 IW GRDH discoverable for all eight years, with seasonal continuity? | OData `$count` per year and per quarter, plus point-level month-by-month probes | §3, §5 |
| Are processing baselines and platforms consistent enough to compare years? | Baseline (`N05xx`) and platform (`S2A/S2B/S2C`, `S1A/S1B/S1C`) counts per year; duplicate-date check | §4 |
| Is metadata discovery the same as asset accessibility? | STAC asset listings with sizes, `Online` flags, anonymous vs authenticated probes | §8 |
| Is the cloud/valid-observation situation workable for a wet-season tropical study? | `cloudCover` / `eo:cloud_cover` statistics for dry vs wet windows at three pilot sites, plus Landsat reference counts | §7 |
| Can the workloads plausibly run locally or on openEO? | Scene byte sizes, national volume arithmetic, openEO capability and credit checks | §9, §10 |

### 1.2 Endpoints used (all accessed 2026-12-11 unless noted)

| Endpoint | URL | Role |
|---|---|---|
| CDSE OData catalogue | `https://catalogue.dataspace.copernicus.eu/odata/v1/Products` | Product counts, names, attributes |
| CDSE STAC search | `https://stac.dataspace.copernicus.eu/v1/search` | Item properties, `eo:cloud_cover`, asset sizes |
| CDSE openEO | `https://openeo.dataspace.copernicus.eu` | Backend/capability/credit discovery |
| USGS LandsatLook STAC | `https://landsatlook.usgs.gov/stac-server/search` | Independent optical reference availability |
| CDSE documentation | `https://documentation.dataspace.copernicus.eu/APIs/openEO/credit_usage.html` | Credit conversion factors (docs accessed 2026-12-09 and 2026-12-11) |

Working query pattern (national screening rectangle, closed ring):

```
https://catalogue.dataspace.copernicus.eu/odata/v1/Products?$count=true&$top=0&$filter=
  OData.CSC.Intersects(area=geography'SRID=4326;POLYGON((2.60 4.20,14.75 4.20,14.75 13.95,2.60 13.95,2.60 4.20)))
  and Collection/Name eq 'SENTINEL-2'
  and Attributes/OData.CSC.StringAttribute/any(a:a/Name eq 'productType' and a/Value eq 'S2MSI2A')
  and ContentDate/Start ge 2018-01-01T00:00:00.000Z and ContentDate/Start lt 2019-01-01T00:00:00.000Z
```

The rectangle 2.60–14.75 °E, 4.20–13.95 °N contains Nigeria (ADM1 bounds 2.693–14.678 °E,
4.270–13.886 °N). **Counts are product–rectangle intersections**, so a scene straddling the
border counts once for Nigeria; they are not deduplicated national footprints (see R20).

### 1.3 Query behaviour and constraints encountered

- **Closed rings required.** An open polygon ring returns `400 geometry contains non-closed
  rings`. All successful counts use the five-vertex closed ring above.
- **Concurrency.** STAC searches beyond ~3–4 concurrent requests trigger WAF `429`. OData
  occasionally times out on concurrent long queries; a sequential retry succeeds. All counts
  below completed with retries and zero remaining errors (except the two noted timeouts in §4).
- **`$select` inside `$expand` returns 400** on this OData service; `$expand=Attributes`
  alone works and is how `cloudCover` and `processorVersion` were read.
- **Anonymous access is sufficient for discovery.** Catalogue, STAC metadata, asset listings
  and sizes are all readable without credentials (§8).

---

## 2. Sentinel-2 L2A coverage, all eight years

Annual and quarterly product counts over the national rectangle (`S2MSI2A`):

| Year | Q1 | Q2 | Q3 | Q4 | **Year total** |
|---|---|---|---|---|---|
| 2018 | 4,904 | 5,005 | 5,034 | 5,042 | **19,985** |
| 2019 | 5,030 | 5,045 | 5,135 | 4,936 | **20,146** |
| 2020 | 4,964 | 5,116 | 5,073 | 4,797 | **19,950** |
| 2021 | 4,908 | 4,956 | 5,033 | 4,947 | **19,844** |
| 2022 | 4,894 | 4,951 | 5,076 | 4,926 | **19,847** |
| 2023 | 4,914 | 5,006 | 5,021 | 4,872 | **19,813** |
| 2024 | 4,886 | 4,951 | 5,073 | 5,853 | **20,763** |
| 2025 | 5,266 | 7,554 | 7,426 | 7,671 | **27,917** |
| **Total** | | | | | **168,265** |

**Findings**

- **Coverage exists in every quarter of every year.** There is no year, season or quarter
  with a discovery gap. The 2018–2023 series is remarkably flat (19,813–20,146 products/yr,
  ±1 %), which is a favourable basis for year-to-year comparison.
- **2024 Q4 and all of 2025 are higher** (20,763 and 27,917). §4 shows this is the Sentinel-2C
  third satellite plus a uniform processing baseline — **not** duplicated reprocessing.
- Counts are product–rectangle intersections across **179 distinct MGRS tiles** (June 2024,
  §6), so national scene counts are tile-level counts, not unique acquisition dates.

---

## 3. Sentinel-1 IW GRDH coverage, all eight years

| Year | Q1 | Q2 | Q3 | Q4 | **Year total** |
|---|---|---|---|---|---|
| 2018 | 517 | 537 | 564 | 563 | **2,181** |
| 2019 | 534 | 532 | 553 | 563 | **2,182** |
| 2020 | 544 | 549 | 570 | 553 | **2,216** |
| 2021 | 537 | 560 | 541 | 589 | **2,227** |
| 2022 | 507 | 537 | 567 | 562 | **2,173** |
| 2023 | 550 | 568 | 580 | 555 | **2,253** |
| 2024 | 484 | 536 | 537 | 558 | **2,115** |
| 2025 | 576 | 624 | 573 | 537 | **2,310** |
| **Total** | | | | | **17,657** |

**Findings**

- **No seasonal blackout anywhere.** Every quarter of every year carries 484–624 products.
  The slight Q3 dip in some years (e.g. 2024 Q1 484) is within normal scheduling variation.
  This matters because SAR is the planned backbone for wet-season observation (§7).
- **Platform continuity changes:** S1A + S1B through 2021, S1A-only 2022–2024 (S1B ended
  August 2022), S1A + **S1C** in 2025 (203 products). S1D (launched November 2025) contributes
  no products yet. Cadence is therefore not identical across years and must be handled as an
  explicit methodological variable (R18).

---

## 4. Processing baseline and platform consistency

### 4.1 Sentinel-2 processing baseline by year

| Year | N0400 | N0500 | N0510 | N0511 | Note |
|---|---|---|---|---|---|
| 2018 | 0 | **19,985** | 0 | 0 | single baseline |
| 2019 | 0 | (timeout on recount; 2018 and 2020 both ~all N0500) | 0 | 0 | single baseline expected |
| 2020 | 0 | 19,918 | 32 | 0 | essentially single baseline |
| 2021 | 0 | (timeout on recount) | 0 | 0 | single baseline expected |
| 2022 | **51** | 0 | **19,796** | 0 | baseline transition |
| 2023 | 0 | 0 | **19,740** | 54 | baseline transition |
| 2024 | 0 | 0 | 11,042 | **9,721** | mixed baselines within one year |
| 2025 | 0 | 0 | 0 | **27,917** | single baseline |

Two annual counts (2019 N0500, 2021 N0500) timed out on retry and are recorded as such rather
than re-issued repeatedly; neighbouring years are unambiguously N0500-dominant, and this does
not affect any conclusion below. **This is the only incomplete count in the verification.**

### 4.2 Platform mix by year

| Year | S2A | S2B | S2C | S1A | S1B | S1C |
|---|---|---|---|---|---|---|
| 2018 | 9,962 | 10,023 | 0 | 1,865 | 316 | 0 |
| 2019 | 10,170 | 9,976 | 0 | 1,900 | 282 | 0 |
| 2020 | 9,930 | 10,020 | 0 | 1,915 | 301 | 0 |
| 2021 | 9,890 | 9,954 | 0 | 1,935 | 292 | 0 |
| 2022 | 9,844 | 10,003 | 0 | 2,173 | **0** | 0 |
| 2023 | 9,823 | 9,990 | 0 | 2,253 | **0** | 0 |
| 2024 | 9,980 | 9,854 | **929** | 2,115 | **0** | 0 |
| 2025 | 8,596 | 10,013 | **9,308** | 2,107 | **0** | **203** |

### 4.3 Why 2025 is higher — duplicate check

| Check | Result |
|---|---|
| 2025 Q2 total | 7,554 |
| 2025 Q2 by baseline | N0511 = 7,554; N0510 = 0; N0500 = 0 |
| 2025 Q2 by platform | S2A 2,568 + S2B 2,496 + S2C 2,490 = 7,554 |
| Tile `T32NMM`, 2025 Q2 | 27 products on **27 distinct sensing dates**, all N0511 |
| 2018 Q1 by baseline | N0500 = 4,904 (single baseline) |

**Conclusion:** the 2025 increase is **the S2C third satellite entering the constellation**
(2,490 of 7,554 Q2 products) on top of S2A + S2B, with a uniform N0511 baseline. There is no
duplicate-date reprocessing. The 2024 increase is likewise partly S2C (929 products) plus a
within-year baseline mix (N0510 + N0511).

**Implication for the primary series (R18):** a single fixed method across 2018–2025 will
span three processing baselines (N0500 → N0510 → N0511) and up to three platforms. The method
must record product version and sensor per observation, harmonise across baselines, and use
fixed observation/quality rules with valid-area tracking. The pilot must test whether
baseline/platform differences are small enough to ignore or require explicit harmonisation.

---

## 5. Point-level continuity (16 probe sites)

Sixteen points span the country (coordinates in the evidence file). These are **metadata
discovery probes**, not downloads.

### 5.1 Sentinel-1, month by month, 2018-01 → 2025-12

- **All 16 sites have S1 acquisitions in every month of all eight years**, with exactly two
  exceptions: **BIR, June 2025 and July 2025**.
- Longest inter-acquisition gaps: **BIR 84 days** (2025-05-23 → 2025-08-15), **OYA 36 days**
  (2024-01-10 → 2024-02-15); all other sites ≤ 24 days.
- Typical quarterly site-month counts: min ~1–2, median 3, max 5–7 acquisitions per month.
- Platform timeline at the points: S1A+S1B in 2018; S1A-only 2019–2024 (S1B national products
  exist only through 2021 — 282 products in 2019 on **89 distinct sensing dates**, a ~6-day
  cadence); S1A+S1C in 2025 (NGU, YOL, NGA).

### 5.2 The BIR gap is local, not a blackout

| Probe | Result |
|---|---|
| 1° box around BIR, Jun–Aug 2025 | 18 DV products exist in the box |
| Grid at latitude 12.45 °N, summer 2025 | lon 3.0 = 4 products, **lon 4.5 = 0**, lon 6.0+ = 5 |
| Cardinal points N/W/E/NE of BIR, summer 2025 | **0 products** |
| Same cardinal points, summer 2024 | 5 products each |
| Sentinel-2 at BIR, same box | 2024 = 74, 2025 = 102 products — unaffected |

**Conclusion:** a **swath/orbit-local gap** in mid-2025 around BIR (4.20 °E, 12.45 °N), not a
national, seasonal or mission-level outage. Sentinel-2 coverage at the same location is
unaffected. The pilot design must still include a missing-observation rule (R8) because such
local gaps do occur.

### 5.3 Sentinel-2, four two-year windows per site (64/64 queries completed)

- **Zero months at any site in any window: none.** Every site-month from 2018–2025 has at
  least one L2A product.
- Longest inter-acquisition gap at a point: **5–10 days**.
- Structure varies by site, which the method must not conflate:

| Pattern | Example | Rows / distinct dates | Interpretation |
|---|---|---|---|
| Single orbit | OBU 2018 | 73 / 72, orbit R036, gaps ≤5 d | one revisit stream |
| Dual orbit | ADO 2018 | 144 / 144, R079 + R122, gaps 2–3 d | two orbits interleave |
| Dual tile overlap | JOS 2018 | 144 / 72, tiles T32PMR + T32PMS | same date counted twice (two tiles) |

The JOS row is the concrete illustration of R20: **row counts overstate distinct observations**
whenever a point lies in a tile overlap. Deduplication by (date, orbit) is mandatory.

---

## 6. Tile and orbit footprint (national sizing input)

June 2024, national rectangle, S2 L2A:

| Metric | Value |
|---|---|
| Products in the month | 1,644 |
| **Distinct MGRS tiles** | **179** |
| Distinct relative orbits | 7 |
| UTM zones touched | T31, T32, T33 |

**179 tiles is the footprint for a single month.** The full-national tile set over eight years
is at least this large (tile sets shift with orbit and latitude). Any local route must be
planned against this footprint, not against a handful of pilot tiles.

---

## 7. Cloud cover and usable-observation evidence

### 7.1 Where cloud metadata lives

- **OData:** `$expand=Attributes` returns `cloudCover`, `processorVersion`, `tileId`,
  `platformSerialIdentifier`, `relativeOrbitNumber`, `orbitNumber`, `datastripId`,
  `productGroupId`, `operationalMode`. (`$select` inside `$expand` → 400.)
- **STAC:** `properties.eo:cloud_cover` plus per-asset `file:size`.

### 7.2 Dry vs wet windows at the three pilot sites

All probed scenes had `Online = true`.

| Site | Window | Scenes | ≤40 % cloud | ≤20 % cloud | Median cloud |
|---|---|---|---|---|---|
| OBU (humid south) | 2018 dry (Jan–Mar) | 11 | 7 | 4 | 28.3 % |
| OBU | **2018 wet (Jul–Oct)** | 17 | **0** | **0** | **93.6 %** |
| OBU | 2025 dry | 12 | 5 | 2 | 43.1 % |
| OBU | **2025 wet** | 27 | **0** | **0** | **98.1 %** |
| LOK (central) | 2018 dry | 12 | 8 | 6 | 28.5 % |
| LOK | **2018 wet** | 19 | **0** | **0** | **85.0 %** |
| LOK | 2025 dry | 12 | 7 | 7 | 18.2 % |
| NGU (drier north) | 2025 wet | — | **11** | — | ~50 % |

**The central finding:** in the humid south, the wet season yields **zero scenes at or below
40 % cloud** in both 2018 and 2025, with median cloud cover of 85–98 %. The dry season yields
4–8 scenes at or below 20 % at all three sites. The drier north is materially better even in
the wet season (11 scenes ≤40 % at NGU in 2025).

### 7.3 Independent optical reference (Landsat 8/9 SR, ≤20 % cloud)

| Site | 2018 dry | 2018 wet | 2025 dry | 2025 wet |
|---|---|---|---|---|
| OBU | 4 scenes, **0 clear** | 6 scenes, **0 clear** | 7 scenes, 2 clear | 11 scenes, 1 clear |
| LOK | 6 scenes, 5 clear | 12 scenes, **0 clear** | 16 scenes, 11 clear | 22 scenes, 4 clear |
| NGU | 4 scenes, 3 clear | 5 scenes, 2 clear | 7 scenes, 7 clear | 11 scenes, 4 clear |

**Consequence for design:** independent optical reference is **sparse to absent in the
humid-south wet season**. Optical-only validation of wet-season extent is not viable there;
the design must be **SAR-led for wet-season observation**, with optical used where clear
scenes exist (dry season, and the north). This is recorded in the
[validation reference assessment](../datasets/validation_reference_assessment.md).

### 7.4 What this means for the primary series (R8)

- A single cloud threshold applied uniformly will produce **strongly uneven seasonal support**:
  wet-season southern annual composites may rest on very few clear optical observations.
- The method must therefore (a) apply common cloud/shadow and observation-count rules across
  all eight years, (b) mask and report insufficient-observation areas rather than interpolating
  them silently, and (c) treat Sentinel-1 as the wet-season backbone (with the SAR vegetation-
  limitation caveat, R9).
- Because the cloud statistics above are from **three sites in four windows**, they are
  indicative, not national. The pilot must measure usable-observation counts over the three
  pilot areas before thresholds are fixed.

---

## 8. Metadata discovery vs asset accessibility

| Property | Result |
|---|---|
| Catalogue metadata (names, dates, attributes) | Readable anonymously |
| STAC item properties and `eo:cloud_cover` | Readable anonymously |
| Asset listings and byte sizes | Readable anonymously |
| `Online` flag on probed products | `true` for all probed scenes |
| **Authenticated asset download (CDSE token endpoint)** | **401 `invalid_client` without credentials** |
| Quotas (docs, 2026-12-09/11) | openEO 10,000 credits/month; direct HTTP COG 50,000 requests/month; token valid 10 min |

**Interpretation (R12):** catalogue success alone does **not** grant execution or download
access. Discovery is verified; **asset accessibility is not** — authenticated access was
deliberately never attempted with credentials, so the working assumption for the pilot is
"access requires an authorised account, entitlement and quota check on day one of acquisition".

---

## 9. Processing capacity assessment

### 9.1 Observed asset sizes (STAC `file:size`, 2026-12-11)

| Product | Assets | Total bytes | Largest components |
|---|---|---|---|
| S2 L2A scene (`S2B_MSIL2A_20250128T094149_N0511_R036_T32NMM`) | 43 | **2.39 GB** | Product (SAFE) 1.199 GB; TCI_10m 135 MB; B08_10m 135 MB; B03 120 MB; B04 118 MB; B02 115 MB |
| S1 IW GRD COG (`S1A_IW_GRDH_1SDV_20250130T174537_..._COG`) | 11 | **2.44 GB** | Product 1.219 GB; vv 646 MB; vh 566 MB |

### 9.2 National volume arithmetic (order of magnitude only)

| Route | Basis | Estimate |
|---|---|---|
| Full S2 L2A archive, 2018–2025 | 168,265 products × 2.39 GB | **≈ 402 TB** |
| Full S1 GRD archive, 2018–2025 | 17,657 products × 2.44 GB | **≈ 43 TB** |
| **Combined full archive** | | **≈ 445 TB** |
| Band-subset S2 (B04, B08, B11, B12, SCL only; ~0.3–0.4 GB/scene inferred from observed band sizes) | 168,265 × ~0.35 GB | **≈ 55–70 TB** |
| **Local free disk at the initial audit** | [requirements inventory](../reports/requirements_inventory.md) | **124.4 GB** of 237.3 GB |

**Conclusion:** a national archive is infeasible locally by a factor of ~3,600× (full) or
~500× (band subset) against free disk. This confirms the existing exclusion of a national
download (R11) with hard numbers. Even staging **one month nationally** (1,644 S2 products)
at full product size is ≈ 3.9 TB — roughly 31× the free disk. Local processing must therefore
be **windowed, streamed and bounded** (pilot tiles only), never archive-building.

### 9.3 What the pilot must measure locally

Transfer volume, peak disk and memory, runtime, intermediate storage, resume/retry behaviour,
and output sizes — for bounded tile/season windows only. Disk must be re-checked immediately
before the pilot (124.4 GB was the audit-time figure).

---

## 10. openEO / cloud route readiness

| Check | Result |
|---|---|
| API version | **1.2.0** |
| Backend | `0.75.0a1.dev20261206+492` |
| Billing | credits |
| Collections needed | `SENTINEL2_L2A` ✔ present; `SENTINEL1_GRD` ✔ present (SAR-backscatter compatible) |
| Processes needed | `load_collection`, `filter_bbox`, `filter_temporal`, `filter_bands`, `aggregate_temporal`, `reduce_dimension`, **`sar_backscatter`**, `save_result`, `load_stac` — **all present** |
| Free allowance | 10,000 credits/month (20,000 on collaborative accounts) |
| Cost examples (CDSE docs, March 2026 factors) | sync request = 7 credits; batch job fixed = 2 credits; example 10 ha NDWI series = **8.2 credits** (3.9 compute + 2.3 CPU + 2 storage) |
| Vendor guidance | start at 10 ha at 10 m resolution |

**Interpretation:** the cloud route is technically capable of the planned workloads
(Sentinel-1 backscatter and Sentinel-2 optical composites both supported), and credit
economics are measurable in advance. Whether 10,000 credits/month covers a national workload
is **unknown and must be measured in the pilot**, not assumed — a 10 ha example at 8.2 credits
does not extrapolate linearly to 179 tiles × 8 years without a measured rate.

---

## 11. Limitations and unresolved questions

### Limitations of this verification

1. **Discovery only.** Nothing here proves download, execution or entitlement. Authenticated
   access remains untested by design (§8).
2. **Counts are rectangle intersections**, not deduplicated national footprints (R20); tile
   overlap inflates row counts (JOS example, §5.3).
3. **Two annual baseline counts timed out** (2019 N0500, 2021 N0500) and were not re-issued
   indefinitely; neighbouring years are unambiguous (§4.1).
4. **Cloud statistics cover three sites × four windows**, not the national territory; they are
   indicative for design, not a national climatology (§7).
5. **Point probes use single coordinates**, so they characterise local revisit, not area-wide
   usable coverage.
6. **Volume estimates are arithmetic**, not measured transfers; actual sizes vary by product
   and platform (§9.2).
7. **S1D has no products yet** (launched November 2025), so 2026 onward cadence is unknown.

### Unresolved questions carried into the pilot

| # | Question | How the pilot answers it |
|---|---|---|
| Q1 | Does CDSE asset access work with an authorised account, and at what quota? | Day-one token and one-asset download test (approval-gated) |
| Q2 | Are N0500/N0510/N0511 differences negligible for the indices used? | Run the same index on all three baselines for one overlapping date/area |
| Q3 | How many usable (cloud ≤ threshold) observations exist per pilot area per season? | Count during pilot, before thresholds are fixed |
| Q4 | What is the actual openEO credit burn rate for the pilot workload? | Record credits per job for identical local/cloud workloads |
| Q5 | What local disk/RAM peak does one tile-season need? | Instrumented local run |
| Q6 | Is SAR alone sufficient for wet-season extent in the humid south? | Compare SAR-derived extent against sparse optical reference |
| Q7 | Does the BIR-style local swath gap recur, and does the missing-observation rule handle it? | Re-run point probe at pilot stage for chosen AOIs |
| Q8 | Do GloFAS realtime and WorldPop terms-of-use URLs resolve? | Re-check at acquisition (both currently 404; see [national coverage matrix](../datasets/national_coverage_matrix.md)) |

---

## 12. Evidence index

| Evidence | File / link | Access date |
|---|---|---|
| Recorded Task-8 probe results | [`../api/acquisition_readiness_probe_evidence.json`](../api/acquisition_readiness_probe_evidence.json) | 2026-12-11 |
| Prior CDSE probe rounds (raw) | [`../api/copernicus_probe_round*_raw.json`](../api/copernicus_probe_raw.json) | 2026-12-09 |
| API/endpoint status matrix | [`../api/copernicus_api_readiness.md`](../api/copernicus_api_readiness.md) | 2026-12-09 |
| Eight supporting datasets | [`../datasets/national_coverage_matrix.md`](../datasets/national_coverage_matrix.md) | 2026-12-11 |
| Validation references | [`../datasets/validation_reference_assessment.md`](../datasets/validation_reference_assessment.md) | 2026-12-11 |
| Pilot design | [`controlled_pilot_design.md`](controlled_pilot_design.md) | 2026-12-11 |
| Risk and decision updates | [`acquisition_stage_risk_updates.md`](acquisition_stage_risk_updates.md) | 2026-12-11 |
| Disk/RAM baseline | [`requirements_inventory.md`](requirements_inventory.md) | 2026-12-09 |

---

**Readiness conclusion:** see the final status in
[`acquisition_stage_risk_updates.md`](acquisition_stage_risk_updates.md) §6.
