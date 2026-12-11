# Controlled Pilot Design — Local vs openEO

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018–2025)
**Task:** 8 — controlled pilot plan comparing the local and openEO/cloud routes
**Date:** 2026-12-11
**Status:** design only. **No imagery has been downloaded and no processing has been run.**
This document defines what the pilot *would* do once authorised. It does not authorise
acquisition, national processing or any download.

**Basis:** [research readiness report §9](research_readiness_report.md#9-task-7--processing-strategy-and-acquisition-gate)
(Task 7 recommendation), [acquisition readiness verification](acquisition_readiness_verification.md)
(Task 8 measurements), and the [decision log](decision_log.md) outstanding-decisions table.

---

## 1. Objective and decision to be made

**Objective:** determine, with measured evidence, whether the national 2018–2025 series should
be produced (a) locally, (b) on openEO/CDSE cloud, or (c) as a documented hybrid — and to
freeze the method settings that both routes must implement identically.

**The pilot answers five questions:**

| # | Question | Measurement |
|---|---|---|
| P1 | Do both routes produce **equivalent outputs** from the same inputs and rules? | Output agreement within pre-agreed tolerances (§5) |
| P2 | Does **authenticated CDSE asset access** actually work, and at what quota? | Day-one token + single-asset download test (§7.1) |
| P3 | What does one tile-season cost in **disk, RAM, runtime and credits**? | Instrumented runs on both routes (§6) |
| P4 | How many **usable observations** exist per area/season/year? | Cloud/valid-observation counts before thresholds are fixed (§4.4) |
| P5 | Is **SAR alone** sufficient for wet-season extent where optical is unusable? | Cross-route SAR output vs sparse optical/independent reference |

**Out of scope:** national archive download, classification of the full country, any change to
[`requirements-environment-freeze.txt`](../../requirements-environment-freeze.txt), any commit
or push, and any spending without an explicit cap.

---

## 2. Test areas (three contrasting strata)

Small, contrasting windows — chosen from the verified probe sites, one per climatic stratum:

| Stratum | Site | Coordinates | Why this stratum |
|---|---|---|---|
| **Humid south** | **OBU** | 8.33 °E, 6.08 °N | Wet-season cloud median 93–98 %, **0 scenes ≤40 % cloud** in Jul–Oct (2018 and 2025); tests SAR-led wet-season handling and the hardest optical case |
| **Central floodplain** | **LOK** | 6.74 °E, 7.80 °N | Transitional: dry season well supplied (7 scenes ≤20 % in 2025), wet season unusable optically (median 85 %); tests mixed optical/SAR rules |
| **Drier north** | **NGU** | 10.46 °E, 12.88 °N | Best optical supply (2025 wet: 11 scenes ≤40 %; 2025 dry: 7/7 clear Landsat); tests the route where optical is viable year-round |

**Geometry:** a bounded MGRS tile or a fixed small polygon per stratum (recommend one 10 km × 10 km
cell per stratum initially, expanding to one full tile only if tolerances pass). Exact AOI shapes
are fixed **before** the pilot so both routes see identical inputs.

**Deliberate exclusions:** no nationwide run, no BIR-area summer-2025 SAR window (that point has a
known local swath gap, verification §5.2 — it would test an outage rather than a method).

---

## 3. Temporal design

| Dimension | Choice | Rationale |
|---|---|---|
| **Years** | **2018 and 2025** (early + late) | 2018 = N0500 baseline, S2A+S2B, S1A+S1B; 2025 = N0511 baseline, S2A+S2B+**S2C**, S1A+**S1C**. Maximises baseline/platform contrast — exactly what R18 asks us to test |
| **Seasons** | **Dry (Jan–Mar)** and **wet (Jul–Oct)** | Dry = optical-viable; wet = SAR-critical. Matches the cloud statistics already collected |
| **Optional middle year** | 2022 or 2023 (N0510) | Only if baseline-harmonisation results (Q2) are ambiguous after 2018/2025 |

Each run therefore = 3 strata × 2 years × 2 seasons = **12 bounded workload cells** per route,
plus one overlap cell repeated for determinism checks.

---

## 4. Workloads (identical on both routes)

### 4.1 Fixed inputs and rules (held constant across routes)

- Same AOI geometry, same date windows, same Sentinel product types (S2 L2A, S1 IW GRD),
  same band set, same grid/CRS, same cloud/shadow mask, same compositing rule, same
  observation-count threshold, same output formats.
- Every input product's **name, baseline, platform, orbit and tile** recorded per output
  (provenance parity).
- Any unavoidable route difference (e.g. backend processor version, resampling default) is
  logged as a **declared difference**, not silently absorbed.

### 4.2 Workload A — observation inventory (both routes)

Count and list, per cell: distinct sensing dates, distinct (date, orbit) pairs, cloud
distribution, valid-pixel fraction after masking, platform/baseline mix.
*This is metadata-light and cheap on both routes; it establishes whether usable coverage
exists at all.*

### 4.3 Workload B — seasonal composite + water index (both routes)

Produce a dry-season and a wet-season composite per cell with a water index (e.g. NDWI/MNDWI
family) and a SAR backscatter composite (S1) with `sar_backscatter` on cloud /
terrain-flattening settings recorded. Export the composite, the valid-observation count layer
and the mask layer.

### 4.4 Workload C — change signal between 2018 and 2025 (both routes)

Difference of like-for-like composites (2025 − 2018) within each stratum and season, with the
valid-observation mask intersected so that "no observation" is never reported as "no change"
(R20).

### 4.5 What is explicitly *not* run

National classification, national mosaics, national archive staging, any model training on
held-out reference points.

---

## 5. Pre-agreed QC tolerances

Agreed **before** execution; a failure is a finding, not a reason to move the goalposts.

| Check | Tolerance | Rationale |
|---|---|---|
| **Observation inventory parity** | Identical distinct (date, orbit) sets for the same cell/window on both routes (difference = 0) | If routes see different inputs, no output comparison is meaningful |
| **Valid-area mask agreement** | ≥ **99 %** of pixels agree on valid/invalid | Allows only boundary/resampling effects |
| **Water-index value agreement** | Median absolute difference ≤ **0.02** NDWI units; ≥ **95 %** of valid pixels within ±0.05 | Well inside typical index noise; larger differences indicate a pipeline discrepancy |
| **Classified water/non-water agreement** | ≥ **98 %** pixel agreement on the shared valid mask | Below this, the routes are not producing equivalent products |
| **Change-layer agreement** | ≥ **95 %** pixel agreement on the intersected valid mask | Change layers amplify small differences; 95 % is the floor |
| **Determinism** | Re-running the identical job on the same route reproduces outputs byte-identical **or** within the value tolerances above, with any difference explained | Distinguishes route difference from run-to-run noise |
| **Usable-observation floor** | Report, do not pass/fail: cells with < **3** valid observations per composite must be flagged | Informs R8; expected to fail in humid-south wet season — that is a result, not a defect |
| **Provenance completeness** | 100 % of output products carry input product names, baselines, platforms, mask rules and job parameters | Reproducibility requirement |

---

## 6. What is measured (the actual pilot outputs)

### 6.1 Per route, per cell

| Category | Metrics |
|---|---|
| **Capacity** | Peak RAM, peak disk (staged inputs + intermediates + outputs), output size, wall-clock time (including queue and transfer), throughput (scenes/hour) |
| **Reliability** | Job failures, retries, partial results, resume behaviour, timeout behaviour |
| **Cost** | **Local:** transfer volume, disk consumed, elapsed time, electricity/effort not modelled. **openEO:** credits consumed per job (sync vs batch), remaining monthly balance, egress volume |
| **Reproducibility** | Parameters, backend/processor versions, ability to replay a finished job after the fact |
| **Quality** | All §5 tolerances |

### 6.2 Local capacity reality check (already measured)

| Fact | Value | Source |
|---|---|---|
| Free disk at audit | **124.4 GB** of 237.3 GB (re-check immediately before the pilot) | [requirements inventory](requirements_inventory.md) |
| S2 L2A full scene | 2.39 GB (43 assets) | [verification §9](acquisition_readiness_verification.md) |
| S1 GRD full scene | 2.44 GB (11 assets) | verification §9 |
| One full month nationally (1,644 S2 products) | ≈ **3.9 TB** — ~31× free disk | verification §6, §9 |
| Full 2018–2025 national archive | ≈ **445 TB** (S2 ≈ 402 TB + S1 ≈ 43 TB) | verification §9 |
| National tile footprint | **179 distinct MGRS tiles** (June 2024) | verification §6 |
| Local staging rule | **Bounded batches only**; stage a cell, process, retain outputs, release inputs. No archive building | R11 |

**Implication:** the local route is viable **only** as a windowed/streamed pipeline. The pilot
must prove that one cell fits comfortably inside the disk budget with headroom for retries
(recommended working ceiling for a single cell: **≤ 20 GB staged at once**, i.e. ~8 full scenes
or ~50 band-subset scenes concurrently).

### 6.3 openEO credit economics (already measured)

| Item | Value |
|---|---|
| Free allowance | **10,000 credits/month** (20,000 on collaborative accounts) |
| Sync request | 7 credits |
| Batch job fixed cost | 2 credits |
| Documented example (10 ha NDWI series) | **8.2 credits** = 3.9 (memory) + 2.3 (CPU) + 2 (storage) |
| Conversion factors (CDSE, March 2026) | 13,400,773 mb-s = 3.64 GB-hours = 3.9 credits; 5,099 CPU-s = 1.4 CPU-hours = 2.3 credits |
| Vendor guidance | start at 10 ha at 10 m |
| Unknown | **credits per m² per composite** — must be measured, never extrapolated from the 10 ha example |

**Reporting rule:** the pilot must publish a **measured credit rate** (credits per cell, and
credits per km² of composite) and then state the implied monthly national cost against the
10,000-credit allowance. If the extrapolated national requirement exceeds the allowance, the
cloud route is **not viable at the free tier** and that must be stated plainly in the decision
log rather than assumed away.

---

## 7. Execution sequence (only after authorisation)

| Step | Action | Gate |
|---|---|---|
| 0 | Researcher approves AOIs, dates, workloads, tolerances, storage cap and spending cap | **Approval required** |
| 1 | **Access test:** obtain a CDSE token using approved credentials (never logged/stored in docs), fetch **one** S2 and **one** S1 asset, verify checksums and quota headers | Fails → route blocked, stop |
| 2 | **Account test:** confirm openEO login, collections `SENTINEL2_L2A` and `SENTINEL1_GRD`, and remaining credits | Fails → route blocked, stop |
| 3 | Workload A on both routes (observation inventory) | Parity check (§5) |
| 4 | Workloads B and C on both routes, dry and wet, 2018 and 2025 | All §5 tolerances |
| 5 | Instrumentation review: disk/RAM/credits/runtime/reliability recorded | Data complete |
| 6 | Baseline sensitivity spot-check: same index on N0500 vs N0511 for one overlapping date/area (Q2) | Informative, not pass/fail |
| 7 | Write results into the [decision log](decision_log.md) and [risk register](methodological_risk_register.md); recommend a route | Researcher decides |

**Stopping rules:** any credential exposure, any tolerance breach that cannot be explained,
disk usage exceeding the approved cap, or credit burn exceeding the approved cap → stop and
report.

---

## 8. Decision criteria for the national architecture

Ranked — **quality first, then reliability, then cost/capacity** (per Task 7):

1. **Quality:** both routes must pass §5 tolerances. If only one passes, that route wins
   regardless of cost.
2. **Reliability:** failure/retry rates and replayability over 12 cells.
3. **Capacity:** can the route plausibly cover 179 tiles × 8 years × 2 seasons within the
   approved time and money envelope? Local must fit the disk budget by streaming; cloud must
   fit the credit allowance by measured rate.
4. **Reproducibility:** identical parameters, recorded versions, ability to re-run later.
5. **Cost:** total estimated cost, stated with the assumptions that produce it.

If both pass and neither dominates, the fallback recommendation is **hybrid**: cloud for
national-scale compositing and archival of derived products, local for bounded
interpretation, validation and analysis — with the split recorded in the decision log.

---

## 9. Limitations and open questions for this design

1. **AOI geometry is provisional** — final tile/polygon selection happens at step 0.
2. **Credit rate is unknown** until step 4; all national cloud-cost figures are provisional.
3. **The humid-south wet-season cell may fail the usable-observation floor by design** — the
   pilot must report that honestly rather than adjusting the window until it passes.
4. **Disk at audit (124.4 GB) is stale** — re-measure before step 3.
5. **Authenticated access has never been tested** (P2) — steps 1–2 may fail, in which case the
   cloud route cannot be compared at all and the finding is "cloud route blocked pending
   entitlement".
6. **No field data** will be collected during the pilot; the pilot compares routes, it does
   not validate the science.
7. **SAR independence caveat:** if the primary method uses Sentinel-1, SAR-based reference
   interpretation is no longer independent (validation assessment V3).

---

**Cross-links:** [acquisition readiness verification](acquisition_readiness_verification.md) ·
[validation reference assessment](../datasets/validation_reference_assessment.md) ·
[national coverage matrix](../datasets/national_coverage_matrix.md) ·
[acquisition stage risk updates](acquisition_stage_risk_updates.md) ·
[decision log](decision_log.md) · [risk register](methodological_risk_register.md)
