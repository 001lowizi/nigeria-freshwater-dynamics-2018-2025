# Validation Reference Assessment

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018–2025)
**Task:** 8 — validation-reference strategy for the primary 2018–2025 Sentinel series
**Date:** 2026-12-11
**Status:** strategy defined and evidenced; **no reference data was downloaded.** All
availability statements are metadata/index queries (STAC searches, catalogue pages, official
exports) taken on 2026-12-11.

**Task 11 update:** both Sentinel sensors are inputs in the approved methodological direction.
Neither is independent validation for it. The
[V4 proposal](../reports/independent_validation_design_proposal.md) supersedes the conditional
reference strategy for an optical-only map; the
[licensing review](../reports/reference_dataset_and_licensing_review.md) records current evidence
for V1/V2/V5. Task 8 counts and original design context are retained below.

**Task 24 update (2026-12-19):** the classification stage confirmed, by execution, that **no
reference samples exist** for the six-class legend - no labelled file is present in `data/`,
`outputs/` or `docs/`, and every external point/polygon asset listed in section 3 remains an
approved *comparison* layer that may never serve as reference. Nothing was fabricated and no
model output was used as a label. Task 24 therefore delivers the reproducible schema and
requirements a future set must satisfy (`reference_samples_v1` in
`pilot/classification/samples.py`, rendered by `requirements_document()`): spatially balanced
probability sampling, >= 30 training and >= 15 validation samples per claimed class,
independent evidence sources only (model/classifier/engineering-class labels rejected),
no random pixel splits, and a contiguous block-band hold-out with a one-block buffer. The
pre-fit adequacy decision for `PILOT-OBU-2018-DRY` was **refused** on this gap plus the
absence of per-class dry-window evidence; see the
[Task 24 report](../reports/task24_freshwater_classification_pilot.md) and the
[classification methodology](../reports/classification_methodology.md) section 5.

**Governing rules (already approved):**
- Primary series = one consistent Sentinel-based methodology for **all eight years, all Nigeria**.
- **Dynamic World is a comparison dataset only — never independent ground truth** (R4).
- JRC Global Surface Water v1.5 is a **separate comparison through 2024 only**, never spliced
  into the primary series (R1).
- Independent validation requires reference observations that are **not derived from the same
  Sentinel inputs** as the map being evaluated (R5).

---

## 1. What the validation problem actually is

Three separate needs must not be conflated:

| Need | What it requires | Available evidence |
|---|---|---|
| **(a) Map accuracy** (producer/user accuracy, error-adjusted areas) | A **probability sample** of reference observations, interpreted independently of the map | §4 — must be designed; existing point sets are convenience samples |
| **(b) Method plausibility / comparison** | Independent or semi-independent layers to compare against | §2, §3 — Landsat, JRC (to 2024), Ramsar, hydrography |
| **(c) Seasonal observability** | Enough clear observations to interpret wet-season extent at all | §5 — **the binding constraint in the humid south** |

The critical asymmetry found in this verification: **the wet season in the humid south has
almost no clear optical observations**, so (a) and (b) cannot rely on optical reference there.

---

## 2. Independent optical reference: Landsat 8/9 surface reflectance

**Endpoint:** USGS LandsatLook STAC, collection `landsat-c2l2-sr`, anonymous HTTP 200
(accessed 2026-12-11). Counts below are items intersecting the point with `eo:cloud_cover ≤ 20 %`.

| Site | 2018 dry (Jan–Mar) | 2018 wet (Jul–Oct) | 2025 dry | 2025 wet |
|---|---|---|---|---|
| OBU (humid south, 8.33 °E 6.08 °N) | 4 scenes, **0 clear** | 6 scenes, **0 clear** | 7 scenes, 2 clear | 11 scenes, 1 clear |
| LOK (central, 6.74 °E 7.80 °N) | 6 scenes, 5 clear | 12 scenes, **0 clear** | 16 scenes, 11 clear | 22 scenes, 4 clear |
| NGU (drier north, 10.46 °E 12.88 °N) | 4 scenes, 3 clear | 5 scenes, 2 clear | 7 scenes, 7 clear | 11 scenes, 4 clear |

**Interpretation**

- The **dry season in the north and centre** supplies a workable independent optical reference
  (NGU 2025 dry: 7 of 7 clear; LOK 2025 dry: 11 of 16 clear).
- The **humid-south wet season supplies essentially none** (OBU and LOK 2018 wet: 0 clear;
  OBU 2025 wet: 1 clear). Any wet-season accuracy claim for the south that rests on clear
  Landsat scenes is unsupportable.
- Landsat is **independent of Sentinel** in sensor terms (different mission), which makes it
  usable as reference where clear scenes exist — but it shares the optical-cloud limitation,
  so it cannot be the sole reference.

**Consequence:** the reference design must be **stratified by season and climatic zone**, with
different reference sources per stratum (§6), rather than one national optical reference.

---

## 3. Existing reference assets found (metadata only)

### 3.1 Garba et al. (2023) control points and wetland shapefile

| Item | Detail |
|---|---|
| Study | Garba, Ebmeier, Bastin, Mollicone, Holden (2023), *Wetland mapping at 10 m resolution reveals fragmentation in southern Nigeria*, **Wetlands Ecology and Management** 31(3):329–345, DOI [`10.1007/s11273-023-09919-2`](https://doi.org/10.1007/s11273-023-09919-2) |
| Extent | Southern Nigeria, 147,094 km² — **regional, not national** |
| Year | 2018 single-year map |
| Inputs | Sentinel-1 SAR + Sentinel-2 optical + **1,500 assembled control points** (900 training, **600 held out**) |
| Reported accuracy | 88 % wetland/non-wetland mapping accuracy |
| **Data availability** | **Research Data Leeds, DOI [`10.5518/1314`](https://doi.org/10.5518/1314)** — 10 m wetland shapefile plus the control points |
| Use in this project | **Candidate reference for the southern stratum only**, and only after its licence, point-independence and class definitions are confirmed. Its 600 held-out points are a useful template for our own held-out design (R5). |
| Limits | Single year (2018); regional; classes are the authors' definitions, not necessarily ours; **points were assembled for a 2018 map**, so they cannot directly validate 2019–2025 change |

Evidence: [literature matrix M1](../literature/literature_matrix.md) (full text retrieved),
[openalex digest](../literature/openalex_digest.md).

### 3.2 Ramsar Sites (RSIS) — 18 sites

- Official RSIS annotated export for Nigeria (retrieved 2026-12-11 via `r.jina.ai` proxy;
  direct access returns 403/418): **18 sites, 1,109,169 ha**, with site numbers, regions,
  areas and designation dates. Count cross-checks against the Wikipedia Nigeria Ramsar list
  and the earlier [dataset probe](dataset_endpoint_probe_raw.json).
- **Role:** stratification and context (are protected wetlands being mapped consistently?),
  **not** annual water truth — designation is a legal status, not an observation (R13).
- **Caution:** several centroid coordinates in the export PDF are wrong (e.g. Baturiya listed
  at `57°08'41"N`). Use official polygons only.
- See [national coverage matrix A8](national_coverage_matrix.md).

### 3.3 NIHSA (National Hydrological Services Agency)

- The `request-data` route on the NIHSA site was confirmed reachable in this run — a
  **potential source of measured river stage/discharge and inundation reports** for Nigeria.
- **Status:** route confirmed only. No request was submitted, no data received, and no
  response time or data-format commitment is known. Treat as an option requiring researcher
  authorisation and a formal data request.

### 3.4 Comparison layers (never reference)

| Layer | Role | Why not reference |
|---|---|---|
| **Dynamic World** | Comparison only | Both Dynamic World and our map are Sentinel-2-derived → not independent (R4). Venter et al. 2022 reports flooded vegetation among the **lowest-accuracy classes** (53 % global) — agreement with it is weak evidence either way |
| **JRC v1.5** (to 2024) | Separate comparison | Landsat-derived, different water definition and epoch discontinuities; **no 2025 observation** (R1, R2) |
| **ESA WorldCover** (2020/2021) | Comparison at two epochs | Different algorithm per epoch; not annual (R3) |
| **HydroRIVERS / HydroLAKES** | Static context | Network and lake geometry, no temporal observation |

---

## 4. Why a probability sample is still required

R5 stands: none of the assets in §3 constitutes a **probability sample of the national
territory for all eight years**.

| Existing asset | Why it cannot serve alone |
|---|---|
| Garba points (1,500) | Convenience/assembled sample, southern Nigeria, 2018 only, classes not ours |
| Ramsar sites | Purposive designations, no non-wetland complement, static |
| Landsat clear scenes | Observation-dependent (clear-sky bias) — sampling on clear days systematically favours dry, cloud-free conditions |
| Dynamic World / JRC / WorldCover | Not independent of the map inputs |

**Design consequence:** for error-adjusted class areas and honest confidence intervals, the
project needs a **documented probability sample** with a spatially held-out interpretation
protocol, drawn once and reused across years (or a panel design), with interpretation
independent of the map and of any Sentinel-derived layer. Sample size, stratification and
allocation are **pilot-stage decisions requiring researcher approval** — they are not fixed
here.

---

## 5. Seasonal observability — the binding constraint

From the [acquisition readiness verification §7](../reports/acquisition_readiness_verification.md):

| Condition | Sentinel-2 scenes ≤40 % cloud (humid south) | Landsat clear (≤20 %) |
|---|---|---|
| Dry season (Jan–Mar), OBU/LOK | 4–8 | 0–11 depending on site/year |
| **Wet season (Jul–Oct), OBU/LOK** | **0 in both 2018 and 2025** | **0–1** |
| Wet season, NGU (north) | 11 (2025) | 4 (2025) |

**Conclusions**

1. **Wet-season extent in the humid south must be observed with Sentinel-1 SAR** — this is a
   design requirement, not a preference. SAR has no seasonal blackout nationally
   (verification §3), and point-level continuity holds at 16/16 sites except the local
   BIR gap in mid-2025 (§5.2).
2. **Independent optical reference is sparse in the wet-season south.** Use independently
   sourced field/photo or agency evidence where scale and dates fit. A Sentinel-1 interpretation
   can illustrate plausibility only; it is not independent for the fused map. Report areas
   and classes for which reference evidence is unavailable.
3. **SAR carries its own limitation (R9):** C-band backscatter cannot reliably detect flooding
   beneath dense vegetation. Wet-season accuracy must be reported **per wetland/vegetation
   class**, with low-confidence flags propagated — open-water agreement alone does not
   evaluate this risk.
4. Because clear-scene availability varies by year as well as season, **the same
   observation-count rule must be applied to all eight years**, and areas failing it must be
   masked and reported rather than filled (R8).

---

## 6. Proposed reference strategy (for approval)

| Stratum | Primary reference | Secondary / context | Independence from Sentinel? |
|---|---|---|---|
| **Humid south, wet season** | Dated field/photo records or independently sourced inundation records with compatible support, if available | Ramsar designation context; Garba regional 2018 comparison | Neither Sentinel sensor is independent; record unverified support where evidence is absent |
| **Humid south, dry season** | Clear Landsat 8/9 scenes (0–2 per window exist) + probability-sample interpretation | Garba points (2018), JRC to 2024 | Yes (different mission) |
| **Central, dry season** | Clear Landsat 8/9 (5–11 per window) + probability sample | JRC to 2024, HydroLAKES | Yes |
| **Central, wet season** | Landsat where clear or compatible independent evidence as above | — | Independent when admissible; coverage unverified |
| **Drier north, all seasons** | Clear Landsat 8/9 (up to 7/7 clear) + probability sample | JRC to 2024, HydroRIVERS/HydroLAKES | Yes |
| **National area estimates** | **Documented probability sample with error adjustment** (R5) | — | Must be interpreted without seeing the map |

**Hard rules carried into the pilot**

1. Dynamic World: **comparison only**, reported separately, never in an accuracy table as
   reference (R4).
2. JRC: comparison through **2024 only**; **2025 reported as having no JRC counterpart** (R1).
3. Any reference derived from Sentinel imagery must be declared as such, and if the primary
   method uses the same sensor family, the resulting agreement is **not** independent accuracy.
4. Class definitions used to interpret reference points must be fixed **before** interpretation
   and shared across all eight years.
5. Held-out points stay held out (no tuning against them) — mirroring the Garba 600-point
   held-out practice.

---

## 7. Limitations of this assessment

1. **No reference data was downloaded or inspected.** Availability was established from
   metadata, STAC counts and official export documents only.
2. **Landsat counts are point-based** for three sites in four windows — not a national
   clear-scene climatology.
3. **Garba data licence and class mapping were not verified** — only the data-availability
   statement (Research Data Leeds DOI 10.5518/1314) was confirmed.
4. **NIHSA data format, latency and licence are unknown**; only the request route was confirmed.
5. **Ramsar polygons were not retrieved**; the export PDF's coordinates are unreliable.
6. **No field data exists** for this project; any claim of ground truth would be unsupported.
7. Probability-sample size and allocation are deliberately **not** specified — they depend on
   the pilot's measured usable-observation counts and require researcher approval.

---

## 8. Unresolved questions

| # | Question | Before which stage |
|---|---|---|
| V1 | Licence and permitted use of the Garba et al. control points/shapefile (DOI 10.5518/1314) | Any use of those points |
| V2 | Formal NIHSA data request: variables, period, format, cost, response time | Wet-season southern validation |
| V3 | Detailed method freeze for approved unified S1/S2 direction; no same-input reference | Method freeze |
| V4 | Probability-sample design: strata, sample size, allocation, interpretation protocol | Accuracy assessment |
| V5 | Official Ramsar site polygons for Nigeria | Stratification layer |
| V6 | Whether independent very-high-resolution or field imagery can be obtained for wet-season southern sites | Before any wet-season accuracy claim |

---

**Cross-links:** [acquisition readiness verification §7](../reports/acquisition_readiness_verification.md) ·
[national coverage matrix](national_coverage_matrix.md) ·
[literature matrix](../literature/literature_matrix.md) ·
[gap assessment](../literature/gap_assessment.md) ·
[methodological risk register](../reports/methodological_risk_register.md) (R1, R3, R4, R5, R8, R9, R13)
