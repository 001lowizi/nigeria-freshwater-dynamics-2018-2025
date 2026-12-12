# Researcher Approval Register

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018–2025)
**Tasks:** 9–14 — design approvals, access evidence and outstanding decisions
**Updated:** 2026-12-12
**Status:** **NOT READY; the controlled pilot is not authorised.** The seven approvals in §2
stand, with an engineering-only diagnostic approval recorded in §2.1. The
[blocker register](pre_pilot_blocker_register.md) records the current clip and enforcement
blockers. The limited access test in §3.0 is historical; Task 14 used public documentation,
repository inspection and synthetic tests only.

**Companion deliverables:** [pre-pilot gate checklist](pre_pilot_gate_checklist.md) ·
[pilot AOI proposals](../datasets/pilot_aoi_proposals.md) ·
[Task 8 risk updates](acquisition_stage_risk_updates.md) ·
[decision log](decision_log.md)

---

## 1. Preliminary decisions on Task 8 (recorded 2026-12-11)

These are the researcher's preliminary positions. They are recorded exactly as given; where a
decision says "in principle", the binding confirmation happens at the pre-pilot gate.

| # | Item | Researcher's preliminary decision | Standing effect |
|---|---|---|---|
| P1 | **Pilot scope** | **Approved in principle** | The bounded pilot described in the [controlled pilot design](controlled_pilot_design.md) may proceed to gate preparation |
| P2 | **Pilot locations** | **OBU, LOK and NGU** | Fixed as the three strata (humid south / central / drier north) |
| P3 | **Years** | **2018 and 2025** | Early/late contrast; baseline and platform extremes (N0500 vs N0511; S1A+S1B vs S1A+S1C) |
| P4 | **Seasons** | **Dry = January–March; wet = July–October** | Fixed observation windows for all cells |
| P5 | **Workload** | **12 bounded workload cells per route** | 3 AOIs × 2 years × 2 seasons, identical on both routes |
| P6 | **Local storage staging ceiling** | **20 GB per cell** | **A maximum, not a target.** Actual staged bytes must be kept well below it, and **free disk must be re-measured before any future execution** |
| P7 | **openEO expenditure ceiling** | **500 credits TOTAL for the entire pilot** | **Hard aggregate limit across all cells and both test phases — not per cell.** No automatic top-up, no additional expenditure without a new explicit approval |
| P8 | **Quality tolerances** | **Approved in principle and binding** | The §5 tolerances of the [controlled pilot design](controlled_pilot_design.md) (mask ≥99 %, index ≤0.02, class ≥98 %, change ≥95 %, determinism, provenance) apply as written and may not be relaxed after results are seen |
| P9 | **National acquisition** | **Prohibited pending a separate explicit approval** | No national archive download, no national-scale staging, under any circumstances covered by this register |

### 1.1 Interpretation rules attached to P6 and P7

- **20 GB per cell** is a *ceiling*, not a provisioning target. The pilot should stage as
  little as possible; approaching the ceiling is a finding to be reported, not a goal.
  Use AOI-clipped staging only. Disk space must be **re-measured immediately before any
  future execution**; the [Task 11 snapshot](pre_pilot_infrastructure_readiness_update.md#1-g4--current-storage-snapshot)
  measured 138.47 GB (128.96 GiB) free on `C:\` and does not sign G4.
- **500 credits is an aggregate cap for the whole pilot.** It is not 500 per cell, not 500
  per route, and not renewable within the pilot. If the run approaches the cap, it stops and
  reports; continuing requires a **new, separate researcher approval**. Any plan that needs
  more than 500 credits in total must be re-scoped before execution, not expanded during it.
- Neither ceiling may be changed by this register or by any downstream document; only the
  researcher can change them, in writing, before execution.

---

## 2. Task 10 approvals and pilot scope

**[V]** Researcher decisions explicitly given in the Task 11 brief and recorded 2026-12-11:

| # | Approved design decision | Scope and record |
|---|---|---|
| 1 | **G1: OBU, LOK and NGU AOI geometries** | The three unchanged 10 km × 10 km polygons in the [AOI record](../datasets/pilot_aoi_proposals.md). |
| 2 | **Site-code expansions** | OBU = Obubra; LOK = Lokoja; NGU = Nguru. |
| 3 | **Administrative boundary for national containment** | Use the documented geoBoundaries/GRID3 snapshot for containment. The [AOI review §7](aoi_scientific_representativeness_review.md#7-administrative-boundary-provenance-task-10-4) records OBU's apparent Cross River/Ebonyi split and state-attribution limitations. Precise state attribution or national production-mask selection needs distinct evidence. |
| 4 | **Unified optical–SAR fusion direction** | Both Sentinel-1 and Sentinel-2 contribute to one classification framework across years and seasons. Implementation remains a V3 decision; see the [unified proposal](unified_optical_sar_methodology_proposal.md). |
| 5 | **LOK dual-tile handling** | Both **T32NKP + T31NHJ**, with AOI-level deduplication and provenance, as specified in the [manifest](../datasets/pilot_workload_manifest_proposal.md). |
| 6 | **Pilot workload manifest** | **12 primary cells per route plus one determinism repeat** (manifest entry 13, repeat of LOK 2025 dry). AOIs, years, windows and tolerances unchanged. |
| 7 | **Staging strategy** | **AOI-clipped only; no full-scene staging; 20 GB per cell maximum.** The **500-credit aggregate** ceiling remains binding. |

Researcher instruction: **“Proceed with the unified optical–SAR framework. Do not use separate
seasonal classification systems.”**

**[I]** These are design approvals. They do not authorise acquisition, processing, execution,
new authentication or any national acquisition/processing. G4, V1–V5 and licensing/release
decisions are not signed by these approvals. **[U/A]** Pin the actual route-comparison input
and processing parameters, complete outstanding applicable gates and obtain separate explicit
pilot authorisation under the [gate checklist](pre_pilot_gate_checklist.md).

### 2.1 Task 14 approval — engineering class/change agreement

The researcher approved the [fixed engineering diagnostic](frozen_scoring_implementation_specification.md#3-approved-engineering-only-diagnostic-for-g7)
for G7 class and four-state change **route-agreement testing only**. The approved configuration
and G7 tolerances stand. This is not approval for ecological classification, scientific accuracy,
independent validation, preflight access, or pilot execution. Scientific V3/V4 remain separate.

---

## 3. Authenticated access approval checklist

**Status: G2 APPROVED (limited scope) by the researcher on 2026-12-11** — the instruction was
to add the remaining configuration and "try and see if it goes through". Scope of the approval:
**one credential/access test only** (token request + minimal authenticated calls). It does
*not* authorise the pilot, any imagery download, any processing, or any further authenticated
activity.

### 3.0 Access test results (2026-12-11)

| Check | Result | Detail |
|---|---|---|
| Credentials located | ✅ | Researcher-provided file `docs/literature/.env` in the repository contains `CDSE_EMAIL` and `CDSE_PASSWORD` (set). `CDSE_USERNAME` is empty — the CDSE login **e-mail is used as the username**. Key *names* only recorded here; **no value was printed, logged or written anywhere** |
| CDSE token request | ✅ **200 OK** | Password grant, public client, to the official CDSE token endpoint. `access_token` issued (30 min validity, `expires_in: 1800`), refresh token issued, scope `openid email profile …`. Token held in memory only, **never printed** |
| Token audience | ℹ️ Recorded | `aud = ['CLOUDFERRO_PUBLIC', 'account']`, `azp = 'cdse-public'`, issuer = CDSE realm |
| **Asset download entitlement** | ✅ **Verified** | `HEAD …/Products(<id>)/$value` on a Sentinel-2 product: **200 with the token (content-length visible), 401 without it** — i.e. authenticated asset access works and anonymous access is correctly refused. **No bytes of imagery were downloaded** (HEAD only) |
| **openEO account access** | ✅ **Verified 2026-12-11** | The openEO backend (`/openeo/1.2`) rejects the CDSE download token (audience mismatch) and HTTP Basic; it requires its own OIDC **device-code + PKCE** flow — the same flow `openeo.authenticate_oidc()` performs. The researcher completed the browser login; the client reported **`AUTH_OK`**, then **`JOBS_OK count=0`** (authenticated job list retrieved — no jobs exist, **no credits consumed**). Refresh token stored locally by the client for future non-interactive runs; **no token value was printed** |
| openEO API reachable | ✅ | `/openeo/1.2/` returns backend metadata; `/collections` and `/credentials/oidc` respond 200 |

**Credential-file handling note:** the researcher saved the credential file *inside* the git
repository (`docs/literature/.env`), which previously had no ignore rules. A `.gitignore`
containing `.env` was added; the file was **ignored and untracked**. No credential value was
written into any document, output or log. Task 11 verified the location by presence only and
recommends a dedicated outside-repo location (§3.2 and the infrastructure update).

### 3.1 Access routes requiring approval

| Route | Purpose if authorised | Scope requiring approval | Verified state and limits |
|---|---|---|---|
| **CDSE direct** | AOI-clipped Sentinel-2 L2A and Sentinel-1 GRD assets for the approved pilot scope | Any recheck or asset retrieval beyond the completed G2 test requires explicit authorisation | Public route and prior token authentication verified. Account entitlement and asset access verified by HEAD for one S2 asset only (200 authenticated / 401 anonymous); broader entitlement, actual S1 and clip delivery unverified; no imagery downloaded. |
| **openEO account access** | Running the equivalent approved workload and tracking the 500-credit aggregate ceiling | Any authenticated balance recheck or job requires explicit authorisation | Public backend/collections/processes and prior OIDC authentication and job-list entitlement verified (`count=0` at G2). Compute entitlement, available credits and imagery asset access unverified. No imagery downloaded or job run, zero credits consumed. |
| **CDS / EWDS access** | Only if ERA5-Land or GloFAS are actually needed for the pilot cells | Provisioning tokens for CDS and/or EWDS **if** those routes are selected | **Keys already present and set** in the workspace-root `.env`: `CDSAPI_URL`, `CDSAPI_KEY`, `EWDS_API_URL`, `EWDS_API_KEY` (existence confirmed 2026-12-11; **values never read, printed or logged**). Validity and entitlement **untested**. Not needed unless the researcher selects those inputs |
| **WEkEO HDA (existing local keys)** | Alternative authenticated route for Copernicus **source downloads** if CDSE turns out to be unavailable | **Separate researcher approval required** — using WEkEO would be a route change from the approved CDSE/openEO design | `WEKEO_USER`, `WEKEO_PASSWORD`, `WEKEO_TOKEN` present and set (names only; values never read). The `.env.example` marks these as "needed only for authenticated source downloads" |

**[V] Task 11 presence check (2026-12-11):** the workspace-root `.env` is present outside
the repository; the repo-root `.env` is absent; `docs/literature/.env` is present inside
the working tree, ignored and untracked. The openEO refresh-token cache is present at
`%APPDATA%\openeo-python-client\refresh-tokens.json` outside the repository. Neither secrets
nor cache contents were opened; current token validity and account entitlement beyond the
recorded G2 checks remain unverified. See the [infrastructure update §§2–3](pre_pilot_infrastructure_readiness_update.md)
for the five access states and relocation proposal.

### 3.2 Secure local credential handling (binding rules)

1. **Never request credentials in plain text.** Credentials are provisioned by the researcher
   directly into the local environment; the agent must not ask for, accept, or transcribe a
   password, token or key into any conversation, file or log.
2. **Never print tokens.** No token, cookie, session value or authorization header may be
   written to output, a report, a notebook or a debug log.
3. **Never commit secrets.** No `.env` or credential file may ever be **tracked or staged**
   in `nigeria-freshwater-dynamics-2018-2025/`. Current state (verified 2026-12-11): the
   workspace-root `.env` sits outside the repository; the researcher-placed
   `docs/literature/.env` sits inside the working tree but is **untracked and ignored** by
   the repository `.gitignore` (`git ls-files` returns no `.env`; `git check-ignore` matches).
   Use a dedicated file in a private outside-repo location after separate approval; the existing
   workspace-root `.env` must not be overwritten or blindly merged. No location has been changed.
4. **Never save credentials in documentation.** Only variable *names* may appear in
   documentation (as in the `.env.example` templates); values never do.
5. **Use the existing `.env.example` convention.** Copy the template locally, fill values
   locally, keep `.env` out of version control; existing process-environment variables take
   precedence over `.env`.
6. **Least privilege, shortest life.** Use pilot-only accounts where available, the applicable
   provider token lifetime and the minimum scopes needed for the approved pilot.
7. **Clean up after the pilot.** Revoke or expire pilot tokens once the gate closes, and
   record that this was done.
8. **If a credential is ever exposed:** stop, report it, and rotate it. Do not attempt to
   hide or edit history.

### 3.3 What this checklist does and does not authorise

- **Authorised (G2, 2026-12-11, limited scope):** one credential/access test — the token
  request and minimal authenticated calls recorded in §3.0. That test was performed and is
  complete for **both** routes: CDSE token + asset entitlement, and the researcher-completed
  openEO OIDC login (`AUTH_OK`).
- **Still not authorised:** the pilot itself, any imagery or reference-data download, any
  processing, any new authenticated activity (including R2) and account creation by the agent.
- No credential may be supplied through the chat, and no value was read into any output.

---

## 4. Validation approval register (V1–V5)

| ID | Decision | **[V] Evidence** | **[I/R] Scientific implication and recommended role** | **[U/A] Open approval** |
|---|---|---|---|---|
| **V1** | Garba dataset use and rights | [Leeds DOI 10.5518/1314](https://doi.org/10.5518/1314) lists CC BY 4.0 unless otherwise stated; southern Nigeria, 2018 only | Regional comparison only. Shared Sentinel inputs; original holdout is not independent probability validation here. | Approve exact assets, class/date crosswalk and comparison only; verify asset exceptions and decide release separately. |
| **V2** | NIHSA request | Official [request page](https://nihsa.gov.ng/request-data) lists stage/discharge; national inventory, event footprints, format, cost and terms unconfirmed | Seek measured context and independently sourced inundation evidence where fit. Gauges alone do not label pixels. | Approve the [draft scope](reference_dataset_and_licensing_review.md#2-v2--nigeria-hydrological-services-agency-nihsa), sender, acceptable costs and terms before contact. No contact made. |
| **V3** | Implementation of the unified optical–SAR methodology | Direction explicitly approved (§2). Task 12 finds an AOI-covering dual-pol ascending series in every seasonal window. | [Final technical review](final_technical_methodology_review.md) proposes 20 m EPSG:6933, fixed S1A look, one missing-aware boosted tree model, and explicit abstention and radar-only release criteria. | **Scientific direction only approved.** The Task 14 G7 diagnostic (§2.1) addresses engineering class/change agreement. Scientific model/recipe and release eligibility still require separate approval and evidence. |
| **V4** | Independent probability validation | No probability sample exists; documented historic reference shortfall in the humid-south wet windows. | [Final specification](independent_validation_final_specification.md): area-weighted probability panel, blinded non-Sentinel interpretation, explicit unknown reference and design-based intervals. | Approve frame, precision/allocation budget and reference protocol before a separate accuracy assessment. V4 sampling does not gate the A–C engineering comparison. |
| **V5** | Ramsar geometry source and terms | Official designation records documented; direct RSIS checks blocked, authoritative Nigerian GIS polygons and reuse terms unverified; PDF coordinates unreliable | Site context; use for stratification only with approved, verified boundaries. No annual truth. | Approve source, vintage, polygon/authority verification, terms and release scope. |

**V1–V5 remain open for the decisions above.** No reference data were acquired or interpreted
and no agency was contacted. Evidence and access dates are in the
[reference dataset and licensing review](reference_dataset_and_licensing_review.md).

---

## 5. Supporting-dataset decision register

**Two distinct questions are kept separate throughout:**
**(A) licence verification** — *what does the licence say?* (evidence gathering), and
**(B) redistribution permission** — *may we republish the dataset or our derived products?*
(a separate researcher decision that licence verification alone does not grant).

### 5.1 CHIRPS v2.0 vs v3.0 — comparison and recommended choice

| Criterion | CHIRPS v2.0 | CHIRPS v3.0 |
|---|---|---|
| Resolution | 0.05° (0.25° daily also distributed) | **0.05° (same nominal spacing)** |
| Latitude range | 50 °S–50 °N (covers Nigeria) | 60 °N–60 °S (covers Nigeria) |
| Period | 1981 → **December 2026 (series ends)** | 1981 → near-real time (ongoing) |
| 2018–2025 completeness | Full period available | **Verified: monthly and annual GeoTIFFs present for every month and every year 2018–2025** (HTTP 200, 2026-12-11) |
| Latency | Preliminary ≈ +2 days; final ≈ 3rd week of following month | Same pattern; irrelevant for a completed window |
| Licence documentation | Provider states public-domain waiver | Provider states a waiver to the extent possible and **CC BY 4.0** |
| Maintenance | Legacy release, ends Dec 2026 | Current, actively maintained |
| Community precedent | Very widely used in published Africa/Nigeria studies | Newer; fewer published comparisons |

**Recommended choice: CHIRPS v3.0 final monthly, 0.05°**, pending §5.4 decisions.

*Rationale:* the same nominal spacing and one monthly product support consistency; the whole study window sits
inside a single, currently maintained release with a clearly documented CC BY 4.0 licence;
and choosing the release that is still maintained avoids building a pressure series on a
release that terminates in the same month the study documentation is being written. The main
counter-argument — comparability with published studies that used v2.0 — does not affect
**internal** consistency, which is what the eight-year series requires.

*Binding conditions if accepted:* use **one version for all eight years**, record the version
and file checksums, and **never mix v2 and v3 files in one series** (R14). Check exact grid and
terms for the selected distribution.

### 5.2 Licence verification status

| Dataset | (A) Licence verification — evidence held | Status | (B) Redistribution permission |
|---|---|---|---|
| **CHIRPS** | [v3 provider terms](https://www.chc.ucsb.edu/data/chirps3): CC BY 4.0 and waiver; [v2](https://www.chc.ucsb.edu/data/chirps): provider waiver | Provider statements verified 2026-12-11; version and exact distribution open | **Project release not approved.** Use appropriate attribution under the applicable terms. |
| **ERA5-Land** | [CDS metadata](https://cds.climate.copernicus.eu/api/catalogue/v1/collections/reanalysis-era5-land-monthly-means): CC BY 4.0 | Provider evidence verified; product/variable and route unapproved | **Project release not approved.** Credit C3S/ECMWF and record changes. |
| **GloFAS** | [CEMS-FLOODS rev. 1](https://ewds.climate.copernicus.eu/licences/cems-floods) permits sharing/adaptation under terms and preserves restrictions for certain assets | Terms read; exact consolidated asset, selection and access open | **Project release not approved.** Use required original or modified CEMS notice as applicable. |
| **WorldPop** | [R2025A v1 provider listing](https://hub.worldpop.org/geodata/listing?id=135) states CC BY 4.0 | Release-level evidence verified; pin exact Nigeria items if selected | **Project release not approved.** Retain product citation, licence and changes. |
| **Ramsar / RSIS** | Direct access blocked, RSIS polygon and reuse terms unverified | **Outstanding** (V5) | **Project release not approved.** Confirm geometry and terms first. |

### 5.3 What "licence verification" does and does not mean

- **Verification** = reading the provider's actual licence/terms text and recording it, with a
  date and a link, so the project knows what is permitted.
- **Permission to redistribute** = a **separate researcher decision** about publishing the
  dataset itself, or products derived from it, in a paper, repository or supplement.
  Verifying a licence never auto-grants this. CC BY licences, for example, permit reuse but
  impose **attribution requirements** that must be written into the citation and the
  data-availability statement.
- Nothing in this section authorises downloading any of these datasets.

### 5.4 Outstanding decisions

1. Select one exact version, grid and temporal aggregation for CHIRPS; review other covariate
   releases, variables and aggregation in the [licensing review §4](reference_dataset_and_licensing_review.md#4-supporting-datasets--exact-role-version-and-terms).
2. Confirm asset-level rights/attribution and any separate access request for selected datasets.
   Verify an authoritative polygon source and its exact terms for V5.
3. Record separate approvals for acquisition, use and any proposed distribution of raw or derived
   products; verification of provider permission is evidence, not a project release decision.

---

## 6. Register status

| Section | State |
|---|---|
| §1 Preliminary decisions P1–P9 | **Recorded** (as given by the researcher) |
| §2 Design approvals | **Seven design decisions recorded; G1 approved.** Task 14 engineering-only G7 approval in §2.1. |
| §3 Authenticated access | **G2 prior test complete and G3 provisioning signed**; current clipped/compute entitlement and credit guard unverified. Separate permission required for any new check. |
| G4 storage | **Snapshot recorded; execution-time recheck and sign-off pending** |
| §4 Validation V1–V5 and method | **Open** (V3 direction approved only) — no contact or downloads |
| §5 Supporting datasets | **Provider terms documented as above; selections and release decisions open** |
| Pilot execution | **NOT READY / NOT AUTHORISED** — clipped route/RTC and hard resource controls with G4 remain open; the engineering-only scorer is approved and independently scoped from V3/V4. |

**History:** all earlier decisions in the [decision log](decision_log.md) — readiness audit
acceptance, all-Nigeria extent, Sentinel primary series with JRC as a separate 2018–2024
comparison, association-only reporting, and the exclusion of a national archive download —
remain in force and unaltered. This register adds to them; it changes none of them.

**Review required:** close the [route and resource-control blockers](pre_pilot_blocker_register.md),
grant any separately needed access or local security change permission, and sign the
[execution gate](pre_pilot_gate_checklist.md) before explicit pilot authorisation. Review
scientific V3 and V4 separately before training, sampling or accuracy claims.
