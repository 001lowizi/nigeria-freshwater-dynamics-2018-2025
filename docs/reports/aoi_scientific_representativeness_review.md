# AOI Scientific Representativeness Review

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018–2025)
**Task:** 10 — scientific review of the three proposed pilot AOIs, including administrative
boundary provenance
**Date:** 2026-12-11
**Status:** Task 10 read-only review. The researcher's subsequent **G1 geometry, site-name and
national-containment approvals** are recorded in the
[Task 11 register](researcher_approval_register.md#2-task-10-approvals-and-pilot-scope). The
findings and limitations below are retained, including the tentative OBU state split. The
geometries did not change and pilot execution is not authorised.

**Evidence classes used throughout:** **[V] Verified evidence** (read directly from a cited
source) · **[I] Interpretation** (reasoning over the evidence) · **[R] Recommendation** ·
**[U] Unresolved** · **[A] Researcher approval required**.

**Companion deliverables:** [pilot AOI proposals](../datasets/pilot_aoi_proposals.md) ·
[pre-pilot documentation reconciliation](pre_pilot_documentation_reconciliation.md) ·
[Sentinel-1 methodology decision note](sentinel1_methodology_decision_note.md) ·
[pilot workload manifest proposal](../datasets/pilot_workload_manifest_proposal.md) ·
[pre-pilot gate checklist](pre_pilot_gate_checklist.md)

---

## 1. Scope, method and evidence base

### 1.1 What was reviewed

- [Pilot AOI proposals](../datasets/pilot_aoi_proposals.md) (Task 9 — geometries, construction
  rule, tile membership, stated limitations).
- [Controlled pilot design](controlled_pilot_design.md) §2 (stratum rationale),
  [acquisition readiness verification](acquisition_readiness_verification.md) §5–§7 (probe-site
  evidence), [validation reference assessment](../datasets/validation_reference_assessment.md)
  §2/§5 (Landsat reference, seasonal observability), [decision log](decision_log.md) P1–P9,
  [risk register](methodological_risk_register.md) R8/R9/R18/R20, and the
  [provenance checklist](../datasets/local_dataset_provenance_checklist.md) (boundary row).

### 1.2 External reference sources used (all accessed 2026-12-11; metadata/reference only)

| Source | Used for | URL |
|---|---|---|
| Wikipedia — Obubra | OBU setting, town location, climate/economy description | `https://en.wikipedia.org/wiki/Obubra` |
| Wikipedia — Lokoja | LOK setting, confluence, WMO 1991–2020 normals (1,252.1 mm/yr) | `https://en.wikipedia.org/wiki/Lokoja` |
| Wikipedia — Nguru, Nigeria | NGU setting, WMO normals (523.1 mm/yr; Jan–Mar 0.0 mm), wetland context | `https://en.wikipedia.org/wiki/Nguru,_Nigeria` |
| Wikipedia — Hadejia River | Hadejia–Nguru wetlands, dams/regulation context | `https://en.wikipedia.org/wiki/Hadejia_River` |
| OpenStreetMap (Overpass API) | **Feature counts and names only** of water features intersecting each AOI bbox | data © OpenStreetMap contributors, **ODbL**; queried via the `maps.mail.ru` public mirror (the primary `overpass-api.de` endpoint refused this host — see §9) |
| geoBoundaries pinned metadata | ADM1 boundary provenance (§7) | `https://media.githubusercontent.com/media/wmgeolab/geoBoundaries/9469f09/releaseData/gbOpen/NGA/ADM1/geoBoundaries-NGA-ADM1-metaData.json` |
| HDX API (COD-AB Nigeria) | Authoritative alternative boundary (§7) | `https://data.humdata.org/dataset/cod-ab-nga` (metadata via `package_show?id=cod-ab-nga`) |
| ESA — Sentinel-1 mission page | Mission facts for the companion methodology note | `https://www.esa.int/Applications/Observing_the_Earth/Copernicus/Sentinel-1` |

**Not used:** any Sentinel imagery, any raster/reference dataset download, any authenticated
endpoint. Where a claim could only be settled by inspecting imagery or downloading a dataset,
it is recorded as **[U] unresolved**, not assumed.

---

## 2. Identification of the three site codes **[I]**

The repository documents never expand the codes OBU / LOK / NGU. Matching the probe
coordinates against public gazetteer coordinates gives a high-confidence identification:

| Code | Probe centre | Matching place | State | Confidence |
|---|---|---|---|---|
| OBU | 8.33 °E, 6.08 °N | **Obubra** (town and LGA), wiki coords 6°05′0″N 8°20′0″E = 6.0833, 8.3333 | Cross River | High — sub-km match |
| LOK | 6.74 °E, 7.80 °N | **Lokoja** ("The Confluence Town"), wiki coords 7.8023 °N, 6.7333 °E | Kogi | High — sub-km match |
| NGU | 10.46 °E, 12.88 °N | **Nguru** (town and LGA), wiki coords 12°52′45″N 10°27′09″E = 12.8792, 10.4525 | Yobe | High — ~1 km match |

**[U]** The expansion is inference from coordinates, not a documented project fact.
**[R]** Record the expansions in the manifest (done in the
[workload manifest proposal](../datasets/pilot_workload_manifest_proposal.md)) so site codes
cannot later be misread; **[A]** researcher to confirm the names.

---

## 3. AOI OBU — humid southern Nigeria

Geometry as proposed: centre 8.330000 °E, 6.080000 °N, 10 km × 10 km in EPSG:32632, bbox
8.284757–8.375235 °E, 6.034714–6.125283 °N, single MGRS tile **T32NMM**
([proposal §2](../datasets/pilot_aoi_proposals.md)).

### 3.1 Ecological and hydrological setting **[V]/[I]**

- **[V]** Obubra is a town and LGA of Cross River State; the name derives from "Obubra main
  village at the bank of the Cross river" (Wikipedia, accessed 2026-12-11). The LGA is
  "heavily forested", mean humidity ≈70 %, with persistent heavy rain in the wet season;
  fishing and rice/oil-palm agriculture are major livelihoods (same source).
- **[V]** Local OSM mapping inside the AOI contains: a river way named **"Cross"**, a river
  relation **"Cross river"**, a waterbody relation **"Cross River"**, a stream named
  **"Achara"**, three unnamed streams and one unnamed waterbody relation — **8 mapped water
  features in total** (Overpass query of the exact AOI bbox, counts/names only, 2026-12-11).
- **[I]** The AOI therefore sits on the **Cross River channel itself plus tributary streams** —
  a lotic, forest-zone freshwater context in the humid south.

### 3.2 Freshwater significance and defensibility **[I]/[R]**

- **[I]** Defensible as the **humid-south stratum representative**: it is the deliberate
  hardest-optical case (wet-season median cloud 93.6 % in 2018 and 98.1 % in 2025, **0 scenes
  ≤40 % cloud** in Jul–Oct of both years — [verification §7.2](acquisition_readiness_verification.md)),
  and it contains a major Nigerian river reach, not a convenience point.
- **[R]** **Retain.** No revision needed: the stratum, the construction rule and the tile are
  all sound, and the geometry must not change (Task 10 restriction).

### 3.3 Value as a classification challenge **[I]**

- Stresses exactly what the pilot must prove: SAR-led wet-season observation where optical
  fails ([validation assessment §5](../datasets/validation_reference_assessment.md)).
- Mixed forest/agriculture/urban mosaic with a large river → turbid-water, flooded-vegetation
  and bank-vegetation confusion cases; the hardest of the three for water/non-water separation.

### 3.4 Geometry appropriateness **[V]**

- 100 km² projected, geodesic 100.07 km² (±0.07 %), 100 % inside the Nigeria ADM1 union,
  entirely within UTM zone 32N, single-tile staging (all five probe points returned T32NMM).
- **[V] new finding:** against the local geoBoundaries/GRID3 ADM1 file, the cell is **not
  wholly within one state**: **84.2 % Cross River, 15.8 % Ebonyi** (read-only geometry check,
  2026-12-11). The cell sits ≈58.5 km inside the national border (per the same file).
- **[I]** The state straddle is irrelevant to the *science* (freshwater does not follow admin
  borders; the stratum is unaffected; Nigeria containment holds with a ~58 km margin, far
  beyond any simplification error). It matters only for any later **state-level reporting or
  stratification**, where an ADM1-crossing cell must be flagged.
- **[U]** Whether the straddle is real or a simplification artefact of this boundary file is
  unverified — see §7.

### 3.5 Limitations **[I]/[U]**

1. OBU town lies inside the cell (built-up sub-pixel confounder) — consistent with the other
   two cells, which also contain towns (LOK, NGU), so the confounder is *comparable*, not
   unique.
2. OSM mapping inside the cell is sparse (8 features); unmapped small streams are likely.
   Absence of mapped features is **not** evidence of absence of water.
3. No imagery was inspected (prohibited) — actual water extent/permanence in-cell is **[U]**
   until Workload A runs.

---

## 4. AOI LOK — central floodplain / confluence

Geometry as proposed: centre 6.740000 °E, 7.800000 °N, bbox 6.694437–6.785553 °E,
7.754564–7.845434 °N, **dual tile T32NKP + T31NHJ**
([proposal §3](../datasets/pilot_aoi_proposals.md)).

### 4.1 Ecological and hydrological setting **[V]/[I]**

- **[V]** Lokoja, capital of Kogi State, "lies at the confluence of the Niger and Benue
  rivers"; WMO 1991–2020 normals (via Wikipedia, accessed 2026-12-11): **1,252.1 mm/yr**,
  pronounced wet season Jul–Oct (Sep 225.9 mm), Köppen Aw (tropical wet-and-dry savanna).
- **[V]** Inside the AOI, OSM maps **both** named river channels — ways "Le Niger" and
  "Benué" plus river relations "Niger" and "Benué" — together with "Meme River", six wetland
  ways, ≈20 standing-water ways and ≈16 streams/unnamed rivers: **53 mapped water features**,
  by far the richest of the three cells (Overpass, counts/names only, 2026-12-11).
- **[I]** Both trunk rivers being mapped *inside* the cell places the **Niger–Benue confluence
  within or immediately at the cell boundary** — the single most iconic inland freshwater
  feature in Nigeria. Exact confluence-point geometry was not independently surveyed **[U]**.

### 4.2 Freshwater significance and defensibility **[I]/[R]**

- **[I]** Defensible as the **central stratum representative**: a floodplain/confluence system
  with a strong seasonal flood pulse on two great rivers, intermediate climate (1,252 mm/yr),
  and the transitional optical case (wet 2018 median 85 %, 0 scenes ≤40 %; dry 2025 well
  supplied — 7 scenes ≤20 %).
- **[R]** **Retain.** No geometry change. The dual-tile staging consequence is handled in the
  [workload manifest proposal](../datasets/pilot_workload_manifest_proposal.md), not by
  changing the AOI.

### 4.3 Value as a classification challenge **[I]**

- The mixed optical/SAR cell: exercises the season-dependent sensor rule on the same data that
  will later carry the national method.
- Confluence water is seasonally extensive, sediment-laden and bordered by wetlands/urban
  land — a realistic stress test for the water index and the SAR composite together.

### 4.4 Geometry appropriateness **[V]**

- 100 km² projected (geodesic 99.93 km²), **100 % within Kogi State**, ≈271 km inside the
  national border, ≈19.9 km from the nearest state border (local ADM1 check, 2026-12-11).
- **[I]** The 10 km cell samples the **confluence margin**, not the floodplain system: seasonal
  inundation extends far beyond the cell. This is acceptable for a *classification pilot* (the
  cell is a test bed, not an ecosystem unit) but forbids ecosystem-level inference from it.

### 4.5 Limitations **[I]/[U]**

1. Dual-tile overlap (must be resolved in the manifest — see companion document).
2. Lokoja town inside the cell (urban confounder, cf. OBU).
3. Floodplain dynamics only partially captured at 10 km scale **[I]** — no change-detection
   claim about the confluence system may rest on this cell alone.
4. In-cell water extent/permanence unverified without imagery **[U]** (deferred to Workload A).

---

## 5. AOI NGU — drier northern Nigeria

Geometry as proposed: centre 10.460000 °E, 12.880000 °N, bbox 10.413676–10.506341 °E,
12.834541–12.925453 °N, single MGRS tile **T32PPV**
([proposal §4](../datasets/pilot_aoi_proposals.md)).

### 5.1 Ecological and hydrological setting **[V]/[I]**

- **[V]** Nguru is a town and LGA of Yobe State "near the Hadejia River"; the area contains
  "the protected **Hadejia-Nguru wetlands** of Nguru Lake" and semi-desert sand dunes
  (Wikipedia, accessed 2026-12-11). WMO 1991–2020 normals via the same source:
  **523.1 mm/yr**, with **0.0 mm in January, February and March** — an extreme, reliable dry
  season; mean annual humidity ≈36 %.
- **[V]** Inside the AOI, OSM maps a wetland relation named **"Hadejia-Nguru"**, four standing-
  water ways and one unnamed wetland — **6 mapped features**; no river channel way is mapped
  inside the cell (Overpass, counts/names only, 2026-12-11).
- **[I]** The cell sits in the **Hadejia–Nguru seasonal wetland complex** — one of northern
  Nigeria's major inland freshwater systems — but the Hadejia channel itself is not mapped
  within the cell; either it lies just outside or OSM under-maps it **[U]**.

### 5.2 Freshwater significance and defensibility **[I]/[R]**

- **[I]** Defensible as the **drier-north stratum representative**: Sahelian seasonal wetland
  (523 mm/yr, 0 mm Jan–Mar) with a documented protected wetland relation intersecting the
  cell, and the best optical supply of the three (2025 wet: 11 scenes ≤40 %; 2025 dry: 7/7
  clear Landsat — [verification §7.2](acquisition_readiness_verification.md),
  [validation assessment §2](../datasets/validation_reference_assessment.md)).
- **[R]** **Retain.** No geometry change. Two caveats travel with it (§5.4).

### 5.3 Value as a classification challenge **[I]**

- The optical-viable control case: establishes the upper bound of route capability when supply
  is not limiting, and the seasonal wetland drying cycle (flooded → dry lakebed/wetland) is a
  first-class change signal for 2018 vs 2025 comparison.

### 5.4 Geometry appropriateness and limitations **[V]/[I]/[U]**

- **[V]** 100 km² projected (geodesic 100.02 km²), **100 % within Yobe State**, ≈42.4 km
  inside the national border (Niger Republic side, per the local ADM1 file) and only
  **≈0.6 km from the nearest internal state border** (local ADM1 check, 2026-12-11).
- **[I]** Proximity to an international border is acceptable for the pilot (Nigeria
  containment holds with a 42 km margin), but any future Sahelian cross-border interpretation
  must be labelled as context, not measurement.
- **[I]** The wetland's protected status and Ramsar relationship are **[U]**: the Ramsar
  polygon question is open item **V5** in the [approval register](researcher_approval_register.md);
  centroid coordinates in the RSIS text export are known to be unreliable
  ([validation assessment §3.2](../datasets/validation_reference_assessment.md)).
- **[U]** In-cell water extent/permanence and the exact Hadejia channel position require
  imagery or a boundary/ hydrography dataset that was **not** downloaded (Task 10 restriction).

---

## 6. Cross-AOI comparison — the four representativeness types

Geographic separation alone is **not** evidence of representativeness. Assessed separately:

| Dimension | OBU (humid south) | LOK (central) | NGU (drier north) | Adequate? |
|---|---|---|---|---|
| **Climatic** | Forest-humid: ≈70 % humidity, prolonged wet season; wet-season optical blackout 93–98 % | Aw savanna: 1,252.1 mm/yr, wet Jul–Oct | Sahel: 523.1 mm/yr, 0 mm Jan–Mar | **Yes** — a real, measured gradient with quantified endpoints (WMO normals + cloud statistics) |
| **Ecological** | Cross River forest/agriculture mosaic | Niger–Benue confluence floodplain/savanna | Hadejia–Nguru seasonal wetland/dune mosaic | **Partially** — three distinct freshwater landscape *contexts*, but each cell is one100 km² sample of a much larger system; not an ecological sampling design |
| **Hydrological** | Lotic: Cross River channel + tributaries in cell | Confluence of two great rivers in/near cell | Seasonal wetland complex in cell; river channel unverified | **Yes for classification purposes** — all three contain identifiable inland freshwater features (OSM-verified); **no for ecosystem inference** |
| **Sensor / data availability** | Hardest optical case (0 ≤40 % wet scenes, both years); S1 continuous (16/16 months nationally) | Transitional (wet unusable, dry well supplied) | Best optical (11 ≤40 % wet; 7/7 clear dry Landsat) | **Yes by design** — the supply gradient is the pilot's independent variable, measured at the exact centres now used as AOI centres |

**[I] Limitations that affect comparison across the three AOIs**

1. **Feature-type asymmetry:** river reach (OBU) vs confluence (LOK) vs seasonal wetland (NGU).
   Water permanence, turbidity and flooded-vegetation signatures differ systematically — class
   definitions and the interpretation protocol must be identical across cells or comparison is
   invalid (ties to V4, probability sampling).
2. **Deliberate observation-count asymmetry:** wet-season southern composites will fall below
   the 3-observation floor (expected to *fail* the usable-observation check by design — pilot
   design §5). Comparisons must be reported sensor- and season-stratified, never as one pooled
   statistic.
3. **All three cells contain a town** (Obubra, Lokoja, Nguru) — the built-up confounder is at
   least consistent, but sub-pixel urban fractions are unmeasured **[U]**.
4. **Scale mismatch:** each 10 km cell is a *classification test bed*, not an ecosystem unit.
   Per the [decision log](decision_log.md), regional pilots do not support national inference —
   three cells certainly do not.
5. **No imagery inspected** (Task 10 prohibition) — every statement about what is *inside* each
   cell rests on gazetteer, map-vector and metadata evidence, not on observation of the
   phenomenon. Workload A is the first point at which in-cell observation counts exist.

---

## 7. Administrative boundary provenance (Task 10 §4)

### 7.1 What the existing file is **[V]**

| Attribute | Value | Source |
|---|---|---|
| File | `flood cross river/data/raw/admin/geoboundaries_Nigeria_ADM1.geojson` (sibling project; local) | [provenance checklist row](../datasets/local_dataset_provenance_checklist.md) |
| Product | **geoBoundaries gbOpen**, simplified ADM1 snapshot, pinned commit `9469f09`, boundary ID `NGA-ADM1-27671186` | same |
| Underlying source | **GRID3** — "grid3-nigeria-state-boundaries" (data.grid3.org), source data update 2023-02-26 | geoBoundaries pinned `metaData.json`, accessed 2026-12-11 |
| Licence | **CC BY 4.0** (attribute geoBoundaries and underlying source) | same |
| Vintage / build | boundaryYear **2022**, buildDate **2023-12-12**; 37 ADM1 units (36 states + FCT) | same |
| Geometry | Simplified: mean 1,453 vertices/unit (max 6,716) — borders are generalised | same |
| Local checks (2026-12-11) | Union bounds 2.6926–14.6780 °E, 4.2702–13.8857 °N; all polygons valid; AOI containment computed against the union | read-only run of this task |

### 7.2 Is it suitable for "all AOIs fall inside Nigeria"? **[I]**

**Yes, for that specific purpose.** The three AOIs sit ≈58.5 km (OBU), ≈271 km (LOK) and
≈42.4 km (NGU) inside the union boundary — margins that dwarf any plausible simplification
error (hundreds of metres). The containment claim in the AOI proposals therefore stands.

**No, for precise border or state-attribution work.** The geometry is generalised (§7.1), and
this task found the OBU cell straddling Cross River / Ebonyi (84.2 % / 15.8 %) — a result that
must be confirmed against an authoritative boundary before any state-level use.

### 7.3 Authoritative alternative **[V]**

- **OCHA COD-AB Nigeria, dataset version 01** (HDX): source = **Office for the Surveyor
  General of the Federation of Nigeria (OSGOF)**, Ehealth and UN Cartographic Section;
  licence **CC BY-IGO**; ADM1 = 37 states, ADM2 = 774 LGAs; "valid for use by the
  humanitarian community" 2019-04-17, reviewed for accuracy 2025-10-30. Four download
  resources exist. **Not downloaded** — a reference-data download requiring separate approval
  (HDX API metadata only, accessed 2026-12-11).
- **GRID3 Nigeria** (the direct source of the current file) — full-precision state boundaries
  at data.grid3.org; an in-place upgrade path that keeps provenance lineage.
- (Also possible: gADM — licence restricts redistribution; not pursued.)

### 7.4 Sufficiency verdict **[I]/[R]/[U]**

- **[R] The existing evidence is sufficient to approve the AOI *locations* for the pilot
  (G1):** Nigeria containment is proven with large margins on both the local file and the
  rationale above; the pilot makes no claim that depends on sub-kilometre border precision.
- **[U] Not sufficient to approve state attribution of OBU** or any ADM1-level analysis:
  confirm the Cross River/Ebonyi line against COD-AB/OSGOF (or GRID3 full precision) first.
  **[A]** researcher to decide whether that check is required before or after the pilot — it
  does not block G1 for a classification pilot.
- **[U] No replacement boundary dataset was downloaded** (Task 10 restriction); the record
  above is what would be needed to resolve the uncertainty.

---

## 8. Summary and recommendations

| AOI | Recommendation | Reasoning (shortest form) | Blocks final scientific approval? |
|---|---|---|---|
| **OBU** | **RETAIN** (no change) | Humid-south stratum with a verified major river (Cross River) inside the cell; the deliberate hardest-optical stress case; 100 km², single tile, 100 % in Nigeria | G1 signature; **[U]** state-straddle confirmation (only needed for state-level reporting) |
| **LOK** | **RETAIN** (no change) | Central stratum containing Nigeria's defining confluence context (Niger + Benue both mapped in-cell); transitional optical case; 100 % in Kogi | G1 signature; dual-tile handling must be accepted as part of approval (manifest proposal) |
| **NGU** | **RETAIN** (no change) | Drier-north stratum inside the Hadejia–Nguru seasonal wetland complex (protected-wetland relation intersects the cell); best-optical control case; 100 % in Yobe | G1 signature; **[U]** Ramsar/wetland polygon status (V5) and in-cell river position |

**[I] Overall:** the three AOIs are scientifically defensible **for the pilot's stated purpose**
— a bounded, stratified classification test across a measured climatic/sensor gradient — and no
geometries should be revised. They are **not** a probability sample of Nigerian freshwater and
must never be presented as one (consistent with the decision log).

**[U] What is still missing before the AOIs can be called fully "scientifically approved":**

1. **G1 — researcher signature** on the geometries (the formal approval).
2. Confirmation of the **OBU state straddle** against an authoritative boundary if any
   state-level reporting is planned (§7).
3. **V5 — Ramsar/wetland polygon source** for the NGU wetland context.
4. In-cell water/permanence evidence — first available at **Workload A** of the pilot itself
   (no imagery was inspected here).

**[A] Researcher decisions requested:** (a) approve or revise OBU/LOK/NGU geometries (G1);
(b) confirm the site-code expansions (§2); (c) rule on whether the §7 boundary check is
pre-pilot or post-pilot.

---

## 9. Limitations of this review itself

- The primary Overpass endpoint (`overpass-api.de`) **permanently refused this host** and two
  further mirrors rate-limited it; the counts above came from the `maps.mail.ru` mirror on
  2026-12-11. OSM coverage in Nigeria is incomplete — counts are lower bounds, and feature
  *names* were used only where present.
- No imagery, no reference dataset and no authenticated endpoint was used; every **[U]** item
  above marks a question this task was not permitted to answer.
- External web sources (Wikipedia, ESA, geoBoundaries, HDX) were accessed 2026-12-11 and are
  cited as reference, not as project data.
