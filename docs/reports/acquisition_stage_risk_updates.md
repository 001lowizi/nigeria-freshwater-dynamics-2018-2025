# Acquisition-Stage Risk Updates

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018–2025)
**Task:** 8 — risk and decision updates from the read-only acquisition readiness verification
**Date:** 2026-12-11
**Scope:** deltas to the [methodological risk register](methodological_risk_register.md) and the
[decision log](decision_log.md). Nothing here changes an approved decision; Task 8 produced
**no downloads, no processing, no package changes and no commits**.

**Current approvals:** see the [Task 11 gate checklist](pre_pilot_gate_checklist.md) and
[licensing review](reference_dataset_and_licensing_review.md). This report records Task 8/9
evidence and risk status at those tasks; “ready” is a technical assessment, not permission to
execute. G1 has since been approved, with G4 sign-off and separate execution approval pending.

**Evidence:** [acquisition readiness verification](acquisition_readiness_verification.md) ·
[recorded probe results](../api/acquisition_readiness_probe_evidence.json) ·
[national coverage matrix](../datasets/national_coverage_matrix.md) ·
[validation reference assessment](../datasets/validation_reference_assessment.md) ·
[controlled pilot design](controlled_pilot_design.md)

---

## 1. Evidence-driven updates to existing risks

| Risk | Prior status | Status after Task 8 | Evidence |
|---|---|---|---|
| **R8** Cloud gaps / uneven seasonal support | High (unmeasured) | **Confirmed with measurements.** Humid-south wet season: **0 scenes ≤40 % cloud** at OBU and LOK in both 2018 and 2025 (median 85–98 %); dry season 4–8 scenes ≤20 %. Landsat clear-scene reference equally scarce (0–1 in humid-south wet season). SAR has no seasonal blackout nationally. | [Verification §7](acquisition_readiness_verification.md) |
| **R9** Flooding undetectable beneath dense vegetation | High in susceptible habitats | **Unchanged in magnitude, now design-critical**: wet-season southern validation cannot fall back on optical reference, so SAR-class accuracy must be reported per vegetation class. | [Validation assessment §5](../datasets/validation_reference_assessment.md) |
| **R11** National workloads exceed local capacity | High without bounds | **Quantified.** National archive ≈ **445 TB** (S2 ≈ 402 TB + S1 ≈ 43 TB) vs **124.4 GB** free disk; one national month ≈ 3.9 TB (~31× free disk); national footprint = **179 tiles**. Local route viable only as a bounded, streamed pipeline (working ceiling ≤20 GB staged per cell). | [Verification §9](acquisition_readiness_verification.md) |
| **R12** Asset access, entitlements, quotas unverified | Unresolved | **Partially closed.** Discovery (catalogue, STAC, asset listings, sizes) works anonymously; **authenticated download still untested by design** (401 without credentials). Quotas documented: 10,000 openEO credits/month, 50,000 direct COG requests/month, 10-min token. Now a **pilot gate (step 1–2)**, not an open unknown. | [Verification §8, §10](acquisition_readiness_verification.md) |
| **R13** RSIS automated access failed | Observed (418) | **Workaround proven.** Official RSIS Nigeria export retrieved via `r.jina.ai` proxy: **18 sites, 1,109,169 ha**; cross-checks against the Wikipedia list. Direct access still 403/418. New caveat: **PDF centroid coordinates are erroneous** — use polygons only. | [Coverage matrix A8](../datasets/national_coverage_matrix.md) |
| **R14** CHIRPS version/resolution choice | Medium | **Option set clarified.** v2.0 ends Dec 2026; v3.0 (0.05°, 60°N–60°S, CC BY 4.0) has **monthly and annual files for every month and year 2018–2025**. Both versions span the window — the decision is consistency, not coverage. Licence text of the chosen version still to be confirmed. | [Coverage matrix A1](../datasets/national_coverage_matrix.md) |
| **R18** Changing observation density / baseline may mimic trends | Medium–High | **Confirmed as a real heterogeneity.** Baselines N0500 (2018–21) → N0510 (2022–24) → N0511 (2025); platforms S2A/S2B → +S2C (929 in 2024, 9,308 in 2025); S1B ends 2021 nationally (0 from 2022), S1C appears in 2025. 2025 count surge is S2C + uniform N0511, **not** duplicate reprocessing (tile T32NMM: 27 products / 27 distinct dates). Two annual baseline counts (2019, 2021 N0500) timed out and remain uncounted. | [Verification §4](acquisition_readiness_verification.md) |
| **R19** Local vs cloud differ in inputs/outputs/cost | Unresolved | **Now measurable.** Pilot defines identical workloads, pre-agreed tolerances (mask ≥99 %, index ≤0.02, class ≥98 %, change ≥95 %) and per-route metrics including credits and disk. | [Controlled pilot design §5–§6](controlled_pilot_design.md) |
| **R20** Scene counts overstated as usable coverage | Medium | **Demonstrated concretely.** JOS 2018: 144 rows vs 72 distinct dates (dual-tile overlap). Deduplication by (date, orbit) is mandatory; counts are rectangle intersections, not unique national footprints. | [Verification §5.3](acquisition_readiness_verification.md) |
| **R21** Local footprint mistaken for national input | Confirmed | **Reinforced for four datasets.** Local CHIRPS (2016 + 3 daily years), ERA5-Land (Benue months), GloFAS (Benue bbox, missing 2018/2019/2023) and Copernicus DEM (partial Benue) are regional/incomplete; official endpoints for all eight datasets are national or global. | [Coverage matrix §3](../datasets/national_coverage_matrix.md) |

---

## 2. New risks introduced by Task 8 findings

| # | New risk | Likelihood | Impact | Evidence | Mitigation |
|---|---|---|---|---|---|
| **R22** | **Humid-south wet season has effectively no clear optical observation**, so optical-only wet-season extent and validation are impossible there | **Confirmed** | High | [Verification §7](acquisition_readiness_verification.md) | SAR-led wet-season design; report unobservable strata honestly; never interpolate silent gaps (R8) |
| **R23** | **openEO credit burn rate unknown**; the documented 8.2-credit example is 10 ha and does not extrapolate to 179 tiles × 8 years | High (unknown) | High for route choice | [Verification §10](acquisition_readiness_verification.md) | Publish a **measured** credit rate from the pilot before any national cloud commitment; state the free-tier implication plainly |
| **R24** | **Authenticated CDSE/CDS/EWDS access may not be provisioned**, blocking both routes' inputs | Medium | High | [Verification §8](acquisition_readiness_verification.md) | Pilot steps 1–2 are hard gates with stop rules; request entitlements in the approval |
| **R25** | **Local swath/orbit gaps do occur** (BIR: 84-day S1 gap, Jun–Aug 2025; N/W/E/NE of BIR = 0 products that summer while 2024 had 5) | Confirmed, local | Medium | [Verification §5.2](acquisition_readiness_verification.md) | Missing-observation rule must be explicit; re-probe chosen AOIs before the pilot; never treat a local gap as national |
| **R26** | **Supporting-dataset licence gaps**: GloFAS full licence text not retrieved; WorldPop terms URLs 404; Ramsar/RSIS terms not retrieved; CHIRPS v2.0 terms unconfirmed | Confirmed | Medium | [Coverage matrix §4](../datasets/national_coverage_matrix.md) | Resolve each before redistribution or publication of derived products; not blocking for the Sentinel pilot |
| **R27** | **Ramsar export centroid coordinates are wrong for some sites** (e.g. Baturiya at 57°N) | Confirmed | Medium if used | [Coverage matrix A8](../datasets/national_coverage_matrix.md) | Use official polygons only; never use PDF centroids in any spatial operation |
| **R28** | **Reference scarcity biases any clear-sky-based accuracy estimate** toward dry, cloud-free conditions (sampling on clear days) | High | High | [Validation assessment §4](../datasets/validation_reference_assessment.md) | Probability-sample design with season/zone strata; report per-stratum accuracy, never one national figure |
| **R29** | **Two baseline counts missing** (2019, 2021 N0500 timed out) leaves a small hole in the baseline matrix | Low | Low | [Verification §4.1](acquisition_readiness_verification.md) | Re-issue the two counts during the pilot's inventory workload; conclusions do not depend on them |

---

## 3. Decision-log deltas

### 3.1 Decisions **taken** in Task 8 (evidence-based, within the approved remit)

| # | Decision | Evidence |
|---|---|---|
| D-T8-1 | **All eight years 2018–2025 are confirmed discoverable** for both Sentinel-2 L2A and Sentinel-1 IW GRD in every quarter; no temporal blackout exists at national scale. | Verification §2, §3 |
| D-T8-2 | **The primary series must record and harmonise processing baseline and platform** (N0500/N0510/N0511; S2A/S2B/S2C; S1A/S1B/S1C) as an explicit method variable. | Verification §4 |
| D-T8-3 | **Wet-season observation in the humid south is SAR-led by necessity**, with optical used where clear scenes exist (dry season and the north). | Verification §7; validation §5 |
| D-T8-4 | **A national archive download remains excluded**, now on measured grounds (≈445 TB vs 124.4 GB free; 179-tile footprint). Local processing is bounded/streamed only. | Verification §9 |
| D-T8-5 | **Deduplication by (date, orbit) is mandatory**; catalogue counts are never reported as usable observation support. | Verification §5.3 (R20) |
| D-T8-6 | **The pilot uses three strata × two years (2018, 2025) × two seasons** with pre-agreed tolerances and hard stop rules. | Controlled pilot design §2–§5, §7 |
| D-T8-7 | **Dynamic World stays comparison-only; JRC stays a separate comparison to 2024**; neither may enter an accuracy table as reference. | Validation §3.4, §6 |
| D-T8-8 | **Ramsar is context/stratification only**, using polygons, never PDF centroids. | Coverage matrix A8 |

### 3.2 Decisions **still outstanding** (unchanged from the decision log, plus Task-8 additions)

| Pending decision | Evidence now available | Still needed |
|---|---|---|
| Pilot and access | AOIs, dates, workloads, tolerances and metrics are specified | **Researcher approval of the pilot workload, AOIs, storage cap and spending cap**, plus provision of approved credentials for the access gate |
| National processing architecture | Both routes specified and measurable; tolerances fixed | Pilot results (not yet obtainable without approval) |
| National inputs and primary method | 8-year coverage, baseline/platform matrix, cloud statistics in hand | Final method settings: seasonal windows, observation thresholds, **Sentinel-1 role** (V3), missing-data rules |
| Reference and validation | Landsat/Garba/RSIS/NIHSA evidence assembled; strategy drafted | **Probability-sample design (V4)**, Garba licence (V1), NIHSA request authorisation (V2), Ramsar polygons (V5) |
| Supporting-dataset licences | 7 of 8 documented | GloFAS licence text, WorldPop canonical terms, CHIRPS version choice (R26) |
| CHIRPS version selection | v2.0 and v3.0 both span 2018–2025 | Researcher choice of one version/grid/aggregation (R14) |

---

## 4. What was **not** done in Task 8 (explicit non-actions)

- No imagery, rasters or reference datasets downloaded (metadata/index queries only).
- No classification, compositing, raster processing or analytical scripts executed.
- No packages installed, upgraded or removed; `requirements-environment-freeze.txt` unchanged.
- No protocol, method setting or approved decision changed.
- No credential, token, key or password read, printed, logged or stored; all probes anonymous.
- No commits, pushes or any git operation performed.

---

## 5. Evidence index

| Deliverable | Path (under `nigeria-freshwater-dynamics-2018-2025/`) |
|---|---|
| Acquisition readiness verification | `docs/reports/acquisition_readiness_verification.md` |
| National coverage matrix (8 datasets) | `docs/datasets/national_coverage_matrix.md` |
| Validation reference assessment | `docs/datasets/validation_reference_assessment.md` |
| Controlled pilot design | `docs/reports/controlled_pilot_design.md` |
| This report | `docs/reports/acquisition_stage_risk_updates.md` |
| Recorded probe results (Task 8) | `docs/api/acquisition_readiness_probe_evidence.json` |
| Prior CDSE probe rounds | `docs/api/copernicus_probe_raw.json`, `copernicus_probe_round{3,5,6,7,8}_raw.json` |
| Risk register / decision log | `docs/reports/methodological_risk_register.md`, `docs/reports/decision_log.md` |

---

## 6. Readiness status

**A. READY FOR CONTROLLED PILOT**

**Justification.** The verification closed the questions that could be answered without
downloads: Sentinel-2 and Sentinel-1 are discoverable in **every quarter of all eight years**
(168,265 and 17,657 products respectively over the national rectangle), with platform/baseline
heterogeneity characterised and the 2025 surge proven to be the S2C satellite rather than
duplicate reprocessing; point-level continuity holds at 16/16 sites for S2 and 15/16 months for
S1 (one documented local swath gap); all eight supporting datasets span or contextualise
2018–2025 from national/global official sources; cloud and clear-scene scarcity in the humid-south
wet season is measured rather than assumed; capacity limits are quantified (≈445 TB national
archive vs 124.4 GB free disk, 179-tile footprint); the openEO route is confirmed capable
(S2 + S1 collections, `sar_backscatter` present, 10,000 credits/month with documented
conversion factors); and a controlled pilot design with pre-agreed QC tolerances, measured
metrics and stop rules is written. The remaining unknowns (authenticated access, credit burn
rate, usable-observation counts) are precisely what the pilot is designed to measure, and each
is a gated step with a stop rule rather than an unbounded exposure.

**Approvals still required before the pilot may run:**

1. **Pilot scope approval** — the three AOIs (OBU, LOK, NGU), the 2018/2025 × dry/wet windows,
   and the 12 workload cells as specified in the [controlled pilot design](controlled_pilot_design.md) §2–§4.
2. **Access approval** — authorisation to obtain and use CDSE (and, if selected, CDS/EWDS)
   credentials for the step-1/step-2 gate, with the standing rule that credentials are never
   read, printed, logged or stored in any document.
3. **Caps** — an approved **storage cap** (staging ceiling per cell, with disk re-measured
   immediately before execution) and a **spending/credit cap** for openEO, plus a rule that
   exceeding either stops the run.
4. **Tolerances** — sign-off on the §5 QC tolerances (mask ≥99 %, index ≤0.02, class ≥98 %,
   change ≥95 %, determinism and provenance rules) as binding before any result is seen.
5. **Validation-reference decisions** — selection of the probability-sample design (V4),
   authorisation of an NIHSA data request (V2), and confirmation of the Garba et al. data
   licence (V1); confirmation of whether the primary method will include Sentinel-1 (V3), since
   that determines SAR-reference independence.
6. **Supporting-dataset decisions** — CHIRPS version/grid/aggregation choice, and confirmation
   of the outstanding licence texts (GloFAS, WorldPop terms, Ramsar/RSIS) before any
   redistribution of derived products.
7. **No national acquisition** — the status supports planning for a bounded pilot under its
   separate execution gate. National acquisition, national processing and any archive download
   remain unauthorised and require a separate decision.

**Stop point.** Task 8 ends here. No further action will be taken until the researcher
reviews this report and either grants the approvals above or directs changes.

---

## 7. Task 9 cross-reference (added 2026-12-11)

Task 9 recorded the researcher's **preliminary** decisions on the approvals listed in §6 and
prepared the gate material. **Status A above is unchanged, and the pilot is still not
authorised to run.**

| §6 approval | Now recorded in | State |
|---|---|---|
| 1. Pilot scope (AOIs, windows, 12 cells) | [Decision log — Task 9](decision_log.md) P1–P5; [AOI proposals](../datasets/pilot_aoi_proposals.md) | Scope approved **in principle**; **final AOI geometries pending approval (G1)** |
| 2. Access approval | [Approval register §3](researcher_approval_register.md) | **Signed 2026-12-11 (limited scope)** — one credential/access test performed: CDSE token + asset entitlement verified, openEO OIDC login verified (§3.0); no imagery downloaded, zero credits consumed |
| 3. Caps (storage, credits) | [Gate checklist G5–G6](pre_pilot_gate_checklist.md) | **Set:** 20 GB per cell (ceiling, not target; disk re-measured before execution) and **500 credits total for the whole pilot — hard aggregate, no top-up** |
| 4. QC tolerances | [Gate checklist G7](pre_pilot_gate_checklist.md) | **Frozen and binding** |
| 5. Validation references (V1–V5) | [Approval register §4](researcher_approval_register.md) | **All pending** — no contact with NIHSA, no reference downloads |
| 6. Supporting-dataset decisions | [Approval register §5](researcher_approval_register.md) | Licence verification **partial**; **redistribution not granted**; CHIRPS v3.0 recommended |
| 7. National acquisition | [Decision log P9](decision_log.md) | **Prohibited** pending separate explicit approval (R26/R11 context unchanged) |

Risk-register changes from Task 9: **none.** R22–R29 stand as written in §2; the gate
material in the approval register and gate checklist is the mitigation vehicle for R23
(credit burn), R24 (entitlement) and R26 (licence gaps).
