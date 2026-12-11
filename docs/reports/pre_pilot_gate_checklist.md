# Pre-Pilot Gate Checklist

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018–2025)
**Tasks:** 9–11 — controlled pilot gate record
**Date:** 2026-12-11
**Status:** **The controlled pilot is NOT authorised to run.** This checklist defines what
must be true — and explicitly signed off — before any workload executes.

**Companion deliverables:** [researcher approval register](researcher_approval_register.md) ·
[pilot AOI proposals](../datasets/pilot_aoi_proposals.md) ·
[controlled pilot design](controlled_pilot_design.md) ·
[Task 8 risk updates](acquisition_stage_risk_updates.md) ·
[Task 11 infrastructure update](pre_pilot_infrastructure_readiness_update.md)

**Gate rule:** **G1 is approved** and **G2–G3 were signed on 2026-12-11** for the prior limited
access test and provisioning. **G4 has a Task 11 storage snapshot; execution-time recheck and
sign-off remain pending.** G5–G8 apply as set and G9–G10 remain in force. Confirm the pilot's
implementation details against the approved scope, complete applicable rechecks and obtain the
researcher's **separate explicit execution authorisation**. The
[seven design approvals](researcher_approval_register.md#2-task-10-approvals-and-pilot-scope)
include unified fusion without separate seasonal classifiers; detailed method (V3), independent
validation (V4) and the reference/licensing decisions remain open for researcher review.

---

## 1. Gate checklist

| # | Gate item | Status | Evidence / where it is defined | Sign-off |
|---|---|---|---|---|
| **G1** | **Researcher approval of final AOI geometries** | ✅ **APPROVED** | Exact 10 km × 10 km [OBU, LOK and NGU polygons](../datasets/pilot_aoi_proposals.md) with approved site names and national containment. State-attribution limitation retained. [Manifest](../datasets/pilot_workload_manifest_proposal.md) includes both LOK tiles with AOI-level deduplication and provenance. | Researcher, recorded 2026-12-11 |
| **G2** | **Researcher approval of access testing** | ✅ **SIGNED (limited scope)** | Approved by the researcher 2026-12-11 ("try and see if it goes through"). Scope: **one credential/access test only** — not the pilot, not downloads, not processing. Results recorded in [approval register §3.0](researcher_approval_register.md): CDSE token **200**, asset entitlement **200 with token / 401 without**, openEO OIDC device login **`AUTH_OK`** + authenticated job list `count=0` (zero credits consumed) | Researcher, 2026-12-11 |
| **G3** | **Account credentials provisioned locally** | ✅ **SIGNED (provisioning)** | Presence rechecked in Task 11: `docs/literature/.env` is **inside** the working tree, ignored and untracked; workspace `.env` and the openEO refresh-token cache are **outside**. [Relocation proposal and access states](pre_pilot_infrastructure_readiness_update.md#2-credentials-and-token-storage-presence-only); no move or new authentication. | Researcher (provisioning) — verified under G2 |
| **G4** | **Current free disk measurement** | ⬜ **PENDING SIGN-OFF** | [Task 11 snapshot](pre_pilot_infrastructure_readiness_update.md#1-g4--current-storage-snapshot): **138.47 GB (128.96 GiB)** free on `C:\` at **2026-12-11 23:43:19 UTC+01:00**. Re-measure target and scratch drive(s) immediately before execution and confirm 20 GB/cell plus operating headroom. | Executor (record) and researcher (acceptance) pending |
| **G5** | **20 GB per-cell storage ceiling** | ✅ **SET** | AOI-clipped strategy approved (P6); **no full-scene staging.** 20 GB is a maximum, and approaching it is a finding. Record staged data, scratch, retained outputs and retries. | Researcher (already given) |
| **G6** | **500-credit total pilot ceiling** | ✅ **SET** | Approved in principle (P7). **Hard aggregate limit for the entire pilot — not per cell, not per route.** No automatic top-up; no additional expenditure without a new explicit approval | Researcher (already given) |
| **G7** | **QC tolerances frozen** | ✅ **FROZEN** | [Controlled pilot design §5](controlled_pilot_design.md): observation-inventory parity = 0 difference; valid-mask agreement ≥99 %; median absolute index difference ≤0.02 and ≥95 % within ±0.05; class agreement ≥98 %; change agreement ≥95 %; determinism; 100 % provenance. The usable-observation floor remains report-only. Binding; do not relax after results are seen. | Researcher (already given) |
| **G8** | **Stop conditions documented** | ✅ **DOCUMENTED** | [Controlled pilot design §7](controlled_pilot_design.md) and §3 below: credential exposure, unexplained tolerance breach, storage-cap breach, credit-cap breach → stop and report | Researcher (acknowledged at sign-off) |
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

**Rule:** if the measured burn rate implies a total above 500 credits, execution stops at the
cap and the pilot is re-scoped **before** any further spend. Expanding the ceiling requires a
new, separate researcher approval — it is not a gate-time adjustment.

---

## 3. Stop conditions (binding during any future execution)

Execution must stop immediately and report to the researcher if **any** of the following occurs:

1. **Credential exposure** — any token, password or key appears in output, a file, a log or a
   commit.
2. **Tolerance breach that cannot be explained** — any G7 tolerance fails without a
   documented, technically justified cause.
3. **Storage cap exceeded** — staged bytes for a cell approach or exceed **20 GB**.
4. **Credit cap reached** — cumulative spend approaches or reaches **500 credits**.
5. **Access failure** — CDSE or openEO authentication or asset access fails (G2/G3 not
   actually working); the cloud route is then reported as *blocked pending entitlement*, not
   worked around.
6. **Any attempt to exceed approved scope** — a job, manifest or request that extends beyond
   the three approved AOIs, 12 primary cells and one exact repeat.

Stopping is a correct outcome and is recorded as a finding, never as a failure to be retried
around.

---

## 4. Pre-execution rechecks (not performed by this checklist)

| Step | Check | Recorded in |
|---|---|---|
| R1 | Re-measure free disk on staging/scratch drive(s) immediately before execution and confirm headroom above the 20 GB/cell ceiling; record/accept G4. | gate record |
| R2 | **With explicit permission for the authenticated recheck**, confirm openEO entitlement, available credit balance and a zero starting value for the pilot-spend ledger against the 500-credit aggregate cap. G2's earlier limited test is complete. | gate record |
| R3 | Confirm credential presence **without printing values** (e.g. variable *is set* / *is not set*) | gate record |
| R4 | Verify both routes against the approved coordinates, windows, product specifications, clipped-only strategy, LOK tiles and inventory rules, and exact re-use of entry 7 parameters and assets for entry 13. Freeze route settings before execution. | gate record |
| R5 | Confirm no `.env` or credential material is **tracked or staged**; check locations/presence without reading values. A move of `docs/literature/.env` to a private outside-repo file needs separate approval. | gate record |
| R6 | Confirm no national-scope items are present and caps include the determinism repeat and retries. | gate record |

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
- No git commit or push unless separately authorised.

---

## 6. Sign-off block

| Role | Confirms | Signature / date |
|---|---|---|
| Researcher | G1 AOI geometries approved | Explicit Task 10 approvals recorded 2026-12-11 |
| Researcher | G2 access testing approved | 2026-12-11, prior completed test only |
| Researcher | G3 credentials provisioned locally | 2026-12-11, provisioning verified under G2 |
| Researcher / executor | G4 execution-time storage recheck and acceptance | Pending |
| Researcher | G5–G8 ceilings, tolerances and stop conditions acknowledged as binding | |
| Either | G9–G10 national prohibitions acknowledged | |
| Researcher | **Explicit authorisation to execute the pilot** (separate decision, required) | **Pending** |

**Until every row above is signed, the pilot does not run.**
