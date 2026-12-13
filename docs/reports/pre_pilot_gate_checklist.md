# Pre-Pilot Gate Checklist

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018–2025)
**Tasks:** 9–16 — controlled pilot gate record
**Updated:** 2026-12-13
**Status:** **NO-GO for requesting paired runtime preflight; execution not authorised.**
The [blocker register](pre_pilot_blocker_register.md) records remaining clipped-route and hard
resource-control evidence. The engineering-only G7 class/change diagnostic is approved and
verified on synthetic fixtures. Task 16 adds a synthetic-tested local acquisition path but no
execution evidence.

**Companion deliverables:** [researcher approval register](researcher_approval_register.md) ·
[pilot AOI proposals](../datasets/pilot_aoi_proposals.md) ·
[controlled pilot design](controlled_pilot_design.md) ·
[Task 8 risk updates](acquisition_stage_risk_updates.md) ·
[Task 11 infrastructure update](pre_pilot_infrastructure_readiness_update.md) ·
[Task 14 implementation report](task_14_implementation_report.md) ·
[Task 16 local acquisition pipeline](local_cdse_acquisition_pipeline.md)

**Gate rule:** **G1 is approved** and **G2–G3 were signed on 2026-12-11** for the prior limited
access test and provisioning. **G4 has a Task 11 storage snapshot; execution-time recheck and
sign-off remain pending.** G5–G8 apply as set and G9–G10 remain in force. Confirm the pilot's
implementation details against the approved scope, complete applicable rechecks and obtain the
researcher's **separate explicit execution authorisation**. The
[seven design approvals](researcher_approval_register.md#2-task-10-approvals-and-pilot-scope)
stand. Task 14 approves the fixed engineering diagnostic for G7 class/change only; the bounded
route recipe and actual inputs still need to be frozen. Scientific V3/V4 and other reference
decisions remain separate. Neither the preflight nor the full pilot is authorised.

---

## 1. Gate checklist

| # | Gate item | Status | Evidence / where it is defined | Sign-off |
|---|---|---|---|---|
| **G1** | **Researcher approval of final AOI geometries** | ✅ **APPROVED** | Exact 10 km × 10 km [OBU, LOK and NGU polygons](../datasets/pilot_aoi_proposals.md) with approved site names and national containment. State-attribution limitation retained. [Manifest](../datasets/pilot_workload_manifest_proposal.md) includes both LOK tiles with AOI-level deduplication and provenance. | Researcher, recorded 2026-12-11 |
| **G2** | **Researcher approval of access testing** | ✅ **SIGNED (limited scope)** | Approved by the researcher 2026-12-11 ("try and see if it goes through"). Scope: **one credential/access test only** — not the pilot, not downloads, not processing. Results recorded in [approval register §3.0](researcher_approval_register.md): CDSE token **200**, asset entitlement **200 with token / 401 without**, openEO OIDC device login **`AUTH_OK`** + authenticated job list `count=0` (zero credits consumed) | Researcher, 2026-12-11 |
| **G3** | **Account credentials provisioned locally** | ✅ **SIGNED (provisioning)** | Presence rechecked in Task 11: `docs/literature/.env` is **inside** the working tree, ignored and untracked; workspace `.env` and the openEO refresh-token cache are **outside**. [Relocation proposal and access states](pre_pilot_infrastructure_readiness_update.md#2-credentials-and-token-storage-presence-only); no move or new authentication. | Researcher (provisioning) — verified under G2 |
| **G4** | **Current free disk measurement** | ⬜ **PENDING SIGN-OFF** | [Task 11 snapshot](pre_pilot_infrastructure_readiness_update.md#1-g4--current-storage-snapshot): **138.47 GB (128.96 GiB)** free on `C:\` at **2026-12-11 23:43:19 UTC+01:00**. Task 16 added a pre-write disk check and Task 17 specified the runtime peak/temp/cleanup metrics, but neither took **a new measurement**. Re-measure target and scratch drive(s) immediately before execution and confirm 20 GB/cell plus operating headroom. | Executor (record) and researcher (acceptance) pending |
| **G5** | **20 GB per-cell storage ceiling** | ✅ **SET — guards synthetic-tested; no hard control** | AOI-clipped strategy approved (P6); **no full-scene staging.** 20 GB is a maximum, and approaching it is a finding. Task 16 implements a `20,000,000,000`-byte cell guard and `ScratchMonitor`; Task 17 classifies these as **application accounting** and confirms that no NTFS quota or fixed-size VHDX is provisioned ([Task 17 §7](bounded_cdse_access_and_storage_controls.md#7-windows-storage-enforcement-hard-versus-application)). Record staged data, scratch, retained outputs and retries. | Researcher (already given); provisioned hard control and runtime evidence pending |
| **G6** | **500-credit total pilot ceiling** | ✅ **SET** | Approved in principle (P7). **Hard aggregate limit for the entire pilot — not per cell, not per route.** No automatic top-up; no additional expenditure without a new explicit approval | Researcher (already given) |
| **G7** | **QC tolerances frozen** | ✅ **FROZEN** | [Controlled pilot design §5](controlled_pilot_design.md): observation-inventory parity = 0 difference; valid-mask agreement ≥99 %; median absolute index difference ≤0.02 and ≥95 % within ±0.05; class agreement ≥98 %; change agreement ≥95 %; determinism; 100 % provenance. The usable-observation floor remains report-only. Binding; do not relax after results are seen. | Researcher (already given) |
| **G8** | **Stop conditions documented** | ✅ **DOCUMENTED** | Use §3 below: cap forecast/reach, coverage or unexpected support gap, QC or access failure, exposure, or scope violation. | Researcher (acknowledged at sign-off) |
| **G9** | **No national acquisition** | ✅ **IN FORCE** | Prohibited pending a separate explicit approval (P9); a national archive download is excluded from both routes. | Standing |
| **G10** | **No national processing** | ✅ **IN FORCE** | Bounded scope only after authorisation: 12 primary cells and one exact determinism repeat per route. National classification, mosaics and staging are out of scope. | Standing |

---

## 2. Credit budget arithmetic (planning aid, not an approval)

| Quantity | Value |
|---|---|
| Total pilot credit ceiling | **500 credits (hard, aggregate)** |
| Cloud workload entries | 12 primary cells (3 AOIs × 2 years × 2 seasons) + one replay (LOK 2025 dry) |
| Illustrative arithmetic | 500 ÷ 13 ≈ **38.5 credits per entry** before overhead; no allocation or per-cell allowance |
| Documented reference point (CDSE, March 2026) | 10 ha NDWI series = **8.2 credits**; sync request = 7; batch job fixed = 2 |
| Unknown | **Actual credits per cell** — never extrapolated from the 10 ha example (risk R23); measured during the pilot |

**Rule:** confirm an enforceable spending guard against billed and committed charges and a
forecast for all remaining work, including the repeat, overhead and any retries. Stop at
**500 credits** or when projected to exceed it. Unknown bounds or credit balance block job
submission; the illustrative average does not bound a job. See the
[budget control](controlled_pilot_executability_assessment.md#4-stop-conditions-and-controls).

---

## 3. Stop conditions (binding during any future execution)

Execution must stop immediately and report to the researcher if **any** of the following occurs:

1. **Credit** — actual/committed spend reaches **500 credits**, the next job or remaining work
   is forecast to exceed it, or the guard cannot bound new spend. Prevent further submissions.
2. **Storage** — actual staged bytes reach **20 GB** per cell or the next stage is forecast to
   exceed it. Bounded scratch and available-drive headroom must include retries and output.
3. **AOI coverage** — a required footprint, LOK tile contribution or part of the approved AOI
   grid is omitted or truncated. Validity masks must retain the full approved output extent.
4. **Unexpected sensor support gap** — required product/polarisation/look or valid support is
   lost unexpectedly. Record planned optical scarcity and optional descending gaps; the
   existing `<3` usable-observation flag remains report-only.
5. **QC or access failure** — stop dependent work on any G7 failure or authentication/asset
   entitlement failure. Report any non-estimable planned comparison. No retry, protocol change,
   or threshold relaxation without recorded disposition and appropriate approval.
6. **Credential exposure** — any token, password or key appears outside approved secret storage.
7. **Out of approved scope** — any job, manifest or request adds unapproved geography or time,
   omits mandated coverage, or exceeds twelve primary cells and one exact replay per route.

Stopping is a correct outcome and is recorded as a finding, never as a failure to be retried
around.

---

## 4. Pre-execution rechecks (not performed by this checklist)

| Step | Check | Recorded in |
|---|---|---|
| R1 | Verify the hard 20 GB per-cell staging/scratch guard, re-measure actual drives and accept G4 before execution. Record measured peak usage during any authorised run. Task 16 provides synthetic guard tests only; the provisioned quota/VHDX check remains open. | gate record |
| R2 | Require [provider enforcement evidence](pilot_resource_enforcement_plan.md#1-what-can-enforce-a-limit) before requesting paired runtime preflight. Verify CDSE entitlement, openEO entitlement and balance only under separate explicit permission; G2's earlier test cannot be reused as permission. | gate record |
| R3 | Confirm credential presence **without printing values** (e.g. variable *is set* / *is not set*) | gate record |
| R4 | Freeze the bounded route recipe, clipped paths, grid/RTC/DEM, QC masks and actual asset IDs/revisions. Pin the [approved engineering diagnostic](frozen_scoring_implementation_specification.md#3-approved-engineering-only-diagnostic-for-g7) and compare recorded per-route SHA-256 and window metadata. Check both LOK tiles and exact re-use of entry 7 assets and parameters for entry 13. | gate record |
| R5 | Confirm no `.env` or credential material is **tracked or staged**; check locations/presence without reading values. A move of `docs/literature/.env` to a private outside-repo file needs separate approval. | gate record |
| R6 | Verify no national or extra temporal scope. Verify 20 GB staged-byte controls and an enforceable 500-credit aggregate bound/forecast including replay, overhead and any approved retries. | gate record |

---

## 5. Standing prohibitions (unchanged by this checklist)

- No imagery or reference-data downloads.
- No new authenticated access tests without explicit approval.
- No processing, classification or compositing before the gate is signed.
- No package installations and no environment changes.
- No protocol or method changes without explicit researcher approval.
- No national acquisition, no national processing.
- No credentials in project documents, tracked/staged files or logs; use the approved local
  provisioning rules in the [register](researcher_approval_register.md).
- Completed documentation may be committed and pushed under the standing repository workflow.

---

## 6. Sign-off block

| Role | Confirms | Signature / date |
|---|---|---|
| Researcher | G1 AOI geometries approved | Explicit Task 10 approvals recorded 2026-12-11 |
| Researcher | G2 access testing approved | 2026-12-11, prior completed test only |
| Researcher | G3 credentials provisioned locally | 2026-12-11, provisioning verified under G2 |
| Researcher / executor | G4 execution-time storage recheck and acceptance | Pending |
| Researcher | Engineering-only G7 class/change diagnostic | Approved in Task 14; no runtime permission |
| Researcher / executor | Frozen bounded recipe, compatible clipped routes and verified resource guards | Pending |
| Researcher | G5–G8 ceilings, tolerances and stop conditions acknowledged as binding | |
| Either | G9–G10 national prohibitions acknowledged | |
| Researcher | **Explicit authorisation to execute the pilot** (separate decision, required) | **Pending** |

**Until every row above is signed, the pilot does not run.**
