# Alternative Platform Assessment — Task 15

**Date:** 2026-12-12. **Status:** Documentation and public-evidence assessment only. No imagery
was downloaded, staged or processed; no authentication test, provider job or credit consumption
was performed. Nothing in this document selects an execution route or authorises the pilot.

**Question.** The controlled pilot currently compares a bounded local CDSE route with CDSE
openEO. This assessment asks three things: (1) whether another platform could replace or back up
openEO **without changing the approved science**; (2) whether any platform supplies an
**enforceable spending bound** that would close blocker B; and (3) whether a **new controlled
preflight** should be designed for any alternative.

**Preserved unchanged:** the all-Nigeria 2018–2025 scope, the three AOIs, the unified
optical–SAR methodology, S1 and S2 inputs, both LOK tiles (`T32NKP`, `T31NHJ`), the 20 m
EPSG:6933 lattice, half-month compositing with explicit missingness, the G7 class/change
scoring and tolerances, the independent-validation requirements, the 20 GB per-cell limit and
the 500-credit aggregate ceiling. No separate seasonal classifiers are introduced. The existing
openEO implementation and the Task 13 route specification are retained, not replaced.

**Evidence key:** **[V]** verified from public documentation or an anonymous catalogue query on
2026-12-12 · **[I]** interpretation · **[R]** recommendation · **[U]** unresolved or missing
information · **[A]** researcher approval required.

---

## 1. Decision summary

| Platform | Fit to the frozen recipe | Effect on blocker B | Recommended role |
|---|---|---|---|
| **Local Python over CDSE STAC/S3/COG** | **[V]** Only route that exposes the pinned assets, local RTC, DEM choice, masks and grid directly. S2 objects are JP2 (not COG); network JP2 reads depend on layout. | **[U]** No provider cap; local guards are design-only and not provisioned. | **Primary architecture** (unchanged local route). |
| **CDSE openEO** | **[V]** Native S1/S2 collections and `sar_backscatter`; the 2026-12-11 release adds a gamma0 RTC variant and accurate S2 viewing angles. Backend DEM identity, source pinning and clipping behaviour **[U]**. | **[U]** Monthly credit allowance and `budget` field are quotas, not a proven all-in ceiling. | **Retained comparison route** under the existing G7 gate. |
| **Google Earth Engine (noncommercial)** | **[V]** S1 GRD is pre-processed to σ° with SRTM/ASTER DEM; not the approved γ° terrain-corrected recipe with GLO-30. 2017–2018 S2 L2A is documented as not yet global. | **[V]** Quotas are **not hard cut-offs**; restricted mode continues at reduced throughput. | **Rejected for core production.** |
| **Microsoft Planetary Computer** | **[V]** S1 GRD, S1 RTC (Catalyst/PlanetDEM, UTM), S2 L2A COGs, GLO-30. **[V]** 2018 LOK S2 items use older baselines than CDSE; **0 exact product matches** in the 2018 dry/wet windows. 2025 matches exactly. | **[U]** Data free; no spend-cap service for the user's own compute. | **Fallback A**, conditional on a re-frozen recipe and parity evidence. |
| **Element 84 Earth Search** | **[V]** `sentinel-2-c1-l2a` COGs at baseline ≥5.0 match CDSE products **exactly in all four LOK windows**. S1 GRD is requester-pays; no S1 RTC collection (404). | **[U]** No cap; S1 egress billed to the requester's AWS account. | **Fallback B for S2 only**, with S1 kept on CDSE. |
| Other candidates (WEkEO, DE Africa, commercial Sentinel Hub) | **[U]** No evidence gathered; WEkEO is not an approved route. | **[U]** Unknown. | **Not recommended**; out of scope for this task. |

**Bottom line.** No platform closes blocker B: none supplies a provider-enforced 500-credit (or
equivalent all-in) ceiling covering failures, retries, cancellation tails and concurrent
requests. Replacing openEO does not remove the need for the local enforcement controls in §5.
Earth Engine cannot reproduce the approved S1 recipe without a methodology change and new
approvals, so it is not a drop-in alternative. Planetary Computer and Earth Search are viable
**for specific components** (S2 COGs; PC S1 RTC), but only after an explicit re-freeze of
baselines, DEM and RTC implementation.

---

## 2. Evaluation criteria

The ten criteria below are derived from the frozen requirements, not from general platform
features.

| ID | Criterion | What the approved study requires |
|---|---|---|
| C1 | Input identity and revision parity | Same immutable S1 GRD and S2 Collection-1 L2A revisions as the pinned inventory, per AOI/window; both LOK tiles retained and deduplicated by (sensing date, relative orbit). |
| C2 | S1 radiometry and terrain correction | Linear γ° terrain-corrected backscatter, paired VV/VH, local incidence angle, shadow/layover/border/noise flags, one pinned DEM release (candidate GLO-30 `2024_1`), defined orbit policy. |
| C3 | DEM and ancillary data | Same DEM identity/version/vertical handling and orbit/annotation availability on the route actually used. |
| C4 | Optical handling | Collection-1 L2A bands B02/B03/B04/B08/B11/B12, SCL, BOA offset applied once, fill/saturation masking before interpolation. |
| C5 | Geometry and compositing control | 20 m EPSG:6933 north-up lattice, AOI mask/fractions, halo bounds, half-month medians, explicit nulls and source masks. |
| C6 | Access and authentication | Read-only, bounded access to individual objects/windows; no full-scene staging; predictable credential model. |
| C7 | Transfer and storage limits | Documented quotas/throttles, per-object byte bounding and a path to the 20 GB per-cell cap. |
| C8 | Compute, concurrency and runtime | One active job, bounded memory/decoder use, predictable runtime; no hidden backend concurrency. |
| C9 | Cost and enforceability | Documented cost model **and** an enforceable hard bound (not an alert, quota or throttle). |
| C10 | Terms, provenance and national feasibility | Terms compatible with the research use; reproducible provenance; credible path beyond the pilot (national scale). |

---

## 3. Platform assessments

### 3.1 Local Python over CDSE STAC/S3/COG (incumbent local route)

| Criterion | Finding |
|---|---|
| C1 | **[V]** CDSE STAC/OData exposes product-level metadata and both LOK tiles in every window; S1 has a COG-SAFE archive and S2 L2A is distributed as JP2. Exact pins are possible because the local route reads individual objects. |
| C2 | **[V]** The route can implement RTC locally from GRDH plus annotations. No installed compatible RTC engine was established in the repository; this remains a Task 13 verification item. |
| C3 | **[V]** DEM is selectable, so the GLO-30 candidate can be pinned by the project. |
| C4 | **[V]** JP2 and SENTINEL2 drivers are present; SCL is a separate object. |
| C5 | **[V]** Full control of lattice, halo, mask, mosaic order and half-month reduction. |
| C6 | **[V]** S3/OData/STAC with the existing CDSE credential route; earlier limited HEAD entitlement evidence exists. |
| C7 | **[V]** CDSE publishes **12 TB/month (IAD) and 0.1 TB/month (DAD)** transfer, after which throughput is **throttled to 1 MB/s** — a quota and throttle, not a spend cap. |
| C8 | **[V]** Local, so one-job and memory limits can be enforced with OS controls (§5). |
| C9 | **[U]** No provider cap. Local guards are documented but not provisioned or demonstrated. |
| C10 | **[V]** Sentinel data terms apply; provenance is fully recorded locally. National scale is limited by disk and transfer (§7), not by the platform contract. |

**Assessment.** The only route that can satisfy C1–C5 without changing the frozen recipe. Its
weakness is operational, not architectural: bounded reads, RTC integration and enforceable local
limits are still unproven (blocker A and the local half of blocker B). The 2026-12-11 openEO
release does not change the local route.

### 3.2 Google Earth Engine (noncommercial)

| Criterion | Finding |
|---|---|
| C1 | **[V]** EE's `COPERNICUS/S1_GRD` is a pre-processed collection, not the raw GRDH revisions pinned by the project; S2 L2A is a separate EE collection with its own ingestion history. **[V]** EE documents that 2017–2018 S2 L2A coverage is **not yet global**, which puts the 2018 windows at risk. |
| C2 | **[V]** EE S1 GRD is delivered as **σ° in dB**, terrain-corrected with **SRTM/ASTER**, not γ° with GLO-30. Substituting it changes the approved radiometry and DEM, and therefore the science. |
| C3 | **[V]** GLO-30 is available as a separate asset (`cop-dem-glo-30`-class), but the S1 collection's own correction is not re-derivable to the approved recipe. |
| C4 | **[V]** S2 L2A and SCL are available, but the collection is not the pinned CDSE Collection-1 product set. |
| C5 | **[I]** Grid and compositing are programmable (`reduceRegions`, etc.), but output is an EE computation whose intermediate provenance is less directly inspectable than local files. |
| C6 | **[V]** Account-based access; assets are already ingested. Export is a separate job. |
| C7 | **[V]** Export and batch limits apply (interactive requests ≤5 min; batch ≤10 days). |
| C8 | **[V]** Quotas are **not hard cut-offs**: exceeding a tier moves the account into **restricted mode at reduced throughput**, and the EECU daily limit is approximate. |
| C9 | **[V]** Noncommercial tiers since 2026-04-27: Community **150** and Contributor **1,000 EECU-hours**, Partner up to **100,000** (published tiers). There is **no hard spend cap**; restricted mode is a throttle. |
| C10 | **[I]** Terms are noncommercial; a national-scale workflow would still face EECU limits and export constraints. |

**Assessment.** EE fails C1 and C2 for the approved recipe. Using it would require changing the
S1 input, DEM and radiometry — a methodology change with new approvals — and the 2018 coverage
risk is unresolved. Its quota model is explicitly not a hard ceiling, so it cannot close blocker
B either. **Not a drop-in alternative.**

### 3.3 Microsoft Planetary Computer

| Criterion | Finding |
|---|---|
| C1 | **[V]** STAC exposes S1 GRD, S1 RTC, S2 L2A COGs, HLS and GLO-30, and anonymous probes found suitable items in every year 2018–2025 for the LOK bbox. **[V] But the 2018 LOK S2 items carry older processing baselines than CDSE Collection-1; probing found 0 exact product matches in the 2018 dry/wet windows.** The 2025 windows match exactly. |
| C2 | **[V]** `sentinel-1-rtc` is produced by Catalyst with **PlanetDEM** in **UTM**, IW only. That is **not** the approved GLO-30 γ° recipe: DEM source, projection handling and processor differ. |
| C3 | **[V]** GLO-30 is available (`cop-dem-glo-30`), but the RTC product's internal DEM remains PlanetDEM. |
| C4 | **[V]** S2 L2A COGs are directly readable; SCL is included. Baseline mismatch is the blocker for 2018. |
| C5 | **[V]** COG reads give full control of lattice and compositing; the RTC product is pre-rectified and would need reprojection to EPSG:6933. |
| C6 | **[V]** Anonymous STAC works; **RTC assets need a SAS token**, and SAS tokens last about 24 hours, so a long job needs a token-refresh path. |
| C7 | **[V]** SAS issuance is rate-limited; egress limits apply to bulk reads. No storage cap for the user's own compute. |
| C8 | **[V]** Compute is bring-your-own (Azure or elsewhere); PC does not schedule or cap it. |
| C9 | **[V]** Data are free; there is **no spend-cap service** for the user's compute. Azure budgets do **not** stop consumption. |
| C10 | **[I]** Terms are permissive for research; provenance is good. National scale would be an egress/transfer problem, not a platform-contract problem. |

**Assessment.** PC is the strongest **fallback for S2 COGs and supplementary S1 RTC**, but in the
2018 windows it is **not revision-parity**: a direct substitution would silently change input
products. The RTC product also changes the DEM and processor. It is usable only after a recorded
re-freeze of baselines and RTC/DEM equivalence, and it provides no enforceable cap.

### 3.4 Element 84 Earth Search (AWS Open Data)

| Criterion | Finding |
|---|---|
| C1 | **[V]** `sentinel-2-c1-l2a` COGs at baseline ≥5.0 match CDSE Collection-1 products **exactly in all four LOK windows**; this is the closest S2 identity match found. S1 GRD is present but **requester-pays**. |
| C2 | **[V]** No S1 RTC collection (404). S1 GRD would still need local RTC. |
| C3 | **[V]** GLO-30 is available through the companion `cop-dem-glo-30` collection on the same STAC. |
| C4 | **[V]** S2 L2A COGs with SCL; exact baseline parity on the sampled windows. |
| C5 | **[V]** Full local control of lattice/compositing. |
| C6 | **[V]** S2 C1 bucket is public in `us-west-2`; S1 bucket is in `eu-central-1` and requester-pays. Anonymous STAC works. |
| C7 | **[V]** No documented quota; egress is the user's responsibility. S1 reads incur requester-pays charges. |
| C8 | **[V]** Compute is bring-your-own; no scheduling or cap. |
| C9 | **[V]** S2 free; S1 requester-pays. No spend-cap mechanism; AWS Budgets do not block spend (except for specific services). |
| C10 | **[U]** Documentation is best-effort with **no SLA**, and missing items are a known issue. Retrieved products matched on all four sampled windows, but completeness across 2018–2025 is **[U]**. |

**Assessment.** Best available **S2 component fallback** (exact baselines, COGs), but not a
complete route: no RTC, requester-pays S1 and no SLA. Any use must keep S1 on CDSE and treat item
completeness as an explicit check.

### 3.5 Candidates not assessed

| Candidate | Why not assessed |
|---|---|
| WEkEO | Not an approved alternate route; no evidence gathered. |
| Digital Earth Africa | No verified collection/revision mapping for this study; not queried. |
| Commercial Sentinel Hub / Sentinel Hub cloud | Commercial terms not reviewed; likely incompatible with the no-new-spend constraint. |
| AWS Open Data registry | Used only as an index pointing to Earth Search; no independent STAC tested. |

No recommendation is made for any of these. Absence of evidence is not a rejection of their
technical merit; it means they cannot be relied on in this assessment.

---

## 4. Resource-control taxonomy

Blocker B asks for an **enforceable all-in bound**, not a warning. The five control classes are
not interchangeable:

| Class | What it does | What it does **not** do | Examples found |
|---|---|---|---|
| **Provider-enforced hard cap** | Rejects or stops work at a fixed aggregate amount, including failures/retries | — (this is what blocker B requires) | **None identified for this pilot.** |
| **Monthly quota / allowance** | Resets each period; caps a bucket, not the project | Does not bound the pilot total, renewals or other billable paths | CDSE openEO ~10,000 credits/month typical; CDSE 12 TB/month (IAD) transfer; EE tier EECU-hours/month. |
| **Throttling / rate limit** | Slows or queues excess use | Does not stop spend or transfer; the work can still complete later | CDSE 1 MB/s after transfer quota; EE restricted mode at reduced throughput; PC SAS/egress rate limits. |
| **Client-side monitoring / budget** | Alerts, estimates, local ledgers and locks | Can be bypassed, crash, or miss provider-side charges; GCP budgets are **alerts-only** (spend-cap budgets only for supported services); Azure budgets **do not stop consumption**; AWS Budgets **do not block** (except Bedrock/Kiro). | Local dispatcher/ledger (design only); cloud budget tools. |
| **Retrospective billing / reconciliation** | Detects overrun after the fact | Cannot prevent it | CDSE billing view; posted-charge reconciliation. |

**[R]** Blocker B remains open on every platform. A platform may be adopted only with a
provider-enforced pilot allowance at or below 500 (or equivalent documented all-in per-job
ceilings that serialise every charge), as required by the
[resource enforcement plan](pilot_resource_enforcement_plan.md#1-what-can-enforce-a-limit).
No test job may be launched to discover whether a cap works.

---

## 5. Proposed enforceable local limits (not provisioned)

These controls bound the **local route**; they do not bound a cloud backend's charges, so they
cannot close blocker B for openEO. All values are proposals requiring approval and a refusal
demonstration on disposable non-research fixtures before any authorised run.

| Control | Proposed mechanism | Draft limit | Enforcement point | Evidence required |
|---|---|---|---|---|
| Per-cell staging | Fixed-size VHDX (or equivalent confined volume) attached to the cell workspace | **20,000,000,000 bytes** usable, no unmetered spill | Volume size + pre-write reserve; OS refuses writes beyond the volume | Refusal test at the boundary; peak logical and physical bytes recorded |
| Aggregate acquisition | Append-only byte ledger written by the reader, plus a pilot-wide ceiling | **13 × 20 GB = 260,000,000,000 bytes** (conservative derived bound; actual clipped need to be estimated at freeze) | Reader refuses a range/object that would exceed the ledger ceiling | Ledger replay; refusal test |
| Per-object range cap | Cumulative range-byte cap per object, including metadata/header seeks | Set per asset at freeze from the pinned object size (no value invented here) | Reader validates `206`/`Content-Range`, aborts on full-body fallback | Range trace for every object |
| Scratch | Same confined volume; redirect `TEMP`, GDAL block cache and VSI/JP2 caches; one window at a time | No separate unscoped scratch; caches bounded | Process environment + GDAL config; monitor peak | Confinement test; no writes outside the volume |
| One active job | Dispatcher with exclusive persistent lock and reserving ledger | **1** active job (submission through settlement) | Admission before every billable action; lock survives restart | Lock/restart test; no duplicate launch |
| Runtime / memory | Windows Job Object: `JobMemoryLimit`, per-process user time, `ActiveProcessLimit`, `TerminateJobObject`; cgroup v2 (`memory.max`, `memory.swap.max`, `cpu.max`, `cgroup.kill`) or Slurm (`ConstrainRAMSpace`, `DenyOnLimit`, `GrpTRESMins`) on Linux | Draft **8 GiB** memory and **6 h** CPU/wall time per cell, to be confirmed against a measured baseline | Job Object/cgroup kill on breach | Kill-on-breach test; measured peak |
| Retry / failure | No automatic retries in HTTP, GDAL or SDK layers; one attempt per cell | **1 attempt**; a retry needs a new approval and a fresh reservation | Dispatcher policy; reservation retained through terminal state | Failure-path test; ledger state after failure |

The draft runtime/memory values are engineering starting points, not measurements. They must be
confirmed against the actual machine before authorisation, and any change recorded at the gate.

---

## 6. Cost and feasibility

No monetary estimates are invented. "Unknown" means the information was not published in the
reviewed material or was not verified for this account. Credits are not converted to currency.

| Platform | Data access cost | Compute cost | Transfer / egress | Published hard-cap mechanism | Missing information |
|---|---|---|---|---|---|
| Local CDSE | No licence fee for Sentinel data (CDSE terms apply) | Own hardware | 12 TB/month (IAD) / 0.1 TB/month (DAD), then 1 MB/s throttle | None provider-side | Bytes per cell; runtime; energy; whether the 12 TB quota applies to the account as used |
| CDSE openEO | Included in the platform | Credits; ~10,000/month typical allowance | Included in the credit model (not separately verified) | Monthly allowance only; `budget` field unproven as an all-in cap | Credits per cell; all-in bound; cancellation/retry accounting |
| Google Earth Engine | Free noncommercial tiers (150 / 1,000 / up to 100,000 EECU-hours per published tier) | EECU-hours | Export/batch limits; no monetary egress quote reviewed | None; restricted mode is a throttle | EECU cost per cell; 2018 S2 coverage at the AOIs; commercial terms (not applicable) |
| Planetary Computer | Data free | Own compute (Azure or elsewhere) | SAS rate limits; Azure egress rates apply to the user's compute | None | Egress price at pilot volumes; 24 h SAS refresh operations; RTC/S2 parity |
| Element 84 Earth Search | S2 free public; S1 requester-pays | Own compute (AWS or elsewhere) | S1 egress billed to the requester; AWS rates | None | Exact S1 egress cost; item completeness across 2018–2025; no SLA |

**Feasibility.** For the pilot's **20 GB per cell**, all routes are technically within one
modest compute node; the binding constraint is not capacity but **enforceability**. For national
scale, every route is an egress/transfer problem (§7).

---

## 7. National-scale implication

**[V]** The national archive is estimated at **≈445 TB** at catalogue sizes, or **≈55–70 TB** for
a band subset, while the pilot drive has **138.47 GB** free. **[I]** At the published CDSE
transfer quota of 12 TB/month, a 55–70 TB subset would take roughly **five months** of exclusive
quota even before throttling and processing, and the Planetary Computer and Earth Engine routes
would face equivalent or stricter egress constraints.

This does not change any decision: national acquisition and processing remain prohibited (P9,
G9–G10), and the pilot remains bounded. It does mean that a **platform choice cannot be justified
by national scale alone**; any national architecture needs its own acquisition, transfer and
storage decision, independent of this assessment.

---

## 8. Primary and fallback architecture recommendation

**[R] Primary — bounded local CDSE.**
Keep the approved local route: CDSE STAC/OData discovery, range-bounded reads of individual S1
COG-SAFE/S2 objects, local RTC with the pinned GLO-30 DEM, the 20 m EPSG:6933 lattice, half-month
compositing and the frozen G7 scorer. This is the only route that preserves C1–C5 without a
methodology change. CDSE openEO remains the **paired comparison route** under the existing gate,
not the production architecture.

**[R] Fallback A — Planetary Computer (component substitution).**
Use PC STAC for S2 L2A COGs and, if needed, S1 RTC. Conditions: (a) a recorded re-freeze of
products/baselines for every window (2018 currently fails exact parity); (b) an explicit
RTC/DEM equivalence or exception decision (PlanetDEM vs GLO-30, UTM vs EPSG:6933 reprojection);
(c) a SAS-refresh path for long jobs; (d) the same local limits as §5. Without (a)–(b) it is not
a parity route.

**[R] Fallback B — Earth Search for S2, CDSE for S1.**
Use `sentinel-2-c1-l2a` COGs, which matched CDSE exactly on all four LOK windows, and keep S1 on
CDSE to avoid requester-pays and the absent RTC collection. Conditions: completeness checks per
window, no-SLA risk accepted in writing, and the same local limits.

**[R] Rejected — Earth Engine for core production.**
It cannot reproduce the approved S1 recipe (σ°/SRTM-ASTER vs γ°/GLO-30), its 2017–2018 S2
coverage is not yet global, and its quotas are not hard cut-offs. Reconsider only if the
researcher explicitly re-scopes the S1 methodology, which is outside this task.

**Rule.** Any fallback requires a new explicit approval, a re-frozen recipe and asset contract,
and the same enforcement evidence. **No fallback closes blocker B**; cloud execution (openEO or
any replacement) remains blocked until an enforceable cap is established.

---

## 9. Preflight decision

**Decision: do not design a new controlled preflight now.**

Reasons:

1. The binding unknowns are unchanged: bounded RTC/DEM, exact revisions, masks and grid on the
   local route, and enforceable resources on any cloud route. The
   [Task 13 paired preflight](clip_safe_route_implementation_specification.md#4-small-paired-preflight--specification-only)
   already tests exactly these on one LOK patch.
2. The alternatives either fail the recipe (Earth Engine) or require a re-freeze before a
   preflight would be meaningful (Planetary Computer 2018 baselines, RTC/DEM). A preflight run
   before that re-freeze would test the wrong contract.
3. A new preflight would add authorised work without resolving blocker B, which is a
   **contractual/enforcement** question, not a measurement question.

If a fallback is later approved, extend the existing preflight with one platform adapter and a
baseline/DEM comparator rather than creating a parallel preflight. No preflight — paired or
fallback — is authorised by this document.

---

## 10. Limits of this assessment

- Evidence is public documentation plus **anonymous** STAC queries on 2026-12-12; no
  authenticated access, entitlement check, job, export or billing operation was performed.
- Year-by-year CDSE queries hit rate limiting (HTTP 429) during probing; results were not
  re-run unthrottled. Catalogue contents and processing baselines can change after the
  assessment date.
- No price quotes, SLAs or performance benchmarks were verified. "Unknown" cells are genuine
  gaps, not estimates.
- No scientific method, tolerance, scoring rule or validation requirement was changed. The
  existing openEO implementation, Task 13 specification and Task 14 diagnostic are retained.

**Sources (accessed 2026-12-12):**

- [Google Earth Engine noncommercial tiers](https://developers.google.com/earth-engine/guides/noncommercial_tiers),
  [usage and quotas](https://developers.google.com/earth-engine/guides/usage),
  [Earth Engine pricing](https://cloud.google.com/earth-engine/pricing).
- [CDSE quotas](https://documentation.dataspace.copernicus.eu/Quotas.html),
  [CDSE S3 access](https://documentation.dataspace.copernicus.eu/APIs/S3.html),
  [CDSE openEO](https://documentation.dataspace.copernicus.eu/APIs/openEO/openEO.html),
  [openEO 2026-12-11 release note](https://dataspace.copernicus.eu/news/2026-12-11-whats-new-openeo-gamma0-rtc-backscatter-and-accurate-sentinel-2-viewing-angles).
- [Planetary Computer STAC](https://planetarycomputer.microsoft.com/docs/quickstarts/using-the-stac-api/),
  [SAS tokens](https://planetarycomputer.microsoft.com/docs/concepts/sas/),
  [Sentinel-1 RTC tutorial](https://planetarycomputer.microsoft.com/docs/tutorials/sentinel-1-rtc/).
- [Element 84 Earth Search](https://earth-search.aws.element84.com/v1),
  [Earth Search README](https://raw.githubusercontent.com/Element84/earth-search/main/README.md),
  [AWS Open Data registry](https://registry.opendata.aws/).
- Local-control evidence: [Windows Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects),
  [cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html),
  [Slurm resource limits](https://slurm.schedmd.com/cgroup.conf.html).
- Cloud budget caveats: [GCP budgets](https://cloud.google.com/billing/docs/how-to/budgets),
  [Azure budgets](https://learn.microsoft.com/en-us/azure/cost-management-billing/cost-management-billing-overview),
  [AWS Budgets](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-managing-costs.html).
- Project: [blocker register](pre_pilot_blocker_register.md),
  [resource enforcement plan](pilot_resource_enforcement_plan.md),
  [clip-safe route specification](clip_safe_route_implementation_specification.md),
  [integration readiness](pilot_integration_readiness.md),
  [acquisition readiness §9.2](acquisition_readiness_verification.md#92-national-volume-arithmetic-order-of-magnitude-only).
