# Sentinel-1 Methodology Decision Note

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018–2025)
**Task:** 10 — scientific comparison of optical-only, SAR-only and optical–SAR fusion
approaches for the 2018–2025 primary series
**Date:** 2026-12-11
**Status:** Historical Task 10 comparison; no data were downloaded or processed. The researcher
subsequently approved **unified optical–SAR fusion without separate seasonal classification
systems**. Use the [Task 11 methodology proposal](unified_optical_sar_methodology_proposal.md)
for the current V3 implementation proposal. The seasonal dominance rule below is historical
and was not adopted. The controlled pilot remains unauthorised.

**Evidence classes:** **[V] Verified evidence** · **[I] Interpretation** · **[R] Recommendation**
· **[U] Unresolved** · **[A] Researcher approval required**.

**Companion deliverables:** [AOI scientific review](aoi_scientific_representativeness_review.md) ·
[pre-pilot documentation reconciliation](pre_pilot_documentation_reconciliation.md) ·
[pilot workload manifest proposal](../datasets/pilot_workload_manifest_proposal.md)

---

## 1. The decision to be made

Three candidate methodologies for the national 2018–2025 primary series:

| Option | Description |
|---|---|
| **A** | **Sentinel-2 optical-only** classification |
| **B** | **Sentinel-1 SAR-only** classification |
| **C** | **Sentinel-1 + Sentinel-2 optical–SAR fusion** |

**Where this sits in the governance chain:** the [decision log](decision_log.md) and
[approval register](researcher_approval_register.md) record the primary-series rule (one
consistent Sentinel methodology, all eight years) but **have not fixed the Sentinel-1 role** —
that is precisely register item **V3** ("Researcher decision on whether the 2018–2025 primary
series is optical-only, SAR-only, or fused"). The pilot design already stages **both** S2 L2A
and S1 IW GRD on both routes (pilot design §4.1), so the *pilot* does not depend on V3 being
resolved first; V3 governs the *national method*, and pilot results are evidence for it.

---

## 2. Evidence base

### 2.1 Project measurements (all Task 8/9, metadata-only, 2026-12-11)

| Evidence | Value | Source |
|---|---|---|
| Wet-season optical supply, humid south | OBU: **0 scenes ≤40 % cloud** in Jul–Oct of **both 2018 and 2025** (median 93.6 % / 98.1 %); LOK 2018 wet: **0** (median 85.0 %) | [verification §7.2](acquisition_readiness_verification.md) |
| Dry-season optical supply | 4–8 scenes ≤20 % at all three pilot sites; NGU 2025 dry: 7/7 clear Landsat | same; [validation assessment §2](../datasets/validation_reference_assessment.md) |
| Sentinel-1 continuity | **All 16 probe sites have S1 acquisitions in every month of all eight years** — two exceptions only (BIR, Jun–Jul 2025, a local swath gap); typical inter-gap ≤24 d; quarterly counts 1–7/month | [verification §5.1–5.2](acquisition_readiness_verification.md) |
| S1 platform timeline (project data) | 2018: S1A+S1B → 2019–2024: S1A only (S1B national products end 2021) → 2025: S1A+S1C at probed points | verification §5.1 |
| Independent optical reference | Landsat clear scenes: workable in north/centre dry season; **0–1 in humid-south wet season** | validation assessment §2, §5 |
| Design conclusion already recorded | "Wet-season extent in the humid south **must** be observed with Sentinel-1 SAR — this is a **design requirement**, not a preference" | [validation assessment §5](../datasets/validation_reference_assessment.md) |
| Fusion precedent for this exact region | Garba et al. (2023): **S1 SAR + S2 optical + 1,500 control points**, 88 % wetland accuracy, southern Nigeria, 2018 — [literature matrix M1](../literature/literature_matrix.md) | Wetlands Ecol. Manage. 31(3):329–345, DOI 10.1007/s11273-023-09919-2 |
| Baseline/platform heterogeneity | One fixed method will span N0500→N0510→N0511 and up to three S2 platforms; must record product version and sensor per observation | verification §4.3 (R18) |
| Deduplication rule | Row counts overstate observations in tile overlap — dedupe by (date, orbit) mandatory | verification §5.3 (R20) |

### 2.2 External reference (accessed 2026-12-11)

- **ESA Sentinel-1 mission page** (`https://www.esa.int/Applications/Observing_the_Earth/Copernicus/Sentinel-1`):
  two-satellite-concept radar mission providing **all-weather, day-and-night** imagery;
  S1A launched 2014-04-03 (mission ended June 2026), S1B 2016-04-25 (ended August 2022),
  S1C 2024-12-05, S1D 2025-11-04; 693 km orbit. **[I]** This confirms the platform story the
  project measured independently (S1B loss → single-satellite cadence 2019–2024; S1C entering
  for 2025; S1D launched 2025-11-04 is a platform to watch in provenance records for any
  late-2025 products, though the Task 8 probes found none at the 16 sites).
- Garba et al. (2023) as above — the fusion approach has already been demonstrated at 10 m
  over southern Nigeria's wetlands.

---

## 3. Comparison against the seven required criteria

| Criterion | **A — S2 optical-only** | **B — S1 SAR-only** | **C — S1+S2 fusion** |
|---|---|---|---|
| **Consistency across 2018–2025** | S2 has ≥1 L2A product in **every site-month 2018–2025** (64/64 windows) — but *presence* ≠ *usability*: wet-season south is unusable. Three processing baselines (N0500/510/511) + three platforms must be harmonised (R18) | S1 present **every month at every site** (one local gap) → true all-season presence. Platform mix S1A+B → S1A → S1A+C changes cadence (revisit gaps up to 36 d observed) but never removes the month | Inherits both presences; per-observation sensor provenance (already mandated) makes the mix auditable. Highest consistency *of usable observations*, at the cost of the most moving parts |
| **Wet-season cloud (OBU)** | **Fails by measurement:** 0 usable scenes ≤40 % in both wet seasons; a dry-vs-wet comparison in the south is impossible — the wet season would be *silently absent* | **Immune:** SAR has no seasonal blackout; S1 covers the south wet season (median cloud irrelevant) | **Solved by design:** wet-season layer is SAR-led; optical contributes only where clear (north, dry season) |
| **Spatial resolution / temporal coverage** | 10 m pixels, rich spectra; revisit 5–10 d at points, but clear-sky revisit collapses to weeks in the south wet season | ~10 m ground-range pixels after GRD processing, effective resolution **coarser than S2's 10 m**; revisit 1–7 acquisitions/month, all-weather | Both resolutions on a common grid — requires an explicit resampling/co-registration rule (**[U]** not yet specified) |
| **Freshwater feature discrimination** | Best where visible: NDWI/MNDWI separates clear/turbid open water well; fails on cloud and on shadow | Open water = low backscatter, but wind-roughened water, flooded-vegetation double-bounce and speckle complicate classes; **strength is inundation extent under canopy/cloud** | Optical discriminates water *surface* in clear conditions; SAR constrains *extent* in all conditions — complementary, matches the Garba precedent |
| **Seasonal comparability** | South: dry vs wet comparison impossible (no wet observations) | Full seasonal cycle everywhere — but all classes are radar-derived (different semantics season to season: soil moisture shifts backscatter) | Full cycle, with **pre-specified seasonal dominance** (dry = optical-led, wet = SAR-led) — must be fixed *before* the run or the "one consistent method" rule is violated mid-series |
| **Classification & validation requirements** | Validation can lean on Landsat (independent mission) where clear; Dynamic World/JRC/WorldCover remain non-independent (R1/R3/R4) | S1 as input ⇒ **SAR-based reference interpretation is no longer independent** (register V3 states this explicitly); Landsat still independent but dry-season-weighted | Same independence loss as B **plus** the optical-input non-independence already standing: the shrinking independent set is Landsat (where clear), field/photo evidence and agency data (NIHSA, V2). **The probability sample (V4) must be interpreted on non-Sentinel evidence** |
| **Processing complexity / reproducibility** | Lowest — one pipeline, one mask family, well-trodden | Moderate — thermal-noise/border handling, calibration, speckle filtering, terrain flattening; all parameterisable and recordable (`sar_backscatter` settings already required to be recorded in pilot design §4.3) | Highest — two pipelines, common-grid harmonisation, season-dominance rule, dual provenance. Reproducible only because the project already mandates 100 % input provenance (G7) and declared-difference logging |

---

## 4. Option-by-option assessment

### 4.1 Option A — optical-only

- **[I]** Cannot answer the approved research question. Wet-season dynamics in the humid
  south are the subject of the study; A has **zero measured usable observations** there in
  both probe years. It would produce a series whose "wet season" in the south is an artefact
  of missingness.
- **[I]** Cheapest, simplest, most reproducible; validation story is cleanest (Landsat
  independence intact).
- **[I]** Also vulnerable to the baseline/platform harmonisation problem with no SAR
  cross-check to detect artefacts.
- **Verdict: not defensible** as the *sole* method for 2018–2025 given the measured cloud
  regime. **[U]** It remains viable only if the researcher narrows the wet-season claim in the
  south — a scope change requiring explicit approval.

### 4.2 Option B — SAR-only

- **[I]** The only option that is *uniformly* observable across all seasons, sites and years
  (verification §5), and it sidesteps the S2 baseline problem.
- **[I]** Discards measured, freely available optical evidence for every clear scene
  (4–8 dry-season scenes ≤20 % at each pilot site, 7/7 clear Landsat at NGU 2025 dry) — those
  are exactly the scenes that make dry-season interpretation and independent reference
  possible.
- **[I]** Radar semantics are harder for the target classes: wetland vegetation, wind
  roughening and soil-moisture seasonality all shift backscatter independently of water
  extent (project risk R9); class definitions would have to be re-derived and the 2018-vs-2025
  comparison would be radar-interpretation-heavy.
- **Verdict: defensible but wasteful and harder to interpret**; loses the optical half of the
  evidence base without removing the validation-independence problem (S1 is still an input).

### 4.3 Option C — fusion

- **[I]** The only option that is simultaneously (a) observable in every season, (b) able to
  use the best available evidence per season, and (c) already staged identically on both pilot
  routes — the pilot's QC tolerances (G7) were written for exactly this dual-input workload.
- **[I]** Matches the design conclusion already on record ("SAR-led wet-season … design
  requirement", validation assessment §5) and the regional precedent (Garba et al. 2023: S1+S2
  fusion over southern Nigerian wetlands, 88 %).
- **[I]** Costs: highest complexity; the resampling/common-grid rule and the seasonal
  dominance rule must be written down **before** execution (**[U]** currently unspecified —
  see §6); validation independence shrinks further (see §6 consequences).
- **Verdict: the most defensible methodology** for the approved question.

---

## 5. The OBU wet-season problem, restated per option

| | Dry season (OBU) | Wet season (OBU, both years) |
|---|---|---|
| **A** | 4–7 scenes ≤20 % — workable | **No usable optical observation exists** (median cloud 93.6 %/98.1 %; Landsat clear: 0–1) → the season cannot be classified or validated optically |
| **B** | S1 present (as everywhere) | S1 present — SAR observes through cloud |
| **C** | Optical-led composite (S1 constrains) | **SAR-led composite** (optical contributes only masked-valid pixels, likely ≈ none at OBU) — the missing-observation floor (<3 valid optical observations) is *expected to flag* here and is a reported result, not a failure (G7) |

**[I]** Under A, the OBU wet season is not a difficult cell — it is an *empty* one. The pilot
would return "no observation", which A cannot distinguish from "no change" without the
R20 valid-mask intersection rule. This is the single strongest argument against A.

---

## 6. Recommendation and the decisions it requires

### 6.1 Recommendation **[R]**

**Adopt Option C — Sentinel-1/Sentinel-2 optical–SAR fusion — as the primary methodology,
under a pre-specified seasonal dominance rule:**

1. **Dry season (Jan–Mar):** optical-led composite (S2), S1 as constraint/context.
2. **Wet season (Jul–Oct):** SAR-led composite (S1), S2 contributing only masked-valid pixels.
3. **One classification framework, one grid (10 m), one observation-threshold rule, one class
   dictionary** across all eight years; sensor provenance recorded per observation (already
   mandated by R18/G7).
4. **Missing-observation rule:** never report "no observation" as "no change" (R20); the
   <3-valid-observation flag is reported, not passed/failed (G7) — expected at OBU wet season.

**Why not A or B:** A is eliminated by measurement (§5); B is workable but discards the clear
optical record and does not improve the validation situation over C. C is what the measured
evidence, the on-record design conclusion and the regional precedent all point to.

### 6.2 Consequences the researcher must accept with C **[A]**

| Consequence | Detail | Tied to |
|---|---|---|
| **Validation independence shrinks** | With S1 *and* S2 as inputs, SAR-based and optical-Sentinel-based reference interpretation are **not independent**. The independent set becomes: Landsat 8/9 (where clear — dry season, north/centre), field/photo evidence, and agency data (NIHSA). **Wet-season southern accuracy may be quantifiable only if V2 (NIHSA) or field evidence is approved** — otherwise wet-season extent in the south must be reported with explicitly unquantified uncertainty | V3, V2, V4; [validation assessment §5](../datasets/validation_reference_assessment.md) |
| **Two new rules must be written before execution** | (i) seasonal dominance rule (above), (ii) common-grid resampling/co-registration rule (S2 10 m optical ↔ S1 GRD ground-range grid; choice of resampling and its effect on indices) | Protocol change ⇒ researcher approval |
| **Complexity/reproducibility burden** | Two pipelines on both pilot routes; mitigated by the existing 100 % provenance tolerance (G7) and declared-difference logging (pilot design §4.1) | G7 |
| **S1 as input ≠ S1 as validation** | Sentinel-1 must **never** be used as independent validation data for a map it fed — stated here explicitly as required by Task 10 §5 | R5, V3 |

### 6.3 What does *not* require a new decision **[I]**

- The pilot itself: it already stages S2 L2A + S1 IW GRD on both routes with the QC
  tolerances frozen at G7. Running it produces the evidence (coverage parity, credit burn,
  usable-observation counts) that V3 needs — **V3 can be decided after the pilot**, which is
  the sequence the registers already imply.
- No document is changed by this note other than its own text; the protocol, tolerances and
  P1–P9 remain exactly as approved.

---

## 7. Unresolved questions **[U]**

1. Common-grid resampling rule for S2↔S1 (not yet specified anywhere).
2. Exact wording of the seasonal dominance rule as protocol text (needs researcher approval).
3. Whether the validation design can be re-specified to keep *some* wet-season southern
   accuracy statement without V2/V4 — currently no evidence that it can.
4. S1D (launched 2025-11-04) — whether any late-2025 products enter the study window; the
  Task 8 probes found S1A+S1C only, but provenance fields must record whatever appears.

---

## 8. Sources

| Source | Accessed |
|---|---|
| [Acquisition readiness verification](acquisition_readiness_verification.md) §4–§7 (project measurements) | 2026-12-11 |
| [Validation reference assessment](../datasets/validation_reference_assessment.md) §2, §4, §5 | 2026-12-11 |
| [Researcher approval register](researcher_approval_register.md) V1–V5 | 2026-12-11 |
| [Controlled pilot design](controlled_pilot_design.md) §4–§5 | 2026-12-11 |
| Garba et al. (2023), *Wetlands Ecology and Management* 31(3):329–345, DOI `10.1007/s11273-023-09919-2` (via [literature matrix M1](../literature/literature_matrix.md)) | 2026-12-11 |
| ESA — Sentinel-1 mission page: `https://www.esa.int/Applications/Observing_the_Earth/Copernicus/Sentinel-1` | 2026-12-11 |
