# Researcher Approval Register

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018–2025)
**Task:** 9 — record preliminary decisions, access checklist, and the validation /
supporting-dataset approval registers
**Date:** 2026-12-11
**Status:** Documentation only. **The controlled pilot is NOT authorised to run.** At the time
of writing (before the §3.0 test below) no authentication had been attempted and no credential
had been read. A single limited-scope credential/access test was later approved by the
researcher and performed the same day — its scope and results are recorded in §3.0. No
dataset was downloaded and no processing was performed.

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
  Disk space must be **re-measured immediately before any future execution** — the last
  recorded figure (124.4 GB free of 237.3 GB) dates from the initial audit and is stale.
- **500 credits is an aggregate cap for the whole pilot.** It is not 500 per cell, not 500
  per route, and not renewable within the pilot. If the run approaches the cap, it stops and
  reports; continuing requires a **new, separate researcher approval**. Any plan that needs
  more than 500 credits in total must be re-scoped before execution, not expanded during it.
- Neither ceiling may be changed by this register or by any downstream document; only the
  researcher can change them, in writing, before execution.

---

## 2. Outstanding pilot-scope details

| Item | Status | Where it is resolved |
|---|---|---|
| Exact AOI geometries (10 km × 10 km) | **Proposed, awaiting researcher approval** | [pilot AOI proposals](../datasets/pilot_aoi_proposals.md) — exact coordinates, CRS, extents, justification, tile membership |
| Dual-tile staging for LOK (T32NKP + T31NHJ) | **Proposed, awaiting researcher decision** | [pilot AOI proposals §3](../datasets/pilot_aoi_proposals.md) |
| Final workload manifest (products, bands, masks, grid) | Not yet written — depends on AOI approval | To be derived from the approved AOIs |
| Stop conditions | Documented | [controlled pilot design §7](controlled_pilot_design.md) and [gate checklist §3](pre_pilot_gate_checklist.md) |

**No workload may run until the final AOI geometries are approved.**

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
containing `.env` was added to the repository so it **cannot be committed**, and the file is
**untracked**. Recommended follow-up: move the file to the workspace root `.env` (outside the
repository) so it matches the documented rule in §3.2.3. **No credential value was read into
any document, output or log during this test.**

### 3.1 Access routes requiring approval

| Route | Purpose in the pilot | What approval covers | Current known state |
|---|---|---|---|
| **CDSE authentication** | Fetching Sentinel-2 L2A and Sentinel-1 GRD assets for the 12 cells; reading quota headers | Obtaining and using a CDSE account for the pilot only, within the 20 GB/cell staging ceiling | Catalogue and STAC metadata are readable anonymously; the token endpoint returns **401 `invalid_client` without credentials**. **Credentials now exist and are verified working** (2026-12-11, under G2): token request 200, asset entitlement 200-with-token / 401-without. Provisioned by the researcher locally; **values never read into any document**. openEO login completed 2026-12-11 (§3.0) |
| **openEO account access** | Running the equivalent cloud workload and recording credit consumption against the 500-credit cap | Logging in and running the 12 cells as batch/sync jobs, with spend tracked | Backend reachable anonymously (API 1.2.0); collections and processes confirmed; **authenticated account access verified 2026-12-11** (`AUTH_OK`, job list `count=0`, zero credits consumed); **remaining credit balance not yet read** — to be confirmed at gate recheck R2 against the 500-credit cap |
| **CDS / EWDS access** | Only if ERA5-Land or GloFAS are actually needed for the pilot cells | Provisioning tokens for CDS and/or EWDS **if** those routes are selected | **Keys already present and set** in the workspace-root `.env`: `CDSAPI_URL`, `CDSAPI_KEY`, `EWDS_API_URL`, `EWDS_API_KEY` (existence confirmed 2026-12-11; **values never read, printed or logged**). Validity and entitlement **untested**. Not needed unless the researcher selects those inputs |
| **WEkEO HDA (existing local keys)** | Alternative authenticated route for Copernicus **source downloads** if CDSE turns out to be unavailable | **Separate researcher approval required** — using WEkEO would be a route change from the approved CDSE/openEO design | `WEKEO_USER`, `WEKEO_PASSWORD`, `WEKEO_TOKEN` present and set (names only; values never read). The `.env.example` marks these as "needed only for authenticated source downloads" |

**Credential inventory (names only, values never read):** the workspace-root `.env` (outside
the repository) contains seven set variables — `WEKEO_USER`, `WEKEO_PASSWORD`, `WEKEO_TOKEN`,
`CDSAPI_URL`, `CDSAPI_KEY`, `EWDS_API_URL`, `EWDS_API_KEY`. **Also present** (2026-12-11,
provisioned by the researcher): `CDSE_EMAIL` and `CDSE_PASSWORD` in `docs/literature/.env`
(inside the repository working tree, untracked and ignored — see the §3.0 handling note);
`CDSE_USERNAME` is empty (the login e-mail is used as the username); the openEO session is
established via OIDC with its refresh token cached **outside** the repository at
`%APPDATA%\openeo-python-client\refresh-tokens.json` (path from the installed client's own
configuration; file exists, **contents never read**). **Absent:** any NASA/Earthdata entry.
**Tested 2026-12-11 under G2:** CDSE token + asset entitlement and the openEO login — both
working. **Untested:** the CDS, EWDS and WEkEO keys (routes not selected; using WEkEO would
be a route change requiring separate approval).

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
   Moving it to the workspace root remains the recommended end-state. This must remain true.
4. **Never save credentials in documentation.** Only variable *names* may appear in
   documentation (as in the `.env.example` templates); values never do.
5. **Use the existing `.env.example` convention.** Copy the template locally, fill values
   locally, keep `.env` out of version control; existing process-environment variables take
   precedence over `.env`.
6. **Least privilege, shortest life.** Use pilot-only accounts where available, the 10-minute
   CDSE token lifetime as given, and the minimum scopes needed for the 12 cells.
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
  processing, any further authenticated activity beyond completing the openEO login check, and
  account creation by the agent.
- No credential may be supplied through the chat, and no value was read into any output.

---

## 4. Validation approval register (V1–V5)

Each row: **evidence** already collected, **implication** if approved/rejected, **approval
required**. Full detail is in the
[validation reference assessment](../datasets/validation_reference_assessment.md).

| ID | Decision | Evidence already held | Implication | Approval required |
|---|---|---|---|---|
| **V1** | **Garba et al. (2023) dataset licence confirmation** | Data-availability statement confirmed: 10 m wetland shapefile + 1,500 control points (900 training / 600 held out) at Research Data Leeds, **DOI 10.5518/1314**; study covers southern Nigeria, 2018 only ([literature matrix M1](../literature/literature_matrix.md)) | **If approved:** those points may be used as a southern-stratum reference for 2018 only, subject to class-definition crosswalk and held-out discipline. **If not:** southern reference rests on the probability sample alone | Researcher to confirm the licence permits reuse and derivative publication, and to accept the single-year, regional limitation |
| **V2** | **NIHSA data-request authorisation** | The `request-data` route was confirmed reachable; no request submitted, no data received, format/latency/cost unknown | **If approved:** a formal request may be issued for river stage/discharge and inundation reports, giving independent wet-season evidence for the humid south. **If not:** wet-season southern validation relies on SAR interpretation plus whatever field/photo evidence exists | Researcher must authorise contacting NIHSA and define the variables, period and contact route. *No contact has been made* |
| **V3** | **Sentinel-1 inclusion in the primary methodology** | S1 coverage verified for all eight years with no seasonal blackout; one local gap (BIR, Jun–Jul 2025); wet-season optical unusable in the humid south (0 scenes ≤40 % cloud) | **Decisive for independence:** if S1 is in the primary method, SAR-based reference interpretation is no longer independent and the validation design must be re-specified. Also fixes the missing-observation rule and the SAR vegetation limitation (R9) handling | Researcher decision on whether the 2018–2025 primary series is optical-only, SAR-only, or fused |
| **V4** | **Independent probability-based validation sampling design** | No probability sample exists; existing point sets are convenience samples (Garba), purposive (Ramsar), or clear-sky-biased (Landsat) — see [validation assessment §4](../datasets/validation_reference_assessment.md) | Required for error-adjusted class areas and honest confidence intervals (R5). Determines strata, sample size, allocation, interpretation protocol and held-out rules — **must be fixed before interpretation, never after seeing the map** | Researcher approves the sampling frame, sample size/allocation, and the interpretation protocol |
| **V5** | **Ramsar polygon source and licence confirmation** | Official RSIS export retrieved (18 sites, 1,109,169 ha) via text proxy; **PDF centroid coordinates are erroneous for several sites**; site terms/licence not retrieved (direct access 403/418) | **If approved with polygons:** Ramsar becomes a stratification/context layer. **If only points/centroids are available:** it must not be used for any spatial operation | Researcher approves the polygon source (RSIS official geometry) and confirms terms of use |

**None of V1–V5 has been approved. No reference dataset has been downloaded and no agency has
been contacted.**

---

## 5. Supporting-dataset decision register

**Two distinct questions are kept separate throughout:**
**(A) licence verification** — *what does the licence say?* (evidence gathering), and
**(B) redistribution permission** — *may we republish the dataset or our derived products?*
(a separate researcher decision that licence verification alone does not grant).

### 5.1 CHIRPS v2.0 vs v3.0 — comparison and recommended choice

| Criterion | CHIRPS v2.0 | CHIRPS v3.0 |
|---|---|---|
| Resolution | 0.05° (0.25° daily also distributed) | **0.05° (same grid)** |
| Latitude range | 50 °S–50 °N (covers Nigeria) | 60 °N–60 °S (covers Nigeria) |
| Period | 1981 → **December 2026 (series ends)** | 1981 → near-real time (ongoing) |
| 2018–2025 completeness | Full period available | **Verified: monthly and annual GeoTIFFs present for every month and every year 2018–2025** (HTTP 200, 2026-12-11) |
| Latency | Preliminary ≈ +2 days; final ≈ 3rd week of following month | Same pattern; irrelevant for a completed window |
| Licence documentation | Terms not re-read in this run | **CC BY 4.0** documented on the v3 product pages |
| Maintenance | Legacy release, ends Dec 2026 | Current, actively maintained |
| Community precedent | Very widely used in published Africa/Nigeria studies | Newer; fewer published comparisons |

**Recommended choice: CHIRPS v3.0**, subject to the three confirmations in §5.4.

*Rationale:* identical 0.05° grid means no resampling change; the whole study window sits
inside a single, currently maintained release with a clearly documented CC BY 4.0 licence;
and choosing the release that is still maintained avoids building a pressure series on a
release that terminates in the same month the study documentation is being written. The main
counter-argument — comparability with published studies that used v2.0 — does not affect
**internal** consistency, which is what the eight-year series requires.

*Binding conditions if accepted:* use **one version for all eight years**, record the version
and file checksums, and **never mix v2 and v3 files in one series** (R14). If the researcher
instead selects v2.0, its licence text must be confirmed first (§5.4).

### 5.2 Licence verification status

| Dataset | (A) Licence verification — evidence held | Status | (B) Redistribution permission |
|---|---|---|---|
| **CHIRPS** | v3.0 product pages document **CC BY 4.0**; v2.0 terms not re-read | **Partial** — complete if v3.0 chosen; v2.0 terms outstanding | **Not granted.** Attribution and any republication decision require separate researcher approval |
| **GloFAS** | Catalogue lists **"CEMS-FLOODS datasets licence"**, DOI `10.24381/cds.a4fdd6b9`; **full licence text not retrieved** | **Outstanding** | **Not granted.** Do not redistribute GloFAS data or derived discharge products until the text is read and approved |
| **WorldPop** | **CC BY 4.0** taken from the site footer; the site's **terms-of-use URLs returned 404** | **Partial** — canonical terms page outstanding | **Not granted.** Attribution wording to be confirmed with the canonical terms |
| **Ramsar / RSIS** | Terms **not retrieved** (direct access 403/418; export obtained via text proxy); several PDF centroids erroneous | **Outstanding** | **Not granted.** Site polygons and the export table may not be republished until terms are confirmed |

### 5.3 What "licence verification" does and does not mean

- **Verification** = reading the provider's actual licence/terms text and recording it, with a
  date and a link, so the project knows what is permitted.
- **Permission to redistribute** = a **separate researcher decision** about publishing the
  dataset itself, or products derived from it, in a paper, repository or supplement.
  Verifying a licence never auto-grants this. CC BY licences, for example, permit reuse but
  impose **attribution requirements** that must be written into the citation and the
  data-availability statement.
- Nothing in this section authorises downloading any of these datasets.

### 5.4 Outstanding actions (all blocked pending approval)

1. Read and record the **CHIRPS** version actually chosen; if v2.0, confirm its terms.
2. Retrieve and record the **GloFAS "CEMS-FLOODS datasets licence"** text (DOI above).
3. Locate the **WorldPop canonical terms-of-use page** (current URLs 404) and confirm the
   attribution string.
4. Retrieve the **Ramsar/RSIS terms of use** and an official **polygon** source (V5).
5. Separately decide, per dataset, whether redistribution of the data or of derived products
   is permitted — recorded here as an explicit decision, never assumed.

---

## 6. Register status

| Section | State |
|---|---|
| §1 Preliminary decisions P1–P9 | **Recorded** (as given by the researcher) |
| §2 AOI geometries | **Proposed — awaiting approval** |
| §3 Authenticated access | **G2 signed (limited scope) and G3 signed — CDSE and openEO both verified working; zero credits consumed (§3.0)** |
| §4 Validation V1–V5 | **All pending — no contact, no downloads** |
| §5 Supporting datasets | **Licence verification partial; redistribution not granted** |
| Pilot execution | **NOT AUTHORISED** |

**History:** all earlier decisions in the [decision log](decision_log.md) — readiness audit
acceptance, all-Nigeria extent, Sentinel primary series with JRC as a separate 2018–2024
comparison, association-only reporting, and the exclusion of a national archive download —
remain in force and unaltered. This register adds to them; it changes none of them.

**Next step:** researcher review of this register, the [AOI proposals](../datasets/pilot_aoi_proposals.md)
and the [gate checklist](pre_pilot_gate_checklist.md), followed by an explicit, separate
authorisation decision before anything executes.
