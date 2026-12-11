# Pre-Pilot Gate Checklist

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018–2025)
**Task:** 9 — final pre-pilot gate preparation
**Date:** 2026-12-11
**Status:** **The controlled pilot is NOT authorised to run.** This checklist defines what
must be true — and explicitly signed off — before any workload executes.

**Companion deliverables:** [researcher approval register](researcher_approval_register.md) ·
[pilot AOI proposals](../datasets/pilot_aoi_proposals.md) ·
[controlled pilot design](controlled_pilot_design.md) ·
[Task 8 risk updates](acquisition_stage_risk_updates.md)

**Gate rule:** every item below must be **satisfied and signed** before execution. **G1 (AOI
approval) and G4 (disk measurement) are currently pending** and are the only things standing
between this documentation and an execution window; **G2 and G3 were signed on 2026-12-11**
(the limited-scope credential/access test — results in
[approval register §3.0](researcher_approval_register.md)). Items 5–10 are already set and
remain in force; they are re-checked, not re-decided, at gate time.

---

## 1. Gate checklist

| # | Gate item | Status | Evidence / where it is defined | Sign-off |
|---|---|---|---|---|
| **G1** | **Researcher approval of final AOI geometries** | ⬜ **PENDING** | Exact 10 km × 10 km geometries for OBU, LOK, NGU with CRS, extents, justification and tile membership are proposed in [pilot AOI proposals](../datasets/pilot_aoi_proposals.md). Approval block at the end of that document is unsigned | Researcher |
| **G2** | **Researcher approval of access testing** | ✅ **SIGNED (limited scope)** | Approved by the researcher 2026-12-11 ("try and see if it goes through"). Scope: **one credential/access test only** — not the pilot, not downloads, not processing. Results recorded in [approval register §3.0](researcher_approval_register.md): CDSE token **200**, asset entitlement **200 with token / 401 without**, openEO OIDC device login **`AUTH_OK`** + authenticated job list `count=0` (zero credits consumed) | Researcher, 2026-12-11 |
| **G3** | **Secure account credentials provisioned locally** | ✅ **SIGNED** | Provisioned by the researcher in `docs/literature/.env` (inside the repository; a `.gitignore` for `.env` was added, file is untracked — **move it to the workspace root `.env` recommended**). Key *names* only (values never printed): **set** — `CDSE_EMAIL`, `CDSE_PASSWORD`, `WEKEO_USER`, `WEKEO_PASSWORD`, `WEKEO_TOKEN`, `CDSAPI_URL`, `CDSAPI_KEY`, `EWDS_API_URL`, `EWDS_API_KEY`; `CDSE_USERNAME` empty (e-mail used as username). **Both pilot routes verified working on 2026-12-11:** CDSE token 200 + asset entitlement 200/401; openEO OIDC device login `AUTH_OK` + authenticated job list (`count=0`, **zero credits consumed**), refresh token stored locally by the client | Researcher (provisioning) — verified by agent under G2 |
| **G4** | **Current free disk measurement** | ⬜ **PENDING** | Must be measured **immediately before any future execution**. Last recorded figure is **124.4 GB free of 237.3 GB** from the initial audit — stale and for reference only. Measurement must show enough headroom for the 20 GB/cell ceiling plus retries | Executor (recorded), Researcher (accepted) |
| **G5** | **20 GB per-cell storage ceiling** | ✅ **SET** | Approved in principle (P6). **A maximum, not a target** — staging must stay well below it; approaching it is reported as a finding. Enforced per cell at runtime | Researcher (already given) |
| **G6** | **500-credit total pilot ceiling** | ✅ **SET** | Approved in principle (P7). **Hard aggregate limit for the entire pilot — not per cell, not per route.** No automatic top-up; no additional expenditure without a new explicit approval | Researcher (already given) |
| **G7** | **QC tolerances frozen** | ✅ **FROZEN** | [Controlled pilot design §5](controlled_pilot_design.md): observation-inventory parity = 0 difference; valid-mask agreement ≥99 %; index median |Δ| ≤0.02 and ≥95 % within ±0.05; class agreement ≥98 %; change agreement ≥95 %; determinism; 100 % provenance. Approved in principle and **binding** — may not be relaxed after results are seen | Researcher (already given) |
| **G8** | **Stop conditions documented** | ✅ **DOCUMENTED** | [Controlled pilot design §7](controlled_pilot_design.md) and §3 below: credential exposure, unexplained tolerance breach, storage-cap breach, credit-cap breach → stop and report | Researcher (acknowledged at sign-off) |
| **G9** | **No national acquisition** | ✅ **IN FORCE** | Prohibited pending a separate explicit approval (P9); a national archive download is excluded from both routes (≈445 TB vs 124.4 GB free disk) | Standing |
| **G10** | **No national processing** | ✅ **IN FORCE** | Only the 12 bounded cells per route may run. National classification, national mosaics and national staging are out of scope | Standing |

---

## 2. Credit budget arithmetic (planning aid, not an approval)

| Quantity | Value |
|---|---|
| Total pilot credit ceiling | **500 credits (hard, aggregate)** |
| Cloud workload cells | 12 (3 AOIs × 2 years × 2 seasons) |
| Implied average budget | 500 ÷ 12 ≈ **41 credits per cell** |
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
6. **Any attempt at national scope** — a job, manifest or request that extends beyond the
   three approved AOIs and 12 cells.

Stopping is a correct outcome and is recorded as a finding, never as a failure to be retried
around.

---

## 4. Pre-execution recheck sequence (to be run only after G1–G4 are signed)

| Step | Check | Recorded in |
|---|---|---|
| R1 | Re-measure free disk and confirm headroom above the 20 GB/cell ceiling | gate record |
| R2 | Confirm remaining openEO credit balance and that cumulative spend starts at zero against the 500-credit cap | gate record |
| R3 | Confirm credential presence **without printing values** (e.g. variable *is set* / *is not set*) | gate record |
| R4 | Confirm AOI geometry approval is signed and the manifest matches the approved coordinates exactly | gate record |
| R5 | Confirm no `.env` or credential material is **tracked or staged** (`git ls-files` empty for `.env`); any local `.env` must remain untracked and ignored, with the workspace-root move preferred | gate record |
| R6 | Confirm no national-scope items are present in the manifest | gate record |

---

## 5. Standing prohibitions (unchanged by this checklist)

- No imagery or reference-data downloads.
- No authenticated access tests before G2 approval.
- No processing, classification or compositing before the gate is signed.
- No package installations and no environment changes.
- No protocol or method changes without explicit researcher approval.
- No national acquisition, no national processing.
- No credentials in any file.
- No git commit or push unless separately authorised.

---

## 6. Sign-off block

| Role | Confirms | Signature / date |
|---|---|---|
| Researcher | G1 AOI geometries approved | |
| Researcher | G2 access testing approved | |
| Researcher | G3 credentials provisioned locally (securely) | |
| Researcher / executor | G4 free disk measured and sufficient | |
| Researcher | G5–G8 ceilings, tolerances and stop conditions acknowledged as binding | |
| Either | G9–G10 national prohibitions acknowledged | |
| Researcher | **Explicit authorisation to execute the pilot** (separate decision, required) | |

**Until every row above is signed, the pilot does not run.**
