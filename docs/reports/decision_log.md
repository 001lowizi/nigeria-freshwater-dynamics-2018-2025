# Readiness Decision Log

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of
Inland Freshwater Ecosystems in Nigeria (2018–2025)  
**Review date:** 2026-12-09. **Status:** Initial readiness audit accepted; this
follow-up authorises documentation corrections only.

## Decisions already approved

| Decision | Agreed position |
|---|---|
| Readiness audit | The researcher accepted the initial readiness audit. Acquisition and processing require separate authorisation. |
| Scientific extent and period | **All Nigeria, 2018–2025 inclusive.** Regional areas may be used for technical pilots. They do not redefine the study area or support national inference on their own. |
| Primary and reference series | Apply one consistent Sentinel-based methodology to all eight years. Use JRC Global Surface Water v1.5 for a separate open-water comparison through 2024; do not splice or use it to fill the primary series. |
| Interpretation and validation | Report environmental pressure relationships as associations. Keep comparison products, including Dynamic World, separate from independent validation. |
| Data and work limits | Keep the national Sentinel archive out of any download plan. This correction stage stops at documentation. |

## Corrections made

| Item | Change and record |
|---|---|
| JRC epochs | The [dataset catalogue](../datasets/dataset_availability_catalogue.md) separates v1.4 historical annual coverage (1984–2021), revised historical layers in v1.5, and the Landsat Collection 2 extension (2022–2024). It records calibration/geolocation and interpretation limits at the collection boundary, and that 2025 has no JRC counterpart. |
| Study area and processing | The [readiness report](research_readiness_report.md) and [API note](../api/copernicus_api_readiness.md) retain all Nigeria as the scientific extent, treat catalogue counts as spot checks, and propose the same limited workload for a controlled local versus openEO/cloud pilot. No national architecture has been selected. |
| Literature quality | The [literature matrix](../literature/literature_matrix.md) records bibliographic sources, first-online and issue dates, and content-access status. The [gap assessment](../literature/gap_assessment.md) uses supported evidence and limits its conclusions to the reviewed corpus. |
| Local reuse | The [provenance checklist](../datasets/local_dataset_provenance_checklist.md) distinguishes the files actually present from the sibling manifest. It records national suitability by role and identifies Benue/Makurdi extracts, time gaps, and metadata conflicts. These constraints carry into the [risk register](methodological_risk_register.md). |

## Outstanding acquisition-stage decisions

| Pending decision | Evidence needed before a decision |
|---|---|
| Pilot and access | Approve limited test areas, dates, workloads, acceptance thresholds, storage and spending caps. Confirm CDSE asset access and openEO account entitlements, and CDS/EWDS access only if those routes/products are selected. |
| National processing architecture | Compare both pilot routes using the same input vintages and processing rules. Use output agreement, usable coverage, reproducibility, job reliability, capacity and total cost to choose the route. |
| National inputs and primary method | Verify the national geometry and actual tile/year/season availability. Finalise Sentinel product versions, grid, seasonal windows, observation thresholds, and the Sentinel-1 role and missing-data rules consistently across 2018–2025. |
| Reference and local assets | Confirm JRC asset identifiers and the comparison protocol. Resolve outstanding provenance issues, approve each local file only for its verified coverage and role, and select consistent national ancillary releases where needed. |
| Validation and literature | Approve independent reference sampling and uncertainty reporting. Check unresolved full-text items and publication-date discrepancies before citing their unverified content or metadata as definitive. |

## Task 9 — preliminary pilot decisions and approval registers (2026-12-11)

Documentation only. **The controlled pilot is not authorised to run.** All decisions above
remain in force exactly as written; nothing in this section supersedes them.

### Preliminary decisions recorded

| # | Item | Position recorded |
|---|---|---|
| P1 | Pilot scope | **Approved in principle** |
| P2 | Pilot locations | **OBU, LOK, NGU** |
| P3 | Years | **2018 and 2025** |
| P4 | Seasons | **Dry = January–March; wet = July–October** |
| P5 | Workload | **12 bounded workload cells per route** |
| P6 | Local storage staging ceiling | **20 GB per cell** — a maximum, not a target; free disk must be re-measured before any future execution |
| P7 | openEO expenditure ceiling | **500 credits total for the entire pilot** — hard aggregate limit, not per cell; no automatic top-up or additional expenditure without a new explicit approval |
| P8 | Quality tolerances | **Approved in principle and binding** (pilot design §5) |
| P9 | National acquisition | **Prohibited pending a separate explicit approval** |

### Registers and checklists added

| Deliverable | Purpose |
|---|---|
| [Researcher approval register](researcher_approval_register.md) | P1–P9 record, outstanding AOI detail, authenticated-access checklist with secure credential-handling rules, validation register V1–V5, supporting-dataset register (CHIRPS v2/v3 recommendation, GloFAS, WorldPop, Ramsar licences) with licence verification kept separate from redistribution permission |
| [Pre-pilot gate checklist](pre_pilot_gate_checklist.md) | Gates G1–G10 with status, credit-budget arithmetic, stop conditions, pre-execution recheck sequence, sign-off block |
| [Pilot AOI proposals](../datasets/pilot_aoi_proposals.md) | Exact 10 km × 10 km geometries for OBU, LOK, NGU in EPSG:32632/EPSG:4326 with extents, justification, ADM1 containment and MGRS tile membership — **awaiting researcher approval** |

### State of the outstanding decisions above

| Pending decision | Progress after Task 9 |
|---|---|
| Pilot and access | Scope, locations, years, seasons, workload, ceilings and tolerances now recorded; **G1–G4 (AOI approval, access approval, credential provisioning, disk measurement) remain pending** |
| National processing architecture | Unchanged — awaits pilot results; both routes still candidates |
| National inputs and primary method | Sentinel-1 role (V3) still open; seasonal windows and observation thresholds fixed in principle by P4/P8 |
| Reference and local assets | V1, V2, V4, V5 open; no reference data downloaded, no agency contacted |
| Validation and literature | V4 (probability sampling) is the controlling open item |

**History preserved:** the readiness-audit acceptance, all-Nigeria extent, Sentinel primary
series with JRC as a separate 2018–2024 comparison, association-only reporting, Dynamic World
as comparison only, and the exclusion of a national archive download are all unchanged.
Task 8's status **A — READY FOR CONTROLLED PILOT** (see [acquisition stage risk updates](acquisition_stage_risk_updates.md))
is unchanged; Task 9 prepares the gate but does not open it.

### Access test executed under G2 (2026-12-11)

The researcher instructed: *"you can add the rest and try and see if it goes through"* —
recorded as **G2 approval with limited scope**: one credential/access test only. It does not
authorise the pilot, downloads or processing.

| Event | Outcome |
|---|---|
| Credentials found | Researcher placed `CDSE_EMAIL` + `CDSE_PASSWORD` in `docs/literature/.env` (**inside the repository**); `.gitignore` containing `.env` added — file is now ignored and untracked. Move to workspace root recommended. **No value read into any output, log or document** |
| CDSE token request | ✅ 200 — access token (30 min) + refresh token; `aud=CLOUDFERRO_PUBLIC`; token never printed |
| Asset download entitlement | ✅ `HEAD $value` → **200 with token, 401 without** (no imagery bytes downloaded) |
| openEO authentication | ✅ Completed 2026-12-11 — backend (`/openeo/1.2`) rejects the CDSE download token (audience) and HTTP Basic, so the researcher completed its OIDC **device-code + PKCE** login in a browser: `AUTH_OK`, authenticated job list `count=0` (**zero credits consumed**), refresh token stored locally by the client |
| Packages installed | Researcher approved installs: **`openeo` 0.55.1** and **`cdsapi`** added to the root venv and recorded in `requirements.txt`; `pip check` clean. (`requests`, `hda`, `python-dotenv` already present) |

**Gate state after this test:** G2 **signed (limited scope)**; G3 **signed — both pilot routes
verified working** (CDSE token + asset entitlement; openEO login, zero credits consumed);
**G1 (AOI approval) and G4 (disk measurement) still pending — the pilot remains NOT authorised.**
