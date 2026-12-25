# Readiness Decision Log

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of
Inland Freshwater Ecosystems in Nigeria (2018–2025)  
**Initial review:** 2026-12-09. **Current status:** [Task 16](#task-16--local-cdse-acquisition-pipeline-2026-12-13)
implements and synthetic-tests the offline local acquisition pipeline; [Task 15](#task-15--alternative-platform-assessment-2026-12-12)
records the alternative-platform assessment; [Task 14](#task-14--engineering-diagnostic-and-preflight-gate-2026-12-12)
records the engineering diagnostic approval. All keep the **NO-GO for requesting paired runtime
preflight; execution is not authorised**. The seven Task 11 design approvals stand. Earlier
entries preserve their state at the time.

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
| Pilot and access | Scope, locations, years, seasons, workload, ceilings and tolerances now recorded; **G1 and G4 remain pending — G2 (access test) and G3 (credentials) were signed on 2026-12-11** (see access-test entry below) |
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

## Task 10 — AOI review, documentation reconciliation, method note (2026-12-11)

Read-only review and documentation. **Nothing was executed, nothing was approved, no imagery
or reference data was downloaded, no authentication was performed, no credits were consumed.**
Deliverables: [AOI scientific representativeness review](aoi_scientific_representativeness_review.md) ·
[pre-pilot documentation reconciliation](pre_pilot_documentation_reconciliation.md) ·
[Sentinel-1 methodology decision note](sentinel1_methodology_decision_note.md) ·
[pilot workload manifest proposal](../datasets/pilot_workload_manifest_proposal.md).

### Decisions awaiting review at the end of Task 10 (historical)

| # | Unresolved decision | Where documented | Status |
|---|---|---|---|
| **T10-1** | **AOI geometries (G1)** — review recommends **RETAIN** all three (OBU, LOK, NGU) with caveats: OBU straddles Cross River/Ebonyi per the local boundary file; LOK dual-tile staging must be accepted with the geometry; NGU wetland context pending V5 | [AOI review §8](aoi_scientific_representativeness_review.md); [AOI proposals](../datasets/pilot_aoi_proposals.md) approval block | **Open — researcher** |
| **T10-2** | **Site-code expansions** — OBU = Obubra, LOK = Lokoja, NGU = Nguru (coordinate matches, inference) | [AOI review §2](aoi_scientific_representativeness_review.md); [manifest §2](../datasets/pilot_workload_manifest_proposal.md) | Open — researcher confirmation |
| **T10-3** | **Authoritative-boundary check timing** — confirm the OBU state straddle against COD-AB (OSGOF) or GRID3 full precision, before or after the pilot; not required for Nigeria containment, only for state-level reporting | [AOI review §7](aoi_scientific_representativeness_review.md) | Open — researcher |
| **T10-4** | **V3 — Sentinel-1 role** (optical-only / SAR-only / fusion). The note recommends **fusion with a pre-specified seasonal dominance rule** and sets out its validation-independence consequences; the pilot (which already stages both product types) produces the evidence for this decision | [Sentinel-1 note §6](sentinel1_methodology_decision_note.md) | Open — researcher (unchanged) |
| **T10-5** | **Manifest acceptance** — 12 cells + 1 determinism repeat (recommended: a LOK cell), LOK dual-tile rules ((date, orbit) dedupe, primary/fallback mosaic, west-strip reporting), AOI-clip-only staging | [Manifest §8](../datasets/pilot_workload_manifest_proposal.md) approval block | Open — researcher |
| **T10-6** | **Move `docs/literature/.env` to the workspace root** (recommended end-state; the file is currently ignored and untracked inside the repo) | [Reconciliation §4](pre_pilot_documentation_reconciliation.md) | Open — researcher action |

### Reconciliation record

Eleven stale status lines across the approval register, gate checklist, risk updates and this
log were corrected to match the already-recorded 2026-12-11 access test (C1–C11, each listed
with before/after in [reconciliation §2](pre_pilot_documentation_reconciliation.md)). No
decision, approval, cap or tolerance was altered. **P1–P9, G1–G10, the QC tolerances, Task 8
status A and the risk register stand unchanged; the pilot remains NOT authorised (G1 and G4
open).**

## Task 11 — unified methodology and open research decisions (2026-12-11)

### Researcher's Task 10 approvals recorded

| # | Approved | Scope |
|---|---|---|
| 1 | **AOI geometries (G1)** | OBU, LOK and NGU unchanged, as defined in the [AOI record](../datasets/pilot_aoi_proposals.md). |
| 2 | **Site codes** | OBU = Obubra, LOK = Lokoja, NGU = Nguru. |
| 3 | **Administrative boundary** | Local geoBoundaries/GRID3 snapshot for national containment. Precise state attribution remains unverified and would need authoritative confirmation (including the OBU state split). |
| 4 | **Unified optical–SAR fusion direction** | One framework across all eight years and both seasonal windows. Detailed V3 implementation remains open. |
| 5 | **LOK tiles** | Both T32NKP and T31NHJ, with AOI-level deduplication and provenance. |
| 6 | **Pilot workload manifest** | 12 primary cells per route plus one exact determinism repeat (LOK 2025 dry), as [listed](../datasets/pilot_workload_manifest_proposal.md). |
| 7 | **Staging strategy** | AOI-clipped, no full-scene staging, 20 GB per cell maximum. The separate 500-credit aggregate ceiling remains binding. |

**Researcher instruction:** “Proceed with the unified optical–SAR framework. Do not use separate
seasonal classification systems.” This supersedes the Task 10 seasonal dominance recommendation.
These seven decisions are design approvals. P9 and G9–G10 continue to prohibit national
acquisition and processing. No dataset acquisition, new authentication, credit spending or pilot
execution was authorised.

### Evidence and decisions still open

| Item | Finding / proposal (not an approval) | Researcher decision needed |
|---|---|---|
| **V3 implementation** | [Unified proposal](unified_optical_sar_methodology_proposal.md): one native-missing gradient-boosted tree classifier across seasons; calibrated SAR and valid optical features on a proposed common 20 m equal-area grid. | Freeze class definitions, grid, preprocessing, inputs, coverage and confidence gates, calibration and decision rules. No separate seasonal classifier. |
| **V4 independent validation** | [Validation proposal](independent_validation_design_proposal.md): spatially held-out probability panel, blinded independent interpretation, design-weighted accuracy/area and unknown-reference accounting. Neither Sentinel sensor, Dynamic World nor other same-input products supply independent truth. | Approve frame, spatial separation, allocation/precision, admissible sources, response and analysis protocol. No samples drawn. |
| **V1, V2, V5** | [Reference review](reference_dataset_and_licensing_review.md): Leeds CC BY 4.0 verified, Garba 2018 southern comparison only recommended; NIHSA request outline drafted; RSIS official records known, authoritative Nigerian GIS polygons and terms unverified. | Approve any V1 comparison/acquisition, V2 request scope/contact/costs, V5 source and terms, and any release separately. No request submitted. |
| **Supporting data and release** | Recommend final CHIRPS v3 at 0.05° monthly, one release/aggregation per series; main provider terms documented in [licensing review](reference_dataset_and_licensing_review.md#4-supporting-datasets--exact-role-version-and-terms). | Select releases, variables, access and applicable terms, and decide release of original or adapted data separately. |
| **G4 and R2** | [Infrastructure update](pre_pilot_infrastructure_readiness_update.md): 138.47 GB (128.96 GiB) free on `C:\`, 2026-12-11 23:43:19 UTC+01:00; suitable planning headroom for one clipped cell. Current openEO balance/compute entitlement unverified. | G4 remains pending re-measurement and acceptance; separately authorise any authenticated entitlement/balance recheck. |
| **Credential relocation** | `docs/literature/.env` is present inside the working tree, ignored/untracked; workspace `.env` and openEO cache are outside. Dedicated private location and loader-path verification proposed in the infrastructure update. | Separate explicit approval before changing credential locations; none moved. |
| **Pilot and national scope** | G1 approved, G2 limited prior test complete, G3 provisioning signed, G5–G8 as set, G9–G10 in force. Clipped delivery, peak capacity, route parity and actual costs await verification. | Freeze bounded pilot settings, close applicable gate rechecks and issue explicit pilot execution authorisation separately. National route/scale remains a later decision under P9; no national work. |

**Task 11 stop:** documentation and read-only infrastructure review complete. No imagery or
reference dataset downloaded, no processing or samples, no authentication and no credits used.

## Task 12 — final technical review (2026-12-12)

All seven design approvals stand, including the AOIs, national-containment-only boundary,
single unified classifier, both LOK tiles, 12 primary cells and replay, clips, caps and QC.

| Record | Finding / recommendation | Status |
|---|---|---|
| [Technical methodology](final_technical_methodology_review.md) | Catalogue evidence supports a fixed S1A ascending look (30 at OBU/LOK; 59 at NGU) in every seasonal window. Propose 20 m EPSG:6933, half-month medians, one boosted tree scorer with explicit nulls and a separately qualified radar-only release rule. | V3 implementation and frozen scorer require approval; no usable-pixel results. |
| [Independent validation specification](independent_validation_final_specification.md) | Two-stage spatial probability panel, independent blinded reference and design-based inference with unknowns and paired change. | V4 approval and reference access needed before sampling, not for route QC. |
| [Pilot executability](controlled_pilot_executability_assessment.md) | LOK lists both tiles in all four windows; no scope change required. Compatible clipped/RTC paths, enforceable 500-credit bounds and execution-time G4, and a pinned scorer/change encoding remain open. | **NOT READY.** Resolve the [blockers](controlled_pilot_executability_assessment.md#2-blocking-issues), close applicable rechecks, then seek separate explicit pilot authorisation. |

**Task 12 stop:** public catalogue and documentation review only. No imagery or reference
data downloaded, no processing or samples, no project authentication and no credits used.

## Task 14 — engineering diagnostic and preflight gate (2026-12-12)

- **Approval:** The researcher approved Task 13's unchanged engineering diagnostic for G7
  class/change route agreement only. No scientific accuracy or ecological claim is authorised;
  no preflight or pilot execution approval was given. The ≥98% class and ≥95% change tolerances
  and all other approved scope and limits stand.
- **C resolved offline:** [Task 14 report](task_14_implementation_report.md) records verification
  of the frozen grid, AOI mask, revision pins and handoff hashes, and comparison of the four
  change codes. Thirty synthetic tests passed. No live G7 results or V3/V4 scientific finding.
- **A partially resolved:** Bounded route specifications exist; runtime evidence for clipping,
  common terrain correction/DEM, masks, alignments and immutable LOK source inputs is absent.
- **B still blocking:** No applicable proof of a provider-enforced 500-credit aggregate ceiling
  or equivalent all-in maximum. The 20 GB per-cell scratch guard is not provisioned or demonstrated.
  **NO-GO** until the [blocker register's evidence](pre_pilot_blocker_register.md) for requesting
  a paired runtime preflight is in place. Execution needs separate authorisation.

No real imagery downloaded, staged or processed. No CDSE/openEO authentication or provider
jobs initiated; zero credits consumed. No national work.

## Task 15 — alternative platform assessment (2026-12-12)

Documentation and public-evidence assessment only. The [report](alternative_platform_assessment.md)
compares bounded local CDSE, CDSE openEO, Google Earth Engine (noncommercial), Microsoft
Planetary Computer and Element 84 Earth Search against the frozen recipe and the resource
controls.

| Decision | Recorded position |
|---|---|
| **Primary architecture** | **Bounded local CDSE** — the only route that preserves the pinned S1 revisions, local γ°/GLO-30 RTC, both LOK tiles, 20 m EPSG:6933 grid and masking control without a methodology change. CDSE openEO remains the paired comparison route; its implementation is retained. |
| **Fallback A** | **Planetary Computer** for S2 L2A COGs and, if needed, S1 RTC — conditional on a recorded baseline re-freeze (2018 LOK items currently have 0 exact product matches with CDSE), a PlanetDEM/GLO-30 equivalence decision and a SAS-refresh path. |
| **Fallback B** | **Earth Search** `sentinel-2-c1-l2a` for S2 (exact CDSE baseline matches in all four LOK windows), with **S1 retained on CDSE** because Earth Search S1 is requester-pays and has no RTC collection. |
| **Rejected** | **Earth Engine** for core production: its S1 GRD is σ° with SRTM/ASTER (not γ°/GLO-30), 2017–2018 S2 L2A coverage is not yet global, and its quotas restrict throughput rather than enforce a cap. |
| **Blocker B** | **Unchanged.** No platform supplies a provider-enforced all-in cap; published controls are monthly quotas, throttles, alerts or retrospective billing. The 500-credit ceiling and 20 GB/cell limit stand, and cloud execution stays blocked. |
| **New preflight** | **Not designed.** The existing Task 13 paired LOK preflight already tests the binding unknowns; a fallback preflight would only be meaningful after a recipe re-freeze, and no preflight can close blocker B. |
| **Cost evidence** | No monetary estimate is invented; missing prices, EECU/credit-per-cell and egress costs are recorded as unknown in the report. |

Scope, AOIs, years, seasons, unified optical–SAR method, both LOK tiles, grid, compositing,
G7 tolerances, independent validation, P1–P9 and G1–G10 are unchanged. No imagery was
downloaded, staged or processed; no authentication test, provider job or credit consumption
occurred; no national work was performed.

## Task 16 — local CDSE acquisition pipeline (2026-12-13)

Offline engineering only. The [report](local_cdse_acquisition_pipeline.md) records the package
in `pilot/acquisition/` and 58 new tests (88 passing). No authentication test, catalogue query,
imagery download, staging, processing, provider job or credit use occurred.

| Decision | Recorded position |
|---|---|
| **Package structure** | Separate `workload`, `auth`, `catalog`, `manifest`, `resources` and `download` modules, importable without network access. |
| **Discovery contract** | Approved AOIs, both LOK tiles, inclusive 1 Jan–31 Mar / 1 Jul–31 Oct windows and 2018/2025 only; STAC and OData request builders are tested offline. Live field names remain **Catalogue-verified: no**. |
| **Manifest identity** | Pin exact product ID, baseline/revision, date, tile/orbit, size, endpoint, integrity and status. Version is SHA-256 over identity fields only. Missing, changed or extra products are reported; a changed revision is never adopted silently. |
| **Local controls** | 20,000,000,000 bytes per cell; 260,000,000,000-byte derived aggregate; one OS-level job lock; bounded retries; pre-write disk check; partial resume; checksum enforcement. **Synthetic-tested only**, not provisioned as a filesystem quota. |
| **Bounded access** | The downloader streams bytes, not products in memory. OData delivers whole-product ZIPs; S3 `eodata` exposes unpacked objects but needs SigV4 and a range reader, neither implemented. A **full-product S1 staging decision remains open**: bounded scratch → clip → delete, an approved signed S3 object/range reader, or a COG/RTC fallback. |
| **S3** | `eodata` requires SigV4, which is not implemented. Only supplied HTTPS/presigned assets are accepted; direct `s3://` support is not claimed. |
| **Blockers** | A unchanged; **B remains blocking** (no provider hard cap, no provisioned quota, no runtime measurement, G4 pending); C unchanged. |
| **Execution** | Not authorised. No preflight request, download or pilot action follows from Task 16. |

Scope, AOIs, years, seasons, unified optical–SAR method, both LOK tiles, grid, compositing,
G7 tolerances, independent validation, P1–P9 and G1–G10 are unchanged. No national work was
performed.

## Task 17 — bounded S3 access and storage controls (2026-12-13)

Offline engineering and documentation only. The [report](bounded_cdse_access_and_storage_controls.md)
records the S3 contract in `pilot/acquisition/s3.py`, the staging comparison in
`pilot/acquisition/staging.py`, the enforcement taxonomy in `pilot/acquisition/enforcement.py`
and 36 new tests (124 passing). No credential value was read, no S3 token generated, no
authenticated request sent, no imagery downloaded and no disk quota or volume provisioned.

| Decision | Recorded position |
|---|---|
| **S3 access** | Implement CDSE **path-style** access (`https://eodata.dataspace.copernicus.eu/eodata/<key>`), region `default`, service `s3`, SigV4 with `UNSIGNED-PAYLOAD`; temporary access/secret keys are separate from the account password and are redacted in representations. |
| **Object identity** | Use HEAD `Content-Length`, ETag, `x-amz-checksum-sha256`, `Last-Modified` and optional version ID. ETag is a revision token, not a multipart checksum; the pinned manifest revision remains product/baseline/orbit identity. |
| **Bounded reads** | Require a per-object byte cap, refuse a complete-object plan by default, require `206`, validate `Content-Range`, refuse a `200` full body, send `If-Match`, retry only a short body, and account retried bytes. |
| **S1 staging** | **Bounded S3 ranges / COG_SAFE are the required route.** A whole-product OData ZIP is not approved as a default for a small AOI; it is only a separately approved fallback with bounded scratch, clip-before-retain, verified deletion and a within-limit peak estimate. |
| **RTC and DEM** | The range reader does **not** perform RTC. A qualified local RTC engine and pinned GLO-30 DEM remain mandatory; without them the S1 range route is blocked, not replaced by a ZIP. |
| **Windows enforcement** | Application guards, ledger, scratch monitor and single-job lock are **not** hard filesystem limits. NTFS per-user quota and fixed-size VHDX are hard candidates; job objects cap memory/processes, not disk bytes. **None is provisioned.** |
| **Runtime evidence** | The plan measures downloaded bytes, peak scratch, peak process memory, temp growth, per-cell retained bytes, cleanup effectiveness and range-contract compliance. It is documented, **not executed**. |
| **Readiness** | **Not ready.** The smallest safe sequence after separate authorisation is HEAD → one small range → one annotation → hard-control refusal test → fresh G4 → RTC/DEM qualification → bounded cell pilot. |
| **Blockers** | A unchanged; **B remains blocking** (no provisioned hard control, no provider all-in cap, no runtime measurement, G4 pending); C unchanged. |

Scope, AOIs, years, seasons, unified optical–SAR method, both LOK tiles, grid, compositing,
G7 tolerances, independent validation, P1–P9 and G1–G10 are unchanged. No imagery was
downloaded, staged or processed; no authentication test, provider job or credit consumption
occurred; no national work was performed.

## Task 20 ? first pilot cell: live acquisition and unified processing (2026-12-15)

Live authenticated CDSE S3 acquisition of `PILOT-OBU-2018-DRY` and the approved
clip-safe processing route. The [report](task20_pilot_cell_acquisition_and_processing.md)
records 20 objects (107,678,171 bytes read, 107,556,047 bytes staged), six feature
rasters (24,302,284 bytes) and 67 new tests (203 passing). No credential value was
printed or committed; no openEO job or credit was used; no second cell or national
work was performed.

| Decision | Recorded position |
|---|---|
| **Live access** | CDSE S3 **is** reachable: a signed `HEAD` returned 200 before acquisition and the server is the authority on key validity; a 401/403 would have stopped the run. Credentials stay in the local `.env` and are recorded by variable name only. |
| **Exact assets** | Both products pinned from the Task 19 index were proven to exist on S3: `S2B_MSIL2A_20180125T094249_N0500_R036_T32NMM` (2018-01-25) and `S1A_IW_GRDH_1SDV_20180212T174508_..._FC68_COG` (2018-02-12, ascending, R030, VV+VH). Catalogue metadata alone never proved existence; live `Content-Length` matched every pinned size. |
| **Bounded reads** | 107,678,171 of the 4,000,000,000-byte transfer budget (2.69 %); imagery objects read at 1.5?23.6 %. Tile-granular subsets only; no full scene, no whole-product ZIP retained. |
| **Transport** | The provider truncates long single streams at unobserved offsets, so range reads are chunked (256 KiB) with prefix resume and a bounded retry budget. Recorded as a provider behaviour, not a silent acceptance of short reads. |
| **Integrity** | Stated sizes verified against live `Content-Length`; `ETag` recorded as an **opaque provider identity** with `etag_is_multipart: true` (multipart digests are not MD5); SHA-256 computed locally over each retained subset and re-verified before processing. |
| **Geolocation** | Sentinel-2 windows from the granule GML `asoc` box (JP2 `asoc` and `startPoint` rewritten for the retained block); Sentinel-1 windows from a **bilinear inversion of the 21?10 tiepoint lattice** ? the previous global affine curved by 11 px and would have clipped the AOI's east edge. Live residual 4.05 ? 10??? px. |
| **Recipe** | DN ? SR applied exactly once with `QUANTIFICATION_VALUE` and `BOA_ADD_OFFSET` decoded from the pinned MTD through the product's own `band_id ? physicalBand` map; SCL 0/1/3/7?11 rejected and class 2 flagged **before** resampling; nearest for the categorical layer; valid-pixel weighted aggregation with a 0.80 joint support floor; NDWI/MNDWI/NDVI on the joint mask with a denominator guard. |
| **Sentinel-1 radiometry** | ?0 = (DN / ?0-LUT)? (SNAP amplitude branch, constant 1.0), bilinear in original product coordinates, then dB. **Thermal noise not subtracted** and **RTC/gamma0 not executed** (no RTC engine, no DEM): recorded as limitations, never worked around. |
| **Validation** | Engineering QC only: 20/20 input hashes, 100 % provenance completeness, `GridSpec` contract, joint valid 0.999908 of the AOI. **Scientific validation not performed** ? one cell, one scene, one look; the G7 usable-observation floor is a **report-only flag**, not a pass/fail. |
| **Storage** | Cell 131,858,331 of 20,000,000,000 bytes (0.66 %); aggregate 131,858,331 of 260,000,000,000 (0.05 %). Every output byte is charged to the guard and ledger before promotion. **No hard filesystem cap exists on this host** ? the fixed-volume option was abandoned by user decision to avoid repeated elevation prompts; this is a documented limitation, not a bypass. |
| **Blockers** | A unchanged; **B remains blocking** (no provisioned hard control, no provider all-in cap); C unchanged. The RTC/DEM gap is a new *methodology* gap for this cell and is on the next-step list, not silently closed. |
| **Next step** | Qualify an RTC engine + pinned GLO-30 DEM, acquire the remaining OBU 2018 dry-season observations to reach the floor of 3, implement the paired openEO route and run the G7 comparison ? in that order, then classification, then the next of the 13 cells. |

Scope, AOIs, years, seasons, unified optical?SAR method, both LOK tiles, grid,
compositing, G7 tolerances, independent validation, P1?P9 and G1?G10 are unchanged.
No national work was performed.

## Task 21 - gamma-nought RTC with sarsen on the first pilot cell (2026-12-16)

Gamma-nought radiometric terrain correction for `PILOT-OBU-2018-DRY` from the
pushed Task 20 state, with every Task 20 output preserved. The
[report](task21_rtc_gamma0_pilot_cell.md) records the sarsen 0.9.6 engine and
frozen recipe, the public-bucket GLO-30 `N06E008` tile (documented `2024_1`
deviation), the evidence-based thermal-noise subtraction, three new gamma0
outputs (3,331,356 bytes) and 38 new tests (241 passing). No credential value
was printed or committed; no openEO job or credit was used; no second cell or
national work was performed.

| Decision | Recorded position |
|---|---|
| **RTC engine** | **sarsen 0.9.6** (Python API) - the only locally available engine with documented calibration, orbit handling, DEM handling and terrain correction. ESA SNAP (no java/gpt/snappy), pyroSAR (needs SNAP/GAMMA) and the GDAL CLI are absent and recorded as rejected alternatives. `RTC_PARAMETERS` is frozen in `rtc.py` (`gamma_bilinear`, nearest, grouping 3x3, chunks 1024/2048, bound 128, `seed_step=None`) and recorded verbatim in the manifest; all dependency versions are pinned. Orbit state vectors come from the delivered product annotation; no external orbit file. |
| **DEM** | The approved `2024_1` release is **not anonymously obtainable** for this AOI (public bucket serves the 2021 release; CDSE `2024_1` is Spain-tile infilling; `2023_1` is the restricted-countries release), so the single intersecting public-bucket tile `N06E008` was used with full provenance (URL, licence, 48,848,098 bytes, SHA-256, ETag, NoData, registration note) and the deviation recorded in `dem_prep.py` and the manifest. EGM2008 -> ellipsoidal +21.14 to +22.10 m (PROJ network, `us_nga_egm08_25.tif`); prepared onto the exact frozen lattice in one bilinear step. **Researcher sign-off requested.** |
| **Thermal noise** | **Subtracted exactly once**, evidence-based: annotation `thermalNoiseCorrectionPerformed=false` (so none was applied on delivery and SNAP's operator refuses already-corrected products - no double-correction risk), IPF `002.84` -> SNAP `Sentinel1RemoveThermalNoiseOp` non-calibrated IPF<2.9 branch (range noiseVector interpolation, linear DN^2 subtraction, floor 1e-5), MPC-0392 reference. `noisePowerCorrectionFactor` recorded but **not** applied (the operator does not use it on this code path). Azimuth time equals the line clock to 4.77e-07 s. |
| **Synthetic SAFE** | Full product width 25,249, rows cropped to 3,072 at row 0 (subset origin row 0 / col 19,456, verified from GCPs and `block.col0 = 19 x 1024`). Annotation patched **only** in `rtc_safe`, **only** `numberOfLines` 16809 -> 3072 and `productLastLineUtcTime` -> line 3072's clock; staged inputs never modified (tests re-hash them against the recorded pre-patch SHA-256). `manifest.safe` byte-identical. |
| **Geolocation attribution** | Orbit frame vs tiepoint frame over all 251,275 AOI pixels: azimuth agrees to **0.19 +/- 0.02 lines (~2 m)**; range differs by a two-term model `d_col = 8.58 - 0.1075 * elevation_m` (**r^2 = 0.9935**, zero-height constant 8.32 +/- 0.19 samples) - sarsen's SRGR polynomial has no point-height input so height does not cancel, while the annotation geolocation grid is height-self-consistent. Net pairing uncertainty +/-3 pixels in range. No external ground truth offline: reported as a documented gamma0/sigma0 co-registration uncertainty, not a claim that either frame is wrong; the cross-correlation's +1.3 px row component is not supported by the direct azimuth measurement and is a content-warp artefact. |
| **QC pairing** | Paired per polarisation against its own band (VV = 1, VH = 2; a band-index bug found in QC and fixed before the final run): 251,275 pairs, mean gamma0-sigma0 **+1.16 dB (VV)** / **+0.32 dB (VH)**, Pearson 0.661 / 0.531, best shift [+1, -2] px for both. Task 20 sigma0 preservation proven by re-hash (`all_preserved: true`). Floors counted, not hidden (VV 22, VH 1,376 px below -60 dB). |
| **Reproducibility** | Every completed run produced byte-identical outputs (same three SHA-256 values, 48-234 s wall time) and the manifest is regenerated with full input/output hashes each time. |
| **Storage** | Cell 270,752,821 of 20,000,000,000 bytes (1.35 %); aggregate ledger 184,082,475 of 260,000,000,000 (0.07 %); DEM acquisition charged once (48,892,788). The ledger gained `subtract` so a re-run returns its own previous charge instead of growing usage - repeated runs stayed flat. **No hard filesystem cap exists on this host** (unchanged: elevation prompts avoided by decision); repo-side guards only, recorded as `hard_filesystem_cap_enforced: false`. |
| **Blockers** | A advances: the RTC/DEM qualification that Task 20 listed as the missing methodology piece now exists **for this one cell** (engine, pinned DEM with documented deviation, gamma0 on the frozen lattice, provenance, 241 tests) - still no paired openEO route, no LOK tile verification, no second cell. **B remains blocking** (no provisioned hard control, no provider all-in cap). C unchanged. |
| **Next step** | Researcher sign-off on the DEM-version deviation (or an authenticated 2024_1 fetch), then the remaining OBU 2018 dry-season observations to the floor of 3, then the paired openEO route and the G7 comparison - in that order, then classification, then the next of the 13 cells. |

Scope, AOIs, years, seasons, unified optical-SAR method, both LOK tiles, grid,
compositing, G7 tolerances, independent validation, P1-P9 and G1-G10 are
unchanged. No second cell was started; no national work was performed.

## Task 22 - G7 observation-stack completion for the first pilot cell (2026-12-17)

Four further observations (2 Sentinel-1, 2 Sentinel-2) selected from the Task 19
index under the frozen per-sensor rules and acquired through the bounded CDSE S3
pipeline, then processed (sigma-nought, then gamma-nought per new look, then the
stack) so `PILOT-OBU-2018-DRY` reaches the G7 usable-observation minimum with the
scorer's own primitives. The [report](task22_obu_2018_dry_observation_completion.md)
records 40 new objects (222,123,219 bytes read, 221,877,742 staged), six new
sigma/gamma outputs plus two new per-date optical products, the stack manifest with
the readiness assessment, 18 new tests (259 passing) and nine new manifests. The
[paired comparison specification](paired_route_comparison_specification.md) was
prepared but **not executed**: no openEO job, 0 of 500 credits used. No credential
value was printed or committed; no second cell or national work was performed.

| Decision | Recorded position |
|---|---|
| **Selection** | S1 added `...20180131T174508...2827_COG` and `...20180224T174508...2264_COG` (both ascending R030 core look); S2 added `S2B...20180105...` (1.24 % cloud) and `S2A...20180130...` (10.54 % cloud), both L2A `N0500`/`R036`/`T32NMM` - the same revision as the existing primary, so no duplicate-revision arbitration. With the Task 20 looks (S1 2018-02-12, S2 2018-01-25) the cell reaches S1 3 acquisitions / 3 half-month bins and S2 3 / 2 - both over the frozen floor. Same-look January S1 reserves (01-07, 01-19), extra March passes and the R124 (different-look) 03-15/03-27 candidates were deliberately **not** acquired: support was already met and count minimisation keeps the acquisition bounded; the 2018-02-04 S2 reserve (27.25 % cloud) was left unacquired for the same reason. |
| **Acquisition** | Four sequential `acquire_cell` runs with explicit lock, ledger and cell guard: 40 objects, 222,123,219 bytes read (5.55 % of the 4 GB run budget) against HEAD-checked pinned sizes, AOI-window range reads only, tile-granular subsets retained, SHA-256 per record; ledger 184,082,475 -> 405,960,217 (+221,877,742, exactly the staged total). No whole-product ZIP, no national acquisition. |
| **Processing order** | `process_sigma0` first for each new look (original sigma-nought preserved with provenance before any RTC), then `process_rtc` with the Task 21 recipe unchanged (sarsen 0.9.6, frozen `RTC_PARAMETERS`, single thermal-noise subtraction, approved 2021 GLO-30 `N06E008` DEM for this cell only), then `process_stack`. The stack re-hashes the Task 20 sigma-nought outputs as an explicit preservation proof (`all_preserved: true`). |
| **MAX_PATH workaround** | The nested synthetic SAFE path is 263 characters on this host - over the Windows 260-character limit - so the two RTC runs executed from short working copies `data/rtcw/<label>` holding the same staged bytes and DEM. Inputs are still verified against the original acquisition-manifest records; the deviation is recorded in the report and manifests, not silent. A partial failed-attempt `rtc_safe` (KB-scale, pipeline-generated) remains in cell staging. |
| **Stack verification design** | All verification (staged inputs, processing outputs, RTC provenance chains, frozen-lattice checks, primary-date read-back) completes **before the first write**; the composite and support computation execute twice and must match element-wise (`determinism.identical: true`); QC counts exclude out-of-window records explicitly (60/60 verified, 0 excluded); a second real run left the aggregate ledger unchanged (delta 0) after `_write_raster` gained replace semantics (a replaced file returns its previous bytes first). |
| **G7 result** | `cell_ready_for_paired_route_comparison: true` using the unmodified `ObservationSupport`/`PixelFeatures`/`engineering_water_class` primitives (`MIN_ACQUISITIONS=3`, `MIN_BINS=2`, `MAX_BINS=8`): S2 3 acq/2 bins, S1 3 acq/3 bins; per pixel 251,275 in AOI - radar sufficient 100 %, optical sufficient 99.72 %, both 99.72 %; spatial coverage 1.000000 for any date and both sensors; 9 rasters on the frozen lattice; 0 exclusions; usable-observation floor report-only, not flagged. The frozen `FrozenScorer` itself was not executed (no model/calibration artefacts yet) - recorded as such. |
| **Paired comparison** | Specification only: pinned `WindowContract` digests (workload manifest, frozen recipe subset, `pilot/scoring.py`, `ENGINEERING_CONFIGURATION_SHA256`), the seven frozen G7 tolerances with exact formulas, credit discipline (500-credit hard aggregate, pre-submission estimate, stop conditions) and the phase split - class/mask/index/determinism/provenance now, change >=95 % only after `PILOT-OBU-2025-DRY` exists on both routes. Researcher permission for authenticated openEO access remains a precondition; nothing was submitted. |
| **Storage** | Cell 993,471,042 of 20,000,000,000 bytes retained (4.97 %); aggregate ledger 469,671,606 of 260,000,000,000 (0.18 %); free disk 133,998,415,872 bytes after the second gamma run (134,218,698,752 at report time). **No hard filesystem cap exists on this host** (unchanged); repo-side guards only, `hard_filesystem_cap_enforced: false`, single-job lock held for every run and released. |
| **Blockers** | A advances again: the observation stack for the first cell now meets G7 and the paired comparison is fully specified - still no executed openEO route, no LOK verification, no second cell. **B remains blocking** (no provider all-in cap, no hard filesystem control). C unchanged (offline comparator ready; live G7 measurement not performed). |
| **Next step** | Researcher permission for authenticated openEO access and any chargeable operation, then execute the paired comparison exactly as specified (phase 1), then classification, then the next of the 13 cells - change agreement waits for the 2025 OBU dry cell. |

Scope, AOIs, years, seasons, unified optical-SAR method, both LOK tiles, grid,
compositing, G7 tolerances, independent validation, P1-P9 and G1-G10 are
unchanged. No openEO job or credit was used; no second cell was started; no
national work was performed.

## Task 23 - paired-route comparison: controlled stop before submission (2026-12-17)

The researcher authorised the paired-route comparison for `PILOT-OBU-2018-DRY`
only. Starting state was verified (`f018031` = `origin/main`, clean tree), all
six frozen WindowContract digests were recomputed and matched the specification,
and openEO authentication succeeded non-interactively from the existing token
cache (backend: Copernicus Data Space Ecosystem openEO API 1.2.0, currency
credits; authenticated job list `count = 0`). Free read-only inspection confirmed
route feasibility (`sar_backscatter` exposes `gamma0-terrain` and an
`elevation_model` parameter; `load_stac` present; 147 processes). The run then
**stopped before submission** because no defensible cost estimate exists: the
backend's `GET /jobs/{id}/estimate` returns **501 FeatureUnsupported**, its 21
advertised endpoints contain **no billing/balance route**, the provider states
cost is "not trivial to determine without running the job", the documented
factors cover only fixed components (batch 2 credits, sync 7 credits), the 10 ha
example may never be extrapolated (R23), and CDSE's job-configuration docs
document no `budget`/credit ceiling. Independently, no provider-side control can
bound or reconcile spend against the 500-credit hard ceiling (blocker B). The
[report](task23_paired_route_comparison_controlled_stop.md) records the exact
method and results; the blocker register, enforcement-plan ledger and this log
carry the same evidence. **0 jobs created or submitted, 0 sync requests, 0 of 500
credits consumed**; no credential value was printed or committed.

| Decision | Recorded position |
|---|---|
| **Stop** | Two recorded stop conditions fired before any submission: (1) credit estimation unavailable/ambiguous/without a defensible upper bound - estimate endpoint 501, no billing route, fixed-only documented factors, forbidden area extrapolation, no `budget` parameter in CDSE docs; (2) no reliable way to prevent/detect budget overrun before further jobs - no provider-enforced allowance, no enforceable per-job maximum, no API-readable balance, local ledger application-level only. Gate checklist §2 ("Unknown bounds or credit balance block job submission") and enforcement plan §1 ("Before any submission") both require exactly this stop. |
| **Estimate / prior / remaining** | Estimate: **not available** (no defensible per-job or total bound; workload ≥1 and plausibly ≥2 billable runs under the determinism row). Prior consumption: **0 credits** (live job list `count = 0`, corroborated by Tasks 20-22 and the approval register). Remaining: **500 of 500** by project accounting; provider-side balance **unread** (no API endpoint; web portal only) - recorded as unknown, never as zero. |
| **Authentication** | Non-interactive OIDC refresh from the cached token (device-code fallback bounded to 5 s), `GET /me` 200, backend identity recorded. No token, password or refresh-token value printed, logged or committed. |
| **Feasibility evidence (free)** | `GET /processes` only: `gamma0-terrain` coefficient + `elevation_model` (DEM identity controllable), `load_stac` for pinned revisions, no built-in `ndwi`/`mndwi` (indices would be arithmetic nodes - graph construction, not a methodology change). No graph was posted; precondition §7.5 graph/options checksum remains for a future authorised execution task. |
| **G7 status** | All seven rows reported with status: rows 1-4, 6-7 **not evaluated** (no openEO payload, no pair); row 6 local determinism already evidenced in Task 22; row 7 local provenance 60/60 but pair-level 100 % not met; row 5 **deferred** to phase 2 (`PILOT-OBU-2025-DRY` does not exist) - nothing fabricated, no threshold changed. |
| **Blockers** | **B now has live backend evidence** (501 estimate, no billing endpoint, no documented budget ceiling) and stays blocking; A still has no executed openEO route - permission was granted for this task but the credit controls stopped it first. C unchanged. |
| **Next step** | Researcher-controlled gate unchanged: B's closure evidence (provider-documented non-overrunning ≤500 allowance or enforceable all-in per-job maxima covering failures/retries/cancel tails, plus a posted-charge reconciliation path) and a defensible cost estimate, before the paired comparison for `PILOT-OBU-2018-DRY` can be executed. |

## Task 24 - scientific classification stage: legend, features and the pre-fit refusal (2026-12-19)

The classification stage ran on `PILOT-OBU-2018-DRY` only, reusing the Task 22
observation stack and staged DEM with no acquisition, no reprocessing and no
openEO job (the paired-route comparison stays abandoned). Starting state was
verified (`f13ec6a` = `origin/main`, clean tree). The stage implements the
frozen six-class legend with the separate water-permanence attribute and the
coastal/saline exclusion, a hash-verified 14-feature pipeline on the frozen
20 m EPSG:6933 lattice with eight explicitly recorded missing features, the
`reference_samples_v1` schema with independence rules and a blocked,
buffered spatial partition, the pre-fit adequacy decision, the documented
Random Forest configuration, tested accuracy metrics and publication map
rendering ([methodology](classification_methodology.md),
[report](task24_freshwater_classification_pilot.md)).

The pre-fit decision was taken **before any fit** and **refused** it, for two
recorded evidence gaps: (1) no independent reference samples exist anywhere in
the repository (the external point/polygon assets remain approved comparison
layers only; nothing fabricated, no model output used as a label); (2) no
legend class is supported at pixel level from a single dry-season window -
`DRY_WINDOW_PIXEL_LEVEL_SUPPORTED` is empty. The refusal is persisted in
`pilot_classification_decision.json` before anything is fitted; the class
raster, probability raster, class statistics, accuracy report and map are
listed as withheld and were not written.

| Decision | Recorded position |
|---|---|
| **Fit or no fit** | **No fit.** `fit_permitted: false` with both reasons recorded verbatim in the decision file and the stage manifest. The fit branch exists and is tested on synthetic fixtures, but was not run on real data; no accuracy value, class area table or map exists and none may be implied. |
| **Legend** | Six classes (1 river/stream, 2 natural lakes/ponds, 3 reservoirs/impoundments, 4 freshwater marshes, 5 freshwater swamps/vegetated wetlands, 6 seasonally inundated floodplains) frozen with four evidence dimensions each; permanence 1-4 kept as a separate attribute (dry window alone always `INSUFFICIENT`); coastal/saline excluded per the approved protocol; insufficient evidence yields withheld code 0, never a guess. |
| **Features** | 14 columns (six reflectance, three indices, VV/VH dB, elevation, slope, channel proximity) built only from inputs re-hashed against the stack manifest and checked against the frozen grid; support counts and quality bands excluded as predictors by the frozen rule; eight missing features recorded with the evidence each needs - nothing substituted or imputed. |
| **Reference samples** | Absent, therefore schema + requirements delivered (`reference_samples_v1`, >= 30 train / >= 15 validation per claimed class, spatially balanced probability sampling, no pixel splits, no model-derived labels) plus a contiguous block-band hold-out with a one-block buffer (seed 20180331) that refuses leaking or unscoreable splits. |
| **Intermediate product** | Observed dry-window surface state (frozen Sentinel-1 engineering class) with area statistics: 18,643 px observed open water (7.4572 km2, 7.42 %), 232,632 px observed no open water (93.0528 km2, 92.58 %), 0 unsupported, over 251,275 AOI pixels (100.51 km2). Labelled an observation layer everywhere; never a classification. |
| **Storage** | Stage outputs charged to the per-cell guard and aggregate ledger under the single-job lock with replace semantics (re-run ledger delta 0, tested): aggregate 480,352,344 of 260,000,000,000 bytes (0.18 %), cell 112,706,505 of 20,000,000,000 bytes (0.56 %). |
| **Tests** | 319 tests OK (4 matplotlib skips, additionally run green under the project venv); 60 new tests covering class codes, nodata, grid alignment, raster validity, reproducibility, area arithmetic, schema/partition/evaluation/adequacy/model refusals and both runner branches. |
| **Blockers** | A, B, C unchanged and untouched (0 openEO jobs, 0 credits). New classification-stage gap recorded for the researcher: independent reference samples and a wet-season window are both required before any supervised pilot fit. |
| **Next step** | Researcher decides on the reference-interpretation campaign and the wet-season window for the cell, or on a narrower second-tier claim the dry window can support. No national expansion; no further classification work in this task. |

## Task 25 - OBU wet-season preparation, manual-download register and reference workflow (2026-12-19)

Task 25 prepared the missing wet-season observations for `PILOT-OBU-2018-WET`
(approved window 2018-07-01..2018-10-31) and the independent reference-sample
collection workflow, **stopping after preparation**: nothing was downloaded,
no imagery was processed and no classifier was fitted or rasterised. Starting
state was verified (`f5ad3e0` = `origin/main`, clean tree) and the Task 24
dry-season outputs were re-hash-verified untouched (12/12 stack outputs match).
All 46 wet candidates came from the existing Task 19 CDSE STAC records and
were re-confirmed by an anonymous STAC query on 2026-12-19 (identical ID sets);
nothing was assumed available - the local verification reports
`downloaded_and_verified = 0` ([report](task25_obu_wet_season_data_preparation.md),
[inventory](../datasets/task25_PILOT-OBU-2018-WET_candidate_inventory.json)).

| Decision | Recorded position |
|---|---|
| **Required wet products** | **Exactly 11** from the frozen Task 19 shortlist: 10 Sentinel-1 core-look datatakes (ascending R030, full AOI coverage, 2018-07-06 to 2018-10-22, anchor 2018-09-04) and 1 Sentinel-2 fallback scene (`S2A_MSIL2A_20181027T094101_N0500_R036_T32NMM_20230705T032459`, 57.97 % cloud - fails the <= 40 % planning limit, registered as evidence-only, never as compliant). No other candidate is registered; the other 35 stay inventory reserves. |
| **Download route** | **Manual by the researcher.** The deterministic register ([manual-download register](../datasets/task25_PILOT-OBU-2018-WET_manual_download_register.md)) gives per product the identifier, official links (STAC item, OData Name lookup, Data Space Explorer), required assets with pinned sizes (9 S1 / 11 S2; 13,058,298,120 bytes total), destination `data/downloads/PILOT-OBU-2018-WET/<item_id>/`, metadata and checksums to capture, and post-download verification steps. `pilot/acquisition/manual_ingest.py` contains no network code path and downloads nothing automatically. |
| **Local ingestion** | `manual_ingest` detects local downloads (reporting missing products and strays), verifies identity (S2 `PRODUCT_URI`/`TILE_ID`, S1 sensing stamp/orbit), completeness and pinned sizes, records SHA-256 per required file in `task25_PILOT-OBU-2018-WET_ingestion_verification.json`, rejects any mismatch, and stages **only the approved OBU AOI** through the frozen `_acquire_metadata`/`_acquire_jp2`/`_acquire_tiff` builders over a local range client. Per-product manifests match `acquire_cell`'s shape (`route = manual_download`, `values_recorded = false`) so `process_cell`/`process_stack` can consume them unchanged; the single-job lock, aggregate ledger, 20 GB cell guard and a re-stage refusal apply; full scenes can never be staged. |
| **Reference workflow** | Schema `reference_register_v1` extends frozen `reference_samples_v1` additively with `evidence_date`, `uncertainty`, `inclusion_decision`, `inclusion_reason` and `partition`. Validation adds date consistency, vocabulary, exclusion-reason, withheld-class, model-interpreter and workflow-evidence checks; partitioning delegates to the frozen contiguous-block `spatial_partition` (buffered hold-out, never per-pixel); `register_summary` measures counts against >= 30 train / >= 15 validation per claimed class. Evidence-source licensing/temporal limitations and permanence-versus-type guidance are documented; the template is header-only - **zero fabricated samples**. |
| **Readiness** | `fit_permitted = false` ([assessment](task25_classification_readiness_assessment.md), [JSON](../datasets/task25_PILOT-OBU-2018-WET_classification_readiness.json)). Dry window complete but wet window 0/11 verified; no class is claimable; reference minimums unmet for all six classes; permanence stays `INSUFFICIENT` without >= 2 seasons; class 6 unobservable without wet observations; classes 2/3 need structure evidence, class 5 is outside C-band capability (R9), class 1 needs network context, class 4 is mixed-pixel limited; optical cloud shortfall (0 scenes <= 40 %, lowest 57.97 %) recorded. No classifier fitted, no classification raster produced. |
| **Scope** | OBU pilot only; no automatic download; no authenticated provider call; no openEO job (0 credits); no national/LOK/NGU acquisition; no AOI, window, grid, legend or recipe change; Task 24 outputs untouched. |
| **Tests** | 411 tests OK (4 matplotlib skips) under the system Python 3.12 - 319 pre-Task-25 + 24 inventory + 68 new (26 ingestion, 27 reference register, 15 readiness). The project venv (3.10) lacks `sarsen`/`xarray-sentinel`, so the pre-existing RTC engine-version test fails there only (environment, not code). Secret scan clean; no data or credentials committed. |
| **Next step** | Researcher downloads the 11 registered products manually into `data/downloads/PILOT-OBU-2018-WET/`, runs `python -m pilot.acquisition.manual_ingest --verify` then `--stage`, and (separately) starts the independent reference-sample campaign with the workflow document and template. Wet processing and any classification fit are later authorised tasks; the pre-fit refusal stands until the wet window is verified and reference minimums are met. |

## Task 26 - First freshwater research maps and wet-season processing workflow (2026-12-21)

Task 26 produced the first publication-quality freshwater research maps from the verified
`PILOT-OBU-2018-DRY` outputs and prepared the executable processing workflow for
`PILOT-OBU-2018-WET`, **without acquiring, reprocessing or classifying anything**. Starting
state was verified (`12a64f0` = `origin/main`); all inputs were re-verified against the
Task 22 and Task 24 manifests (45/45 checks: hashes, raster identity, frozen grid,
statistics vs the Task 24 CSV) ([report](task26_freshwater_research_maps.md),
[manifest](../../outputs/maps/PILOT-OBU-2018-DRY/map_products_manifest.json),
[wet plan](../datasets/task26_PILOT-OBU-2018-WET_wet_workflow_plan.json)).

| Decision | Recorded position |
|---|---|
| **Map products** | Three sheets under `outputs/maps/PILOT-OBU-2018-DRY/`, each as 300 dpi PNG + PDF: **Map A** observed 2018 dry-season surface-water distribution (OBU), **Map B** observed surface water + six-panel supported-feature overview (observed state, MNDWI, NDVI, VV_dB, elevation, optical acquisition support), **Map C** Nigeria / Cross River State / Africa study-area location reference. New `pilot/cartography/` package (`inputs`, `common`, `observed`, `overview`, `location`, `run`); the Task 24 six-class map writer was not used. |
| **Map A content** | Observed-state layer only: 18,643 px observed open water = 7.4572 km2 (7.42 %), 232,632 px observed no open water = 93.0528 km2 (92.58 %), 0 unsupported and 0 outside-AOI pixels over 251,275 px = 100.51 km2. Legend codes 0/1/2/255 match the raster codes, colours and counts exactly; codes with zero pixels say so. Labelled observed dry-season surface water, **not a six-class classification**. |
| **Map B content** | Existing Task 22/24 observed or computed layers shown as context only, values identical to sources (`map_B_feature_overview_20m.tif` 6 float32 bands). 2nd-98th percentile clipped stretches for MNDWI (-0.46..0.05), NDVI (-0.01..0.51), VV_dB (-22.47..-5.15 dB), full min-max for elevation (34.30..136.39 m); optical support 1/2/3 acquisitions = 40 / 651 / 250,584 px retained and shown. **Not a validated classification**; the 14-band feature stack is not presented as one. |
| **Map C content** | Location reference only: `surface_water_data_shown = false`, no observed-state or classification data. Base geometry pinned Natural Earth v5.1.2 (public domain): 6 extracts with raw-download SHA-256 and extract rules in `pilot/cartography/assets/natural_earth/PROVENANCE.json`. |
| **GIS companions** | `observed_dry_surface_water_20m.tif` (Task 24 pixels unchanged, legend palette and provenance tags added), `map_B_feature_overview_20m.tif`, `PILOT-OBU-2018-DRY_aoi_boundary.geojson` (approved WGS 84 bounds), `observed_dry_surface_water_area_statistics.csv` (4 rows, equals Task 24 CSV and recomputed values), `map_B_feature_summary_statistics.csv`, `map_products_manifest.json`. All outputs carry title, legend, north arrow, scale bar, WGS 84 graticule, data period, 20 m grid statement, sources, notes and limitations in one consistent style. |
| **Map verification** | 45/45 input checks and **19/19 post-write checks pass** (`all_checks_passed = true`). A rebuild into a temporary directory reproduces rasters, GeoJSON, CSVs and PNGs byte-for-byte (PDFs embed a creation timestamp). Outputs under `outputs/` are committed and not charged to the data ledger (ledger unchanged at 480,352,344 bytes). |
| **Wet-season workflow** | `pilot/processing/wet_workflow.py` (offline, no `sarsen` import at module load) prepares **24 steps** from the Task 25 register: verify, stage (AOI-clipped subsets only, per-product resume), build the combined primary-pair manifest (S2 fallback `S2_20181027` + anchor S1 `S1_20180904`), `process_cell`, anchor RTC, then for each of the 9 other S1 looks chronologically `process_sigma0` and `process_rtc`, then `process_stack`. Same frozen functions, grid, windows and manifest conventions as the dry cell. |
| **DEM and storage controls** | No new DEM is acquired: each RTC step copies the verified dry-season GLO-30 directory unchanged into `data/rtcw/<label>/dem/`; a missing dry DEM stops RTC before `process_rtc`. Staging forwards the ledger, single-job lock and re-stage guard. Plan published deterministically at `docs/datasets/task26_PILOT-OBU-2018-WET_wet_workflow_plan.json`. |
| **Stop point and refusal** | The workflow stops at the verified wet-season observation stack; **no classification step exists** (Task 24 supervised fit refused; `features.py` still targets the dry stack, so any wet fit is a separate authorised task). Current state 0/11 verified, 0/11 staged, 0/24 steps; `--run` refuses with exit code 2 naming `0/11` and writes nothing. No openEO job (0 credits), no acquisition, no billing investigation. |
| **Tests** | 448 tests OK (5 skipped) under system Python 3.12 - 411 pre-Task-26 + 37 new (19 wet workflow, 18 map products). Under the project venv: 37 new tests OK including the map render/rebuild witness; the pre-existing RTC engine-version pin test still fails there only because `sarsen`/`xarray-sentinel` are absent. |
| **Blockers** | Unchanged: wet-season downloads (0/11 verified) and independent reference samples (0 rows) remain the two gaps before any supervised fit. New non-blocking note: PDF outputs embed a build timestamp, so only their structure (not bytes) is reproducible. |
| **Next step** | Researcher manually downloads the 11 registered wet products and runs `python -m pilot.processing.wet_workflow --run` (or `manual_ingest --verify`/`--stage`), and starts the independent reference-sample campaign. Wet processing then runs to the verified stack; any classification fit remains a later authorised task. |

## Task 27 - Direct CDSE openEO wet-season processing workflow (2026-12-22)

Task 27 implemented the direct CDSE openEO route for `PILOT-OBU-2018-WET` as an
alternative to the Task 25/26 manual 13 GB download: process the same 11 frozen products
remotely and export only AOI-clipped derived GeoTIFFs on the frozen 20 m EPSG:6933 lattice.
Starting state was verified (`7498713` = `origin/main`); the Task 22 dry outputs (12/12) and
the full 143-file baseline were byte-identical afterwards. The workflow was implemented,
tested offline with a stub adapter and preflighted read-only against CDSE; **no billable
remote job was submitted** (backend `GET /jobs` total 0, active 0; 0 credits). It does not
revive the abandoned Task 23 paired-route comparison and performs no billing investigation
or cost estimation ([report](task27_openeo_wet_workflow.md),
[plan](../datasets/task27_PILOT-OBU-2018-WET_openeo_plan.json),
[preflight](../datasets/task27_PILOT-OBU-2018-WET_openeo_preflight.json)).

| Decision | Recorded position |
|---|---|
| **Route and scope** | New `pilot/processing/openeo_wet_workflow.py` with `--plan`, `--status`, `--preflight [--remote]`, `--run [--approve-remote]`. Five steps: `preflight`, `s2_fallback`, `s1_stack`, `validate_exports`, `assemble`. Two sequential remote batch jobs, at most one active at a time; only AOI-clipped derived GeoTIFFs leave the backend; no full Sentinel scene is downloaded. Task 26 local workflow left intact. |
| **Products and graphs** | The 11 Task 25 products are pinned in the module (10 S1A ascending R030 looks 2018-07-06..2018-10-22, anchor `S1_20180904`; S2A fallback 2018-10-27 descending R036 tile T32NMM, 57.97 % cloud). `verify_register_products` refuses any substitution or drift before graph construction. `s2_fallback` graph SHA-256 `b3d22b2bb832a2765c4d54605bfd28f0f31d6c7283beef6b0af9fbe7744c05c9` (8 AOI-clipped bands: six reflectance, SCL nearest, accepted-SCL valid fraction averaged); `s1_stack` graph SHA-256 `da5279110b5fc460650d3a8f70a901d3c9d5c2b98bc8347b25f3ede7c55ab8cc` (`sar_backscatter` gamma0-terrain/COPERNICUS_30/noise_removal, bilinear 20 m, exact clip, one 2-band file per date). Frozen grid, AOI bounds, window, quality masks and feature definitions unchanged. |
| **Approval gate** | `--run` without `--approve-remote` exits 2 with a `REFUSED:` message naming exactly `POST /jobs`, `POST /jobs/{job_id}/results`, `GET /jobs/{job_id}/results`, before any network call, state write, lock or output. Verified on the real repository with zero side effects. |
| **Resumable state and controls** | `data/openeo/PILOT-OBU-2018-WET/state.json` records step status, attempts, job id/marker `task27:<cell>:<step>:<sha16>`, accepted export and history; per-step logs under `logs/<step>_attempt_<n>.log`. One active job enforced by state, `SingleJobLock` and remote `GET /jobs`. A saved job is re-verified by its description marker and adopted on resume without duplicate creation; pending jobs raise `JobPendingError` (exit 3) with state saved; created-but-not-started jobs are started without re-creating; errors are retried up to `--max-attempts` (default 2); rejected exports are quarantined as `attempt_<n>_rejected` and never assembled. Adapter errors are sanitized; no credential values printed. |
| **Export validation and assembly** | Each download is validated before acceptance (file count, exact 437x575 EPSG:6933 grid, transform, bands/dtypes, value ranges, pinned dates, STAC asset size/checksum); `validate_exports` re-validates and re-hashes both accepted directories. `assemble` applies the frozen SCL/joint-support rule, NDWI/MNDWI/NDVI, radar linear-then-dB, half-month compositing, G7 support and unfitted engineering class, and writes the same frozen-layout 38 rasters under `data/processed/PILOT-OBU-2018-WET/` plus `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_stack.json` through the cell guard and aggregate ledger. Manifest mirrors the dry schema and adds per-date openEO job id/graph SHA-256 provenance. `verify_feature_compatibility()` checks the wet stack against `features._stack_grid`/`_verify_grid`/`_read_stack_outputs` without changing the dry-pinned `_FEATURE_BANDS`; `build_feature_frame` is not called. |
| **Preflight evidence** | Offline 9/9 gates pass. Read-only remote preflight (project venv, cached OIDC) **16/16 gates pass**: authenticated `GET /me`; backend jobs total 0, active 0; both collections present with required bands; 147 processes with all 14 required ids; GTiff supported; both graphs valid via non-submitting `POST /validation`; all 11 STAC items verified. No job was created; no `data/openeo/`, lock or wet processed directory exists in the real repository. |
| **Backend differences and non-claims** | Recorded in the plan, preflight and manifest limitations: single accepted-SCL valid fraction replicated across bands (no per-band DN != 0 mask), backend resampling and S2 scaling, backend `sar_backscatter` with `COPERNICUS_30` not byte-identical to local `sarsen`/GLO-30 RTC, and lattice alignment unverified until a real export is validated. S2 usable-observation floor unmet (1 acquisition / 1 bin, 57.97 % cloud) and report-only; engineering class is an unfitted diagnostic; six-class legend unchanged; observed water is not a validated ecosystem classification; no labels/accuracy fabricated; Dynamic World not used as ground truth; GLO-30 deviation restricted to OBU; no wet classification. |
| **Tests** | 33 new tests in `tests/test_openeo_wet_workflow.py` OK under system Python 3.12; full suite **481 tests OK, 5 skipped** (448 pre-Task-27 + 33 new). Project venv targeted tests **70 OK** (`test_openeo_wet_workflow` 33 + `test_wet_workflow` 19 + `test_map_products` 18). Dry outputs 12/12 and baseline 143/143 unchanged; ledger 480,352,344 bytes unchanged; secret scan clean; docs LF. |
| **Blockers** | **Wet processing not executed:** billable `POST /jobs`, `POST /jobs/{job_id}/results` and `GET /jobs/{job_id}/results` for `s2_fallback` and `s1_stack` require explicit researcher approval; no wet stack or `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_stack.json` exists. Reference samples remain 0 rows; classification fit remains refused; S2 optical floor remains unmet (report-only). |
| **Next step** | Researcher chooses the route: approve `..\.venv\Scripts\python.exe -m pilot.processing.openeo_wet_workflow --run --approve-remote` for the direct openEO run (resumable, AOI-clipped derived exports only), or keep the Task 26 manual-download workflow. After a verified wet stack exists, re-run readiness separately; any wet-season classification fit is a later authorised task. |

## Task 28 - Executed CDSE openEO wet-season run stopped on export validation (2026-12-23)

Task 28 executed the researcher-approved command `..\.venv\Scripts\python.exe -m
pilot.processing.openeo_wet_workflow --run --approve-remote` verbatim against CDSE and
stopped it through the frozen export-validation contract. Starting state was verified
(`452dbe5` = `origin/main`, clean tree, 16/16 preflight gates, backend total 0/active 0).
Two sequential Sentinel-2 fallback jobs reached `finished` and both exports were
downloaded, but **both were rejected**; the Sentinel-1 stack job was never created.
**0 of 38 rasters, no wet observation stack, no stack manifest.** Task 27's predicted
lattice-alignment risk (limitation 5) materialised exactly as written
([report](task28_wet_season_execution_stop.md)).

| Decision | Recorded position |
|---|---|
| **Execution** | Approved command run exactly as written, unmodified. Preflight 9/9 offline gates. Job attempt 1 `j-26122306273047e48d56bcd259ee186e` (created 06:27:30Z, finished 06:28:59Z) and attempt 2 `j-26122306290040b4b1c2bb9a7aefb70f` (created 06:29:00Z, finished 06:30:51Z), same graph SHA-256 `b3d22b2bb832a276`. Six billable operations (2x `POST /jobs`, 2x `POST /jobs/{id}/results`, 2x `GET /jobs/{id}/results`); after the run backend total 2, active 0, no duplicates. |
| **Exact failure** | `ExportValidationError: s2_fallback: export rejected after 2 attempt(s): S2 export openEO_2018-10-27Z.tif: shape (576, 438) != frozen (575, 437); transform [20, 0, 799345.3857125767, 0, -20, 779994.5040824267] != frozen [20, 0, 799360, 0, -20, 779980]` - origin off the frozen lattice by dx 14.6143 m (0.7307 px), dy 14.5041 m (0.7252 px); 1 extra column, 1 extra row. CRS EPSG:6933, 20 m, NaN nodata, 8 band names, SCL codes {2..10}, valid_fraction [0,1] all passed. |
| **Root cause** | Backend log shows `resample_spatial(..., 20, 6933, average, upper-left)` anchored to the reprojected native MGRS extent `Extent(799365.3857, 767174.5041, 809605.3857, 779974.5041)` (4x5 tiles); the frozen origin (799360, 779980) is not a grid line of that reprojection, and openEO exposes no parameter to pin an arbitrary origin, so `filter_bbox` to the frozen extent must extend one pixel west/north. Deterministic: both attempts produced byte-identical exports (3,206,963 bytes, SHA-256 `8800b838bec790fc601d27b2246975cee3f5bc1c79b660b44a7fc16e4be89632`). |
| **Second latent violation** | Reflectance bands carry unscaled L2A DN (min 87, max 10800) instead of physical `[-0.5, 2.0]`; the value-range check would reject a grid-aligned export next (scaling not applied by the backend collection). Both blockers are deterministic. |
| **No workaround applied** | Nothing reprojected, resampled, substituted or accepted; product identities, parameters, windows, AOI and output grid untouched; both exports quarantined as `attempt_1_rejected`/`attempt_2_rejected` under gitignored `data/openeo/`. Resume re-checked: re-running raises `RemoteJobFailed: ... exhausted 2 attempt(s)` after a read-only `GET /jobs` - still 2 jobs, 0 active, no third job. |
| **Downstream state** | `s1_stack` 0 attempts (no S1 job exists at the backend), `validate_exports`/`assemble` pending; `data/processed/PILOT-OBU-2018-WET/` and the stack manifest absent; 0/38 rasters; no feature-compatibility check possible; no classifier fitted; no wet classification or accuracy claim of any kind. |
| **Integrity and safety** | Dry outputs unchanged (143/143 baseline files, 12/12 Task 22 stack outputs); ledger unchanged 480,352,344 bytes; no lock left; full suite **481 OK / 5 skipped** (baseline); `data/` and `.env` gitignored and unstaged; no credentials printed (note: `job-results.json` contains short-lived pre-signed S3 URLs with an `X-Amz-Security-Token` JWT - stays inside gitignored `data/`, must not be copied into tracked files). |
| **Limitations preserved** | S2 fallback remains 57.97 % cloudy with 1 acquisition / 1 bin against the G7 floor (report-only); S1 backend `sar_backscatter` differences unexercised; single accepted-SCL fraction; six-class legend unchanged; observed water is not a validated freshwater ecosystem classification; permanence still needs >= 2 distinct seasons. |
| **Next step** | Researcher decision required - Task 28 may not change the graph or contract: (1) pin the frozen lattice inside the openEO graph (changes graph SHA-256), (2) add an explicit documented local regrid + L2A scaling step (changes the export contract), or (3) fall back to the Task 26 manual-download route (13 GB). Do not re-run the current command: attempt budget exhausted, byte-identical result guaranteed. Any classification work stays blocked until an accepted wet stack exists and readiness is re-run. |

## Task 29 - Repair the two CDSE openEO export failures, validation only (2026-12-23)

Task 29 implemented the direct remote-processing remedy chosen after Task 28: fix the two
confirmed export failures inside the Sentinel-2 fallback graph, without downloading the
13 GB manual route and **without any remote job**. Starting state `525bb32` = `origin/main`,
clean tree, state `s2_fallback failed / attempts 2 / active_job null`, backend jobs total 2
active 0, dry outputs 143/143 baseline and 12/12 Task 22 outputs unchanged, ledger
480,352,344 bytes. **No POST /jobs, no POST /jobs/{job_id}/results, no result download,
no POST /result; 0 new jobs; 0/38 wet rasters still.**

| Decision | Recorded position |
|---|---|
| **Grid diagnosis** | Task 28 backend log: every S2 load lays the cube out with `upperLeft = (799365.3857125767, 779974.5040824267)` = the reprojected WGS84 AOI NW corner; `resample_spatial(6933, 20, align=upper-left)` preserves that origin, so `filter_bbox` to the frozen extent snaps outward: col `floor((799360 - 799365.3857)/20) = -1` .. `ceil((808100 - 799365.3857)/20) = 437`, row `floor((779974.5041 - 779980)/20) = -1` .. `ceil((779974.5041 - 768480)/20) = 575` -> 438x576 at `(799345.3857125767, 779994.5040824267)`, reproducing both rejected exports exactly. |
| **Grid fix** | Explicit target extent + CRS before resampling: all four S2 `load_collection` nodes now request the frozen extent `{west 799360.0, south 768480.0, east 808100.0, north 779980.0, crs 6933}` (the layout anchor becomes exactly `(799360.0, 779980.0)` by identity reprojection); `resample_spatial(projection 6933, resolution 20, average/near, align upper-left)` and the exact `filter_bbox` are kept. At that anchor the frozen bounds map to col 0..437 and row 0..575 -> 437x575, transform `(20, 0, 799360, 0, -20, 779980)`, EPSG:6933. No `strict_cropping` or other undocumented parameter. Pinned collection, item, temporal extent, band lists and properties unchanged; S1 keeps its WGS84 load extent (out of scope, graph SHA unchanged `da5279110b5fc460650d3a8f70a901d3c9d5c2b98bc8347b25f3ede7c55ab8cc`). |
| **Scaling diagnosis** | Pinned product `MTD_MSIL2A.xml` (54,944 B, SHA-256 `c78fdd25860ac2d70becaf0aee3f2c1f7a188ab50f8f136050e8961699a28a1b`): `PROCESSING_BASELINE = 05.00`, `BOA_QUANTIFICATION_VALUE = 10000`, `BOA_ADD_OFFSET = -1000` for band_id 0..12 -> `rho = (DN - 1000) / 10000`. The STAC `raster:bands` summary (scale 0.0001, offset 0) disagrees and is not used; blind divide-by-10000 would shift every value by +0.1 (10800 -> 1.08 instead of 0.98; 247 -> 0.0247 instead of -0.0753). |
| **Scaling fix** | Constants `S2_MTD_SHA256`, `S2_BOA_QUANTIFICATION_VALUE = 10000.0`, `S2_BOA_ADD_OFFSET = -1000.0` pinned with MTD provenance. One new `apply` node `s2_reflectance_scaled` over `merge_reflectance` (between `merge_reflectance` and `merge_with_scl`) whose callback is `offset1: add(x=from_parameter, y=-1000.0)` -> `scale1: divide(x=offset1, y=10000.0)`. Six reflectance bands only; SCL (nearest, unscaled, merged after scaling) and valid_fraction (average, unchanged callback) bypass it. `GRAPH_PROCESS_IDS` += `add`, `divide`. |
| **Validator finding and formulation choice** | The first formulation with top-level `add`/`divide` cube nodes (20 nodes, SHA `b08ae30cec406d57169049510dbd81a270fbb01636b3f95963a48e2e7b872ba8`) was rejected by the CDSE non-submitting `POST /validation` dry run: `Unexpected error during 'add' (node id 's2_reflectance_offset'): Exception('Datatype unknown.')`. Six formulations were probed via `POST /validation` only (no job, no state write): top-level add/divide after merge or on loads = invalid; `apply(add->divide)` after merge (19 nodes) or on loads (20 nodes) = valid; `linear_scale_range(0, 65535, -0.1, 6.4535)` after merge or on loads = valid. Chosen: `apply` callback after `merge_reflectance` - keeps the literal MTD formula with both named constants, one node, and the per-pixel path already proven in production by the validity mask. |
| **Audit and validation** | `graph_audit.load_spatial_pinned` per step (S2 frozen EPSG:6933 extent, S1 WGS84); new `s2_reflectance_scaling` (single apply over merge_reflectance, exactly one add with `S2_BOA_ADD_OFFSET` and one divide with `S2_BOA_QUANTIFICATION_VALUE`, result on divide, **no top-level arithmetic node**, merge_with_scl.cube1 from the scaled node), `s2_validity_mask_categorical`, updated `s2_valid_fraction_apply` (2 applies) and `s2_scl_unscaled`. `validate_s2_export` keeps `[-0.5, 2.0]` (raw DN rejected) and adds the metadata-derived offset-corrected envelope `[-0.15, 1.05]` (scene DN 87..10800 -> `[-0.0913, 0.98]`; divide-only max 1.08 and sign-flipped max 1.18 rejected) and records `reflectance_min/max` and `reflectance_scaling` provenance. Limitations updated: scaling is explicit in-graph; exact lattice alignment unverified until an approved job runs. |
| **Graphs and manifests** | S2 graph SHA-256 `5112f2eb7aa933e7880b9f99ebef6fd147ebfe17ddd1c915dcbf715d1bbf85bd` (19 nodes; was `b3d22b2bb832a2765c4d54605bfd28f0f31d6c7283beef6b0af9fbe7744c05c9`, 18 nodes); S1 `da5279110b5fc460650d3a8f70a901d3c9d5c2b98bc8347b25f3ede7c55ab8cc` unchanged. Plan `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_plan.json` and preflight `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_preflight.json` regenerated with the revised graph, extent and SHA. |
| **Read-only evidence** | Non-submitting `POST /validation`: both graphs valid, 0 errors (`submitting=false`, `creates_job=false`, 2 calls). Read-only remote preflight `--preflight --remote`: **16/16 gates** (9 offline + 7 remote), `all_passed=true`, `jobs_created=0`, `submission_performed=false`, 147 processes incl. `add`/`divide`, GTiff supported, 11 STAC items verified. `GET /jobs` before and after identical: total 2, active 0, both finished, both old graph `b3d22b2bb832` - **zero new remote jobs**. |
| **Attempt history preserved** | State unchanged (`s2_fallback failed attempts 2`, `active_job null`, `updated_at_utc 2026-12-23T06:37:34Z`); both rejected exports stay quarantined as `attempt_{1,2}_rejected`; counter not reset; no third job created; no export accepted. Because the budget is exhausted, a plain re-run raises `RemoteJobFailed: ... exhausted 2 attempt(s)`; the next approved command must pass `--max-attempts 3`. |
| **Tests and integrity** | 7 new tests in `tests/test_openeo_wet_workflow.py` (module total **40 OK**; venv targeted module 40 OK); full suite **488 OK / 5 skipped** (481 baseline + 7 new); dry outputs **143/143** baseline files and **12/12** Task 22 outputs unchanged; ledger 480,352,344 bytes unchanged; no lock; secret scan of 213 tracked files clean (no `.env` value; only pre-existing benign mentions in Task 28 docs note and dummy test fixtures); `data/` and `.env` ignored. |
| **Honest status** | Scaling is fixed in graph + code + validation but not observed on a real export; grid alignment is engineered from the log-proven anchor rule and validated structurally and by the CDSE dry run, but **unverified empirically because no job may be submitted**. Both remain subject to `validate_s2_export`, which rejects any mismatch and assembles nothing. |
| **Next step** | Researcher decides whether to approve the third attempt: `..\.venv\Scripts\python.exe -m pilot.processing.openeo_wet_workflow --run --approve-remote --max-attempts 3` (re-validates, creates one S2 job with graph `5112f2eb7aa933e7`, downloads and validates, then the S1 stack, then validate_exports and assemble). Remaining open items unchanged: reference samples 0 rows, wet classification blocked until an accepted wet stack exists, S2 optical floor report-only. |

## Task 30 - Execute corrected CDSE openEO wet-season processing: S2 accepted on the frozen grid, S1 stopped (2026-12-25)

Executed the researcher-authorised command exactly once from HEAD `92f7a3f` (= `origin/main`, clean tree): `..\.venv\Scripts\python.exe -m pilot.processing.openeo_wet_workflow --run --approve-remote --max-attempts 3`. Outcome: **STOPPED at `s1_stack`** - **Sentinel-2 gate PASSED** (first empirical confirmation of both Task 29 fixes), **Sentinel-1 gate FAILED** on the frozen-grid transform. **0 of 38 wet rasters assembled; no wet stack, no stack manifest.** No code, graph, product identity, date, AOI, grid or processing parameter changed.

| Decision | Recorded position |
|---|---|
| **Preconditions** | HEAD `92f7a3f3a5b91edd16c1e9e4ac81acc0c3b9621a` = `origin/main`, clean tree; approved graph hashes confirmed (`build_s2_graph` = `5112f2eb7aa933e7880b9f99ebef6fd147ebfe17ddd1c915dcbf715d1bbf85bd`, 19 nodes; `build_s1_graph` = `da5279110b5fc460650d3a8f70a901d3c9d5c2b98bc8347b25f3ede7c55ab8cc`, 5 nodes; `graph_audit` passes both; plan/preflight embed the same); `GET /jobs` before: 2 finished / 0 active (Task 28, old graph `b3d22b2bb832`); dry outputs 143/143 baseline; ledger 480,352,344 B; state `s2_fallback failed attempts 2, active_job null`. |
| **Command and result** | `--run --approve-remote --max-attempts 3` exited 1 with `ExportValidationError: s1_stack: export rejected after 3 attempt(s): S1 export openEO_2018-07-06Z.tif: transform [20.0, 0.0, 799365.3857125767, 0.0, -20.0, 779974.5040824267] != frozen [20.0, 0.0, 799360.0, 0.0, -20.0, 779980.0]`. The workflow validated S2 first, accepted it, then started S1; after S1 failed 3 times it stopped before `validate_exports`/`assemble`. |
| **Sentinel-2 gate - PASSED** | Job `j-2612250112184b6db863a1b43455f48f` (attempt 3, graph `5112f2eb...`, created 01:12:18Z, accepted 01:13:54Z) -> `exports/s2_fallback/attempt_3/openEO_2018-10-27Z.tif` (3,689,601 B, sha256 `943a00f1a462e18a6c1fa12ba8ba3c8560c4255bbf30c691d0d7389a536e1793`). Independently re-read with rasterio: **EPSG:6933, 437 x 575, transform `(20, 0, 799360, 0, -20, 779980)`**, bounds `(799360, 768480, 808100, 779980)`; bands B02, B03, B04, B08, B11, B12, SCL, valid_fraction (float32, nodata NaN, 0 NaNs); reflectance min `-0.0913` (B12), max `0.98` (B02); per band B02 -0.0753..0.98, B03 -0.0669..0.9168, B04 -0.0805..0.8653, B08 -0.0752..0.9283, B11 -0.0878..0.6452, B12 -0.0913..0.5148; recovered DN `rho*10000+1000` integer-valued over **87..10800**, so `(DN - 1000) / 10000` is empirically confirmed; SCL integer codes 2..10; valid_fraction [0, 1] (15 levels); accepted SCL fraction 0.229705, dark-flag fraction 2.4e-05; provenance `validation.json` (all checks true, warnings []) + `job-results.json` (MTD sha256 `c78fdd25...`, PB 05.00). Backend log: layout `Extent(799360.0, 767180.0, 809600.0, 779980.0)` -> `Write Geotiff per date Extent(799360.0, 768480.0, 808100.0, 779980.0), GridBounds(0,0,436,574)`. Both Task 28 failures are fixed and empirically confirmed for S2. |
| **Sentinel-1 gate - FAILED** | Jobs `j-261225011355453fbfe5baacac9010eb` (attempt 1), `j-2612250116124befb7cfa5603f8876ce` (attempt 2), `j-2612250118184721b25dd9c6ad08150c` (attempt 3), all graph `da527911...`, all `finished` then **rejected** by the transform check. Each attempt: ten pinned dates 2018-07-06 .. 2018-10-22, bands VV, VH, float32, nodata NaN, 0 NaNs (observed VV 0..53.08, VH 0..2.32), CRS EPSG:6933, 437 x 575, but transform `(20, 0, 799365.3857125767, 0, -20, 779974.5040824267)` and bounds `(799365.3857125767, 768474.5040824267, 808105.3857125767, 779974.5040824267)` = +5.3857 m east, -5.4959 m south of the frozen lattice. Backend log: layout anchored at the reprojected WGS84 AOI NW corner `Extent(799365.3857125767, 767174.5040824267, 809605.3857125767, 779974.5040824267)`; `sar_backscatter` + `resample_spatial(6933, 20, bilinear, align upper-left)` preserve it; `filter_bbox` wrote at that shifted origin. All three attempts byte-identical (e.g. `openEO_2018-07-06Z.tif` sha256 `59e303fc6d9637327dcb2ca5f1e62f0cc940456934f7fc49f47c7fe8f4b81d6a`). Cause: `load_s1_grd` still requests the WGS84 AOI extent (Task 29 S1 exemption); the accepted S2 export proves the remedy (frozen extent in EPSG:6933 anchors exactly at `(799360, 779980)`). Exports quarantined in `exports/s1_stack/attempt_{1,2,3}_rejected/`; nothing accepted or assembled. |
| **Job accounting** | `GET /jobs` after: **total 6, active 0** - the 2 Task 28 S2 jobs + 1 S2 (accepted) + 3 S1 (rejected), all `finished`; `remote_operations` records one POST /jobs, POST /jobs/{id}/results and GET /jobs/{id}/results per job. `--max-attempts 3` is the workflow's per-step attempt budget: the deterministic S1 rejection was retried to 3 attempts by the existing loop, as S2 was retried twice in Task 28. First S1 submission ever. No job outside the approved command; state `active_job = null`. |
| **History preserved** | S2 `job_history`: Task 28 rejections 1-2 + accepted attempt 3; both `s2_fallback/attempt_{1,2}_rejected/` dirs and Task 28 logs untouched. S1 `job_history`: 3 rejected attempts; `attempt_{1,2,3}_rejected/` preserved. Counters appended, never reset: `s2_fallback attempts 3 complete`; `s1_stack attempts 3 failed` (exhausted at the approved max-attempts 3). `validate_exports`/`assemble` pending. |
| **Assembly withheld** | 0 of 38 wet rasters; no `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_stack.json`; no `data/processed/PILOT-OBU-2018-WET/`; no classification/mapping compatibility check and no classifier fit. |
| **Integrity** | Dry outputs **143/143** baseline files unchanged (678,848,152 B), `data/processed/` holds only `PILOT-OBU-2018-DRY`; ledger `used_bytes = 480,352,344` unchanged (openEO exports sit in gitignored `data/openeo/`, outside the ledger); no lock; no credentials printed; pre-signed URLs in `job-results.json` (gitignored `data/`) not copied into tracked files; secret scan clean; full suite after Task 30 **488 OK / 5 skipped**; code/graphs unchanged from Task 29. |
| **Next step** | New explicit researcher approval needed, e.g. Task 31: apply the same frozen-extent fix to `build_s1_graph()` (`load_s1_grd.spatial_extent` -> `{west 799360.0, south 768480.0, east 808100.0, north 779980.0, crs 6933}`), which changes the S1 graph SHA-256 (`da527911...`); re-run audit, tests, plan/preflight and the non-submitting `POST /validation`; then an approved resume run with a higher S1 budget (e.g. `--max-attempts 4`; a resume re-validates the accepted S2 step without creating a new S2 job). Until S1 is accepted and assembled: no wet stack, no wet classification; reference-sample work remains the independent path. |

## Task 31 - Repair Sentinel-1 frozen-grid alignment: graph repaired and preflighted, not re-run (2026-12-25)

Starting from HEAD `ab492fdc3ea8e96627eede08fa83594da266892f` (= `origin/main`, clean tree). **Graph repair and read-only preflight only: no openEO job was submitted, no Sentinel-1 data were downloaded or processed, the S1 attempt counter was not reset, no rejected export was deleted or overwritten, no wet stack was assembled and no classifier was fitted.** The next remote execution requires a new explicit researcher approval.

| Decision | Recorded position |
|---|---|
| **Change** | `build_s1_graph()`'s single `load_collection` (`load_s1_grd`) now requests the **frozen target extent in EPSG:6933** - `{west 799360.0, south 768480.0, east 808100.0, north 779980.0, crs 6933}` (`_grid_extent_6933()`) - instead of the WGS84 AOI extent `{west 8.284757, south 6.034714, east 8.375235, north 6.125283, crs 4326}`. Rationale: the backend anchors its layout on the requested extent's north-west corner; the frozen extent in the target CRS reprojects to itself, so the anchor is exactly `(799360.0, 779980.0)` - empirically proved for S2 by the accepted Task 30 export. Requesting WGS84 anchored S1 at `(799365.3857125767, 779974.5040824267)` (Task 30 rejection, +5.3857 m east / -5.4959 m south). |
| **Graph hashes** | **S1: `b017629c76a2933d28a3636cc1c1aa209b59dd64bf13830a29daf5a776b51f1f`** (5 nodes; was `da5279110b5fc460650d3a8f70a901d3c9d5c2b98bc8347b25f3ede7c55ab8cc`). **S2: unchanged `5112f2eb7aa933e7880b9f99ebef6fd147ebfe17ddd1c915dcbf715d1bbf85bd`** (19 nodes). |
| **Preserved in S1** | Ten pinned ascending R030 looks (2018-07-06, 07-18, 07-30, 08-11, 08-23, 09-04, 09-16, 09-28, 10-10, 10-22); property constraints (`sentinel-1a`, `ascending`, relative orbit 30, IW, IW_GRDH_1S, processing version 01.00); temporal extent `["2018-07-01", "2018-11-01"]`; bands `VV`, `VH`; `sar_backscatter(gamma0-terrain, COPERNICUS_30, noise_removal=True)`; `resample_spatial(6933, 20, bilinear, upper-left)`; exact `filter_bbox` to the frozen extent; `save_result` GTiff. `_spatial_extent_wgs84()` remains only for WGS84 pin/bbox coverage checks and is no longer a load anchor in either graph. |
| **Audit** | `graph_audit` `load_spatial_pinned` now requires `_grid_extent_6933()` on **both** steps (the S1 WGS84 exemption is removed); new S1 check `s1_load_frozen_extent_6933` (load is `load_collection` with frozen extent and not WGS84). `s1_stack` passed 14/14 checks; `s2_fallback` passed 18/18 checks. Grid arithmetic: `(808100 - 799360) / 20 = 437`, `(779980 - 768480) / 20 = 575`, west/north integer multiples of 20 m -> transform `(20, 0, 799360, 0, -20, 779980)`. No WGS84 extent (`crs: 4326` or AOI coordinates) remains in the serialized S1 graph. |
| **Plan / preflight** | `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_plan.json` regenerated (S1 SHA `b017629c...`, frozen extent embedded). `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_preflight.json` regenerated (`2026-12-25T02:26:26Z`): **16/16 gates**, `all_passed = true`, `failed_gates = []`, `jobs_created = 0`, `submission_performed = false`, `remote_submission_authorised = false`. CDSE non-submitting `POST /validation` (2 calls, `submitting = false`, `creates_job = false`): `s1_stack {valid: true, errors: []}`, `s2_fallback {valid: true, errors: []}` - **zero graph validation errors**. `GET /jobs` before and after: identical, **6 total, 0 active**. |
| **Tests** | New `test_s1_graph_loads_frozen_epsg6933_extent` (exact load extent, no WGS84 anchor, 437 x 575 arithmetic, frozen transform, preserved 5-node chain/RTC/resample/clip/save, ten pinned ascending R030 dates, properties and VV/VH, audit pass, new S1 SHA, unchanged S2 SHA); updated S1 extent assertion and S1 audit hash. `tests.test_openeo_wet_workflow`: **41 OK**; full suite: **489 OK / 5 skipped** (488 baseline + 1 new test; workflow module re-run after the final `LIMITATIONS` wording edit: 41 OK). `LIMITATIONS` alignment entry now states S2 verified empirically (Task 30 accepted export) and S1 anchored by construction pending an approved export. |
| **Preservation / integrity** | S2 accepted export `exports/s2_fallback/attempt_3/openEO_2018-10-27Z.tif` sha256 `943a00f1a462e18a6c1fa12ba8ba3c8560c4255bbf30c691d0d7389a536e1793` untouched; S2 Task 28 rejected attempts 1-2 and S1 Task 30 rejected attempts 1-3 (`attempt_{1,2,3}_rejected/`, 10 GeoTIFFs each, byte-identical `59e303fc...`) preserved; state file untouched (`updated_at_utc = 2026-12-25T01:20:14Z`): `s2_fallback complete attempts 3`, `s1_stack failed attempts 3` (**counter not reset**), `active_job = null`, `validate_exports/assemble pending`; dry outputs **143/143** baseline files (678,848,152 B) and 12/12 Task 22 stack outputs unchanged; ledger 480,352,344 B unchanged; no lock; no wet stack/manifest/`data/processed/PILOT-OBU-2018-WET/`; secret scan clean. |
| **Next step** | New explicit researcher approval required (the previous approval does not authorise another run). Proposed command: `..\.venv\Scripts\python.exe -m pilot.processing.openeo_wet_workflow --run --approve-remote --max-attempts 4` - the S1 counter stands at 3 and is not reset, so attempt 4 uses the revised graph `b017629c...`; the resume re-validates and re-hashes the accepted S2 export without a new S2 job, submits one S1 job, and only if the S1 export passes the frozen-grid gate proceeds to `validate_exports` and `assemble` (38 wet rasters + manifest; any mismatch is quarantined). |

## Task 32 - Execute repaired Sentinel-1 wet-season processing: backend job errored, no export, nothing assembled (2026-12-25)

Executed the researcher-authorised command from HEAD `aabf1c32c32f5fa7ec222ec98c5fb88586d96b04` (= `origin/main`, clean tree): `..\.venv\Scripts\python.exe -m pilot.processing.openeo_wet_workflow --run --approve-remote --max-attempts 4`. Outcome: **STOPPED - Sentinel-1 remote job ended with backend status `error`**; the accepted Sentinel-2 export was revalidated and reused without a new S2 job; **no S1 export exists, 0 of 38 wet rasters were assembled, no wet stack manifest exists.** No code, graph, product identity, date, AOI, grid or processing parameter was changed; no classifier was fitted.

| Decision | Recorded position |
|---|---|
| **Preconditions** | HEAD `aabf1c32c32f5fa7ec222ec98c5fb88586d96b04` = `origin/main`, clean tree; S1 graph `b017629c76a2933d28a3636cc1c1aa209b59dd64bf13830a29daf5a776b51f1f` = approved hash; S2 graph `5112f2eb7aa933e7880b9f99ebef6fd147ebfe17ddd1c915dcbf715d1bbf85bd` unchanged; accepted S2 export `exports/s2_fallback/attempt_3/openEO_2018-10-27Z.tif` sha256 `943a00f1a462e18a6c1fa12ba8ba3c8560c4255bbf30c691d0d7389a536e1793`; rejected S1 `attempt_{1,2,3}_rejected/` (10 GeoTIFFs each, sample sha256 `59e303fc...`) and S2 `attempt_{1,2}_rejected/` preserved; state `s2_fallback complete attempts 3`, `s1_stack failed attempts 3`, `active_job null`; `GET /jobs` 6 total / 0 active; dry baseline 143/143 (678,848,152 B); ledger 480,352,344 B; no lock. |
| **Authorised run** | Exit code **1**: `RemoteJobFailed: s1_stack: remote job j-2612250821474e9ea4a1559a6bb4c5db ended with status error after 4 attempt(s)`. Sentinel-2 resume path revalidated and re-hashed the accepted `attempt_3` export (`valid: true`, sha256 unchanged) and created **no new S2 job**. |
| **Sentinel-1 job** | `j-2612250821474e9ea4a1559a6bb4c5db`, title `task27 PILOT-OBU-2018-WET s1_stack b017629c76a2`, description `task27:PILOT-OBU-2018-WET:s1_stack:b017629c76a2933d attempt=4 AOI-clipped derived exports only`, graph `b017629c76a2933d...` (5 nodes; backend job record confirms `load_s1_grd.spatial_extent = {west 799360.0, south 768480.0, east 808100.0, north 779980.0, crs 6933}`, VV/VH, ascending R030 properties). Created 08:21:47Z, start requested 08:21:51Z, queued 08:22:07Z, **status `error` 08:37:48Z** (backend updated 08:37:47Z). Usage: duration 955 s, cpu 870 cpu-s, memory 8,017,920 mb-s vs memory_requested 4,915,200 mb-s (~8.4 GB vs ~5.1 GB average), costs 6. `job.logs()` returns `[]` - the API exposes no error message. **No export produced** (`exports/s1_stack/` still only `attempt_{1,2,3}_rejected/`); nothing downloaded or quarantined. |
| **Diagnosis status** | Known: backend status `error`, no logs, no output, memory used ~1.6x requested. Not confirmed (hypotheses only): termination for exceeding the memory allocation (OOM-like), or a backend-side failure specific to S1 with the EPSG:6933 load extent (S2 uses the same extent and was accepted; earlier S1 runs with the WGS84 extent reached `finished` in ~2 min). A definitive cause needs backend job logs (empty via API) or a CDSE support query. The repaired graph's frozen-grid alignment remains **unverified on real Sentinel-1 data**; Task 31's non-submitting graph validation is a graph check only. |
| **Accidental second invocation** | After the failure the same command was invoked a second time by the assistant; it ran the offline preflight (9/9 gates, history entry `offline_gates_passed` at 08:47:57Z = the state's final `updated_at_utc`) and revalidated the accepted S2 export locally, then exited 1 with `RemoteAuthError` (transient DNS failure resolving `identity.dataspace.copernicus.eu`) before any remote call that could create a job. `GET /jobs` after: same **7 total, 0 active** (6 previous + 1 new errored S1 job); `s1_stack` attempts stayed **4**. Only local `logs/preflight_attempt_1.log` and `logs/s2_fallback_attempt_3.log` were rewritten; the accepted S2 export sha256 is unchanged. |
| **Acceptance gate** | **Not reached on data** - no S1 export exists, so CRS/dimensions/transform/bounds/dates/bands/pixel/nodata checks could not be run. Nothing was resampled, reinterpreted or substituted. |
| **Counters / state** | `s1_stack = failed, attempts = 4` (exhausted at the approved max 4, **not reset**; `job_history`: attempts 1-3 `rejected` + attempt 4 `error`); `s2_fallback = complete, attempts = 3`; `active_job = null`; `validate_exports`/`assemble = pending`; `updated_at_utc = 2026-12-25T08:47:57Z`. Jobs: **7 total, 0 active**. |
| **Assembly withheld** | 0 of 38 wet rasters; no `data/processed/PILOT-OBU-2018-WET/`; no `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_stack.json`; no classification, mapping-compatibility check or classifier fit. |
| **Integrity** | Accepted S2 export sha256 `943a00f1...` unchanged (`valid: true`, warnings `[]`); rejected S1 attempts 1-3 and S2 attempts 1-2 preserved; dry outputs **143/143** baseline (678,848,152 B) and 12/12 Task 22 outputs unchanged; ledger 480,352,344 B; no lock; no wet stack; credentials never printed; no signed URLs in tracked files; secret scan clean; full suite after Task 32 **489 OK / 5 skipped**. |
| **Next step** | Fresh explicit researcher approval required - nothing may re-run without it. (1) Query CDSE support about job `j-2612250821474e9ea4a1559a6bb4c5db` (status `error`, logs empty, memory 8,017,920 mb-s vs 4,915,200 mb-s requested) to establish the cause. (2) If a retry is decided, approve a new run with a higher budget, e.g. `..\.venv\Scripts\python.exe -m pilot.processing.openeo_wet_workflow --run --approve-remote --max-attempts 5` (counter stands at 4, not reset; S2 revalidated without a new job; one S1 job with graph `b017629c...`; validate/assemble only on gate pass). (3) If a resource/backend cause is confirmed, a separately approved task may consider execution-side options without changing the frozen research design; the manual route and reference-sample campaign remain independent paths. |

## Task 33 - Sentinel-1 backend failure diagnosis and low-memory processing design (2026-12-25)

Diagnostic and design work only from HEAD `d8328c13bebcb341dd16b33d4d17fbd4c422626f` (= `origin/main`, clean tree), prompted by the Task 32 Sentinel-1 job `j-2612250821474e9ea4a1559a6bb4c5db` (graph `b017629c76a2933d28a3636cc1c1aa209b59dd64bf13830a29daf5a776b51f1f`) ending with backend status `error`. **No remote job was submitted, no data was downloaded or processed, no attempt counter was changed, no export was modified or deleted, no frozen research parameter was changed, nothing was assembled, no classifier was fitted, and no workflow code was changed.** Only read-only metadata `GET`s were made (backend root, `GET /jobs` 7 total / 0 active, `GET /jobs/{id}`, `GET /jobs/{id}/logs`, `GET /jobs/{id}/results`).

| Decision | Recorded position |
|---|---|
| **Confirmed diagnosis facts** | The backend-stored Task 32 graph hashes to `b017629c...` and differs from the Task 30 S1 graph (`da527911...`) in **exactly 5 scalar values**, all in `load_s1_grd.arguments.spatial_extent` (crs 6933 vs 4326 and the four coordinates); every other node, temporal extent, property filter, band list and RTC parameter is identical. Same backend deployment (`0.75.0a1.dev20261206+492`, deployed 2026-12-18) served the Task 30 (01:13-01:20Z) and Task 32 (08:21-08:37Z) jobs. Timeline: created 08:21:47Z, start requested 08:21:51Z, queued 08:22:07Z, `error` 08:37:48Z (backend updated 08:37:47Z; created-to-updated span exactly 960 s); duration 955 s vs 69-85 s for Task 30 S1; costs 6 credits. **No error field** exists in the job record; `GET /jobs/{id}/logs` returns `{"level":"debug","logs":[],"links":[]}`; `GET /jobs/{id}/results` returns HTTP 400 `JobNotFinished`; `progress` is absent (all six finished jobs report 100); `max_executor_memory`, `input_pixel`, `cpu_utilization_ratio`, `network_received`, `total_stage_failures` are absent (present for all six finished jobs). No export was produced. |
| **Memory metrics meaning** | openEO API 1.2.0 defines `memory` as memory usage usually in `mb-seconds` (a time integral), `duration` as wall time, `cpu` usually in `cpu-seconds`; `memory_requested`, `max_executor_memory` etc. are backend-specific and undocumented. Failed job: `memory` 8,017,920 mb-s / 955 s = 8.40 GB time-averaged aggregate (not peak RAM), `memory_requested` 4,915,200 mb-s (5.15 GB average), ratio 1.63; `cpu` 870 cpu-s (~0.91 cpu-s/s). **Ratio 1.63 is lower than five of six finished jobs (1.00-18.00, all with `total_stage_failures = 0`) and average memory is lower than the 65-80 GB of the three finished Task 30 S1 jobs; an OOM kill is neither established nor excluded.** `max_executor_memory` (0.51-2.30 GB for finished jobs) is absent for the failed job. Identical `cpu = 1800` / `memory = 5,529,600` across finished jobs of different durations suggests capped/normalised accounting. |
| **Hypotheses (unconfirmed)** | H1 memory/resource limit (not supported by the integral ratios alone; peak not reported); **H2 backend execution path changed by the EPSG:6933 load extent (leading hypothesis** - only controlled graph change, 69-85 s -> 955 s, deployment unchanged, no stage diagnostics); H3 RTC stage failure (same RTC succeeded 3x in Task 30); H4 temporal aggregation of the ten-date cube (same window finished before; targeted by the low-memory design); H5 output writing (AOI raster ~2 MB/date; unlikely primary cause); H6 transient backend/infrastructure failure (cannot be excluded). **Cause unresolved**; CDSE support query recommended. |
| **Feasibility of per-acquisition processing** | **Yes.** RTC is per acquisition; the graph has no temporal reducer and the backend already returns one GeoTIFF per date; `assemble_wet_stack` composites dates locally. A single-day window `[day, day+1)` with the unchanged `S1_PROPERTIES` isolates exactly the pinned S1A ascending R030 look for each date (the S1B ascending pass on 2018-09-22 and descending R124 passes are excluded by the frozen predicates). Only the load window changes; frozen grid (EPSG:6933, 437 x 575, transform `(20, 0, 799360, 0, -20, 779980)`), extent, bands VV/VH, RTC (`gamma0-terrain`, `COPERNICUS_30`, `noise_removal=True`), resample, clip, save format, nodata and output definitions stay identical. |
| **Options compared** | **Option 1** (one 10-date job, current design): no memory benefit vs the failed graph, 1 job per attempt, lowest overhead, all-or-nothing recovery (Task 32: 0/10, 955 s, 6 credits), fully supported, no code change - not recommended while the cause is unresolved. **Option 2** (ten sequential single-date jobs, **recommended**): up to ~10x less temporal fan-out if the backend materialises dates concurrently (conditional on undocumented backend strategy; per-scene RTC/DEM remains), 10 jobs nominal + retries, 10x set-up/queue/download overhead, per-date isolation and resume, stops at the first date exhausting its budget, 10 per-date validations + aggregate gate; not currently supported - requires per-date graph builder, 10 plan steps/preflight audit, per-date state (legacy `s1_stack` record preserved with attempts 4, not reset), single-date validator + existing 10-file aggregate gate, combined accepted view for assembly, 10-job manifest provenance, tests. **Option 3** (spatial chunks, 10 x N jobs): AOI output only 437 x 575 px (~1.0 MB per float32 band, ~2 MB per date, ~20 MB for ten dates), so output tiling cannot explain/fix a memory problem; only helps if source reads are windowed per chunk (unverified); highest overhead, mosaic/seam risk, lattice-aligned extents required; not currently supported - not recommended. |
| **Scientific consistency** | Unchanged: EPSG:6933, 437 x 575, 20 m, transform `(20, 0, 799360, 0, -20, 779980)`, bounds `(799360, 768480, 808100, 779980)`, ten pinned dates 2018-07-06..2018-10-22, VV+VH, ascending R030 / sentinel-1a / IW / IW_GRDH_1S / processing version 01.00 predicates, `sar_backscatter(gamma0-terrain, COPERNICUS_30, noise_removal=True)`, bilinear 20 m resample, exact AOI clip, nodata/output definitions, 38-raster layout, six-class legend and classification framework, G7 report-only flags, no accuracy claim. No resolution reduction, date removal, orbit/sensor substitution or validation weakening. |
| **Authorization boundary / integrity** | No remote job submitted (only read-only metadata `GET`s; `GET /jobs` 7 total / 0 active, unchanged); no data downloaded or processed; `s1_stack` counter **4**, `s2_fallback` complete/3, `validate_exports`/`assemble` pending, `active_job = null`, state `updated_at_utc = 2026-12-25T08:47:57Z` unchanged; S2 accepted export sha256 `943a00f1...` unchanged (`valid: true`, warnings `[]`); S1 rejected attempts 1-3 and S2 rejected attempts 1-2 preserved; dry outputs 143/143 (678,848,152 B) and 12/12 Task 22 outputs unchanged; ledger 480,352,344 B; no lock; no wet stack/manifest; no classifier; full suite **489 OK / 5 skipped** (255.2 s, code unchanged); secret scan clean. |
| **Next step (requires fresh approval)** | (a) Open a CDSE support query for job `j-2612250821474e9ea4a1559a6bb4c5db` asking for the stage/executor failure reason (memory limit, timeout or backend error). (b) If a memory/resource limit tied to the ten-date cube is confirmed or a lower-memory attempt is judged worthwhile, approve a separate Task 34 to implement Option 2 (ten sequential single-date jobs) with **no remote submission during implementation**, then approve execution with a small per-date exposure (e.g. `--max-attempts 1` first: at most 10 jobs, one per date, stopping at the first failure). (c) If support identifies another cause, follow that finding before any re-execution; spatial tiling is not recommended. Nothing may be submitted, re-run or implemented before fresh explicit approval. The manual route and reference-sample campaign remain independent alternatives; wet classification remains unauthorised. |

## Task 34 - Ten sequential single-date Sentinel-1 openEO jobs: implemented, tested, preflighted, not executed (2026-12-25)

Implementation, tests, documentation and non-submitting preflight only from HEAD `4f030cc15d60c8f796ccea5bfe07b26e4e3d989d` (= `origin/main`, clean tree). Option 2 of the Task 33 design was implemented: ten sequential single-date Sentinel-1 openEO jobs (`s1_20180706` .. `s1_20181022`) with per-date state, validation, quarantine, resume and retries, an aggregate ten-date gate and assembly only after all ten pass. **No `--run`, no `POST /jobs` or `POST /jobs/{job_id}/results`, no result download, no real export, no wet-stack assembly, no classifier fit; no frozen scientific parameter changed.** Only remote calls were the read-only preflight checks (metadata `GET`s plus 11 non-submitting `POST /validation` graph checks, which create no job).

| Decision | Recorded position |
|---|---|
| **Preconditions** | HEAD `4f030cc15d60c8f796ccea5bfe07b26e4e3d989d` = `origin/main`, clean tree; `state.json` schema 1.0 sha256 `7b8f3bd1...` with `s2_fallback` complete/attempts 3 accepted `exports/s2_fallback/attempt_3` (sha256 `943a00f1a462e18a6c1fa12ba8ba3c8560c4255bbf30c691d0d7389a536e1793`) and legacy `s1_stack` failed/attempts 4/four `job_history` entries; rejected legacy dirs `exports/s1_stack/attempt_{1,2,3}_rejected/` and `exports/s2_fallback/attempt_{1,2}_rejected/` present; `GET /jobs` 7 total / 0 active; dry baseline 143/143 (678,848,152 B); ledger 480,352,344 B; no lock; no wet stack/manifest. |
| **Per-date graphs** | New `build_s1_date_graph(day)` (shared `_s1_graph_for_temporal_extent` with the legacy builder) produces the frozen five-node S1 chain with `load_s1_grd.temporal_extent = [day, day+1)` and every other node identical to the legacy graph: `SENTINEL1_GRD`, `S1_PROPERTIES` (`sentinel-1a`, `ascending`, relative orbit 30, IW, `IW_GRDH_1S`, processing version `01.00`), VV/VH, frozen EPSG:6933 extent `{799360, 768480, 808100, 779980}`, `sar_backscatter(gamma0-terrain, COPERNICUS_30, noise_removal=True)`, `resample_spatial(6933, 20, bilinear, upper-left)`, exact frozen `filter_bbox`, GTiff `save_result_s1`. Ten graph SHA-256s: `s1_20180706` `219183fae1c20bf34abdf3b4a1eefe27cb93fb4a54148b9ddc90cb1b9d81ccd3`; `s1_20180718` `a184ec345d8d9cc88252c915162d52da531597354e010fd515b453c1c36a3099`; `s1_20180730` `e7a6669f52e64029e35eaf249df788344ba8e0f09f6c01cf140da14aef2febaf`; `s1_20180811` `77127263172ad24cb65bcb84c482b51695cba9142904efd9214a0173424e296c`; `s1_20180823` `279ac7de6e57ea8bfe08ac8feee35065bcfefe9f1f8958a0363473354188dedb`; `s1_20180904` `31eb2307f674212c56be410f4b2cc7be60d506dc01f49faef605d5733d53e16d`; `s1_20180916` `6fb4fea574d1982bd3cb5cb7d9f9a80647624755f1c908e291b5f28cabf839b4`; `s1_20180928` `eb139467bcc8fb10a4f5f76ebb23cdf446a4fd362eb4f4dfab3307ba6d5d9ae4`; `s1_20181010` `51d7bc2ac117312557d92b75602f36145da89fe4f3a9208d6e205f188e6035e9`; `s1_20181022` `f605706419c1a78d8b8b612331096989ee0cd82310a3f27d2a6e1b2113d0fbd9`. `s2_fallback` unchanged `5112f2eb7aa933e7880b9f99ebef6fd147ebfe17ddd1c915dcbf715d1bbf85bd`; legacy 10-date reference graph `b017629c76a2933d28a3636cc1c1aa209b59dd64bf13830a29daf5a776b51f1f` kept for audit/regression only. |
| **Plan / audit / preflight** | Plan now has **14 steps** (`preflight`, `s2_fallback`, ten `s1_<yyyymmdd>`, `validate_exports`, `assemble`; **11 remote**), sequential per-date dependencies, per-date `expected_exports`, `graph_register` (active graphs + legacy reference role `legacy_10_date_reference_not_submitted`) and `legacy_s1_reference`. `graph_audit` runs all existing checks on the 11 active graphs plus per-date `s1_single_date_window`/`acquisition_date`; the legacy graph is audited by new preflight gate `legacy_s1_reference` (hash equals `b017629c...`, `submitted = false`, legacy state summary reported). Offline preflight: **10 gates** (new gate is fourth); remote preflight: **17 gates** (10 offline + 7 remote) with **11 non-submitting `POST /validation`** calls (`active_graphs_validated`, `legacy_s1_graph_submitted = false`). |
| **State schema 2.0 / legacy preservation** | `STATE_SCHEMA_VERSION = "2.0"`; `_default_state` adds the ten per-date steps (`s1_<yyyymmdd>`, pending/attempts 0). `load_state` migrates in memory with `setdefault` (leaves `steps.s1_stack` untouched; records `migrated_from_schema_version: "1.0"`). `save_state` raises `StateError` if an existing `steps.s1_stack` record would change or be removed. The legacy record (status `failed`, attempts 4, four `job_history` entries: attempts 1-3 rejected on transform, attempt 4 `error` job `j-2612250821474e9ea4a1559a6bb4c5db`) and its rejected directories remain read-only provenance; never submitted, never counted toward per-date budgets; the new combined view is a new subdirectory `exports/s1_stack/accepted/`. |
| **Execution semantics** | `run_wet_openeo` loops `REMOTE_STEP_IDS` in order (`s2_fallback`, then the ten dates). Each remote step runs under `SingleJobLock`; `_remote_step_locked` is generic per step id (marker `task27:{cell}:{step_id}:{graph_sha[:16]}`, title `task27 {cell} {step_id} {graph_sha[:12]}`, state `active_job`), refuses (`ActiveJobError`) if any other job is active on `GET /jobs` before creating a job, adopts its own active/created/pending job by marker, and runs one job at a time. Each export is validated immediately after download by `validate_s1_single_export` (exactly one GeoTIFF, exact pinned date from STAC or filename, all frozen checks); a rejected export is moved to `exports/s1_<day>/attempt_<n>_rejected/` with a `rejected` `job_history` entry. `--max-attempts` is an independent per-date budget; the run stops at the first date that exhausts it (later dates pending, no validation/assembly). Complete steps are re-hashed/re-validated and skipped on resume; an accepted S2 export is revalidated and reused with no new S2 job. |
| **Validation / aggregate gate / assembly** | `_validate_s1_file` shared; `validate_s1_single_export(export_dir, expected_date)` adds exact-one-file and exact-date requirements without relaxing any check; `validate_export_dir` dispatches by step id; the 10-file `validate_s1_export` remains the aggregate gate. `materialize_s1_combined_view` copies each accepted per-date GeoTIFF byte-identically to `exports/s1_stack/accepted/openEO_<day>Z.tif`, verifies SHA-256/size, and validates the ten-file view with `validate_s1_export`. `validate_exports_step` re-validates/re-hashes S2 + ten per-date exports, requires exact ten-date coverage, writes `validation.json` with per-date provenance. `assemble_wet_stack` refuses unless all ten dates are complete and valid; same 38 outputs and top-level manifest keys; per-look `openeo_job_id`/`graph_sha256` per date; `sources.exports` = `s2_fallback` + `s1_stack` aggregate + `s1_per_date`; `qc.input_integrity` keyed by S2 + ten step ids; `qc.openeo_exports` carries `s1_job_ids`, `s1_graph_sha256s`, `s1_legacy_reference_graph_sha256`, `s1_jobs_sequential_single_active`. |
| **Memory scope** | Each remote graph carries one acquisition; no ten-date cube, no spatial tiling. **No guaranteed memory reduction is claimed:** the benefit is conditional on the backend's undocumented execution strategy; the Task 32 cause remains unresolved (OOM neither established nor excluded) and peak memory depends on backend execution. |
| **Plan / preflight regeneration** | `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_plan.json` regenerated offline (`generated_at_utc = 2026-12-25T18:42:46Z`): 14 steps, 11 remote, 11 active graph hashes + legacy reference, ten per-date expected exports. `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_preflight.json` regenerated with the project venv (`generated_at_utc = 2026-12-25T18:45:06Z`): offline **10/10**, remote **17/17**, `all_passed = true`, `failed_gates = []`, 11 non-submitting `POST /validation` calls all `valid: true, errors: []`, `legacy_s1_graph_submitted = false`, `jobs_created = 0`, `submission_performed = false`; `GET /jobs` 7 total / 0 active before and after. |
| **Tests** | `tests/test_openeo_wet_workflow.py` **53 OK** (12 new tests; 41 updated): per-date graph contract/hashes; single-date validator accept/reject cases and legacy 10-file gate; sequential single-active-job run (11 jobs, 33 remote operations, ten distinct job ids/graph SHAs); immediate post-job validation order; per-date retry/quarantine/independent budgets/tamper detection; stop at first exhausted date then independent retry; resume (pending middle date, created-not-started job, foreign active job between dates) without duplicate submissions; accepted S2 reuse without new S2 validation/job/start/download; legacy `s1_stack` read-only preservation, migration and `save_state` guard; ten-date aggregate gate, combined-view hashes, missing/duplicate/unexpected/tampered rejection, assembly refusal; manifest provenance; 10 offline / 17 remote gates. Full suite **501 OK / 5 skipped** (539.1 s, system Python 3.12). |
| **Integrity** | `state.json` sha256 unchanged `7b8f3bd1...` (schema 1.0 on disk, never written by Task 34); accepted S2 sha256 `943a00f1...` unchanged; legacy `s1_stack` record and rejected dirs unchanged; dry baseline 143/143 (678,848,152 B) and 12/12 Task 22 outputs unchanged; ledger 480,352,344 B; no lock; no wet stack/manifest/`data/processed/PILOT-OBU-2018-WET/`; secret scan clean apart from pre-existing benign items; `.env` and `data/` ignored and untracked. |
| **Next step (requires fresh approval)** | Review the Task 34 commit, then approve a separate execution task with a small per-date exposure: `..\.venv\Scripts\python.exe -m pilot.processing.openeo_wet_workflow --run --approve-remote --max-attempts 1` - accepted S2 reused (no new S2 job), up to ten sequential single-date S1 jobs (one per date, stopping at the first failure), immediate per-date validation/quarantine, and assembly of the 38-output wet stack + manifest only if all ten dates pass the aggregate gate. Optionally open a CDSE support query for job `j-2612250821474e9ea4a1559a6bb4c5db` first. **Nothing may be submitted before fresh explicit approval; no remote processing success is claimed.** |

## Task 35 - Ten sequential single-date Sentinel-1 openEO jobs executed; wet-season observation stack assembled (2026-12-25)

Execution, verification, documentation and commit of the Task 34 workflow from HEAD `b9a952ea48ed7b75731c37a467a339cea00d1a8f` (= `origin/main`, clean tree). The approved command `..\.venv\Scripts\python.exe -m pilot.processing.openeo_wet_workflow --run --approve-remote --max-attempts 1` was run **exactly once** (exit 0, empty stderr), with `pilot/processing/openeo_wet_workflow.py` unchanged. All ten single-date S1 jobs finished and were accepted on attempt 1; accepted S2 was reused without a new job; the ten-date aggregate gate passed; the 38-output wet-season observation stack and its manifest were assembled. **No classifier was fitted, no wet-season classification exists, and no scientific parameter, date, grid, validation rule, counter or legacy record was changed.**

| Decision | Recorded position |
|---|---|
| **Preconditions / preflight** | HEAD `b9a952ea48ed7b75731c37a467a339cea00d1a8f` = `origin/main`, clean tree; `state.json` schema 1.0 sha256 `7b8f3bd1...` with accepted S2 `943a00f1...` (attempt 3) and legacy `s1_stack` failed/attempts 4/four history entries; legacy rejected dirs preserved; `GET /jobs` 7 total / 0 active; baseline 143/143, ledger 480,352,344 B, no lock, no wet stack/manifest. One transient `502 Bad Gateway` on a read-only remote preflight graph validation (0 jobs created) was retried read-only; preflight passed **17/17 gates** at `2026-12-25T19:25:04Z` and `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_preflight.json` was refreshed to that attempt (timestamp only vs Task 34). |
| **Execution outcome** | Exit code 0; 30 new remote operations for ten S1 jobs (one create, one start, one result download per date); **no S2 job created or resumed remotely**. Jobs run strictly sequentially, one active job at a time, attempt 1 only, no automatic retry; no export rejected or quarantined; stop-at-first-failure path not triggered. First creation `2026-12-25T19:25:44Z`, last acceptance `2026-12-25T19:41:43Z`; job duration 54-79 s each (sum 648 s), wall created-to-accepted 75-113 s each (sum 938 s; 959 s end-to-end), 9 stages, 0 stage failures, 6 benign backend metadata warnings and 0 errors per job, API-reported costs 4-5 per job (sum 49). `GET /jobs` after: **17 total / 0 active** (7 prior + 10 new S1; the prior Task 32 legacy job remains historical `error`). |
| **Per-acquisition evidence** | All ten graph SHA-256s recomputed from `build_s1_date_graph(day)` match plan `graph_register`, aggregate validation and manifest. Job ids: 07-06 `j-2612251925444c7b9b06516550bd756c`; 07-18 `j-261225192701473b9927c11dc60bde68`; 07-30 `j-26122519284845ceb2ef01315effd025`; 08-11 `j-2612251930164adb82ef3b79f3a2572d`; 08-23 `j-2612251931524ba2adfd283cacc03b38`; 09-04 `j-2612251933344cc3b68adc26454a26b4`; 09-16 `j-26122519351145138d4b02b1356b7f27`; 09-28 `j-2612251936564e3fb1c0341ff1a7ae68`; 10-10 `j-26122519381440ddb75b3613052c5183`; 10-22 `j-2612251940114b229410969617e9ae4c`. Each export is one GeoTIFF `openEO_<date>Z.tif` (1.79 MB; SHA-256 recorded per date in the Task 35 report), EPSG:6933, 437 x 575, transform `(20, 0, 799360, 0, -20, 779980)`, bounds `(799360, 768480, 808100, 779980)`, bands `VV`/`VH`, float32, nodata NaN, 0 NaN/Inf pixels, both-valid 250,030-250,884 of 251,275 px (99.50-99.84 %), 7/7 validation checks true, accepted attempt 1. **Frozen-grid alignment of the S1 route is empirically verified.** |
| **Aggregate gate / assembly** | `validate_exports` complete `19:41:44Z`: `validation.json` sha256 `c9fe98aa...`, `all_valid = true`, 9/9 checks true (11 expected/validated export files, ten-date exact coverage, fresh SHA-256 match); S2 and all ten S1 exports revalidated/re-hashed; `exports/s1_stack/accepted/` rebuilt with ten byte-identical copies; combined 10-file `validate_s1_export` valid (10 looks / 8 bins; expected `STAC job result metadata absent; dates resolved from file names` warning). `assemble` complete `19:42:04Z`: **38 outputs** in `data/processed/PILOT-OBU-2018-WET/` (38,182,108 B), 38/38 manifest-vs-disk size/SHA-256/grid match; manifest `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_stack.json` 110,165 B, sha256 `ff285ff1abbb2f498adbbefe376ccda72e1910dea0c5c4bd3fa509ac55e159e4`, generated `19:42:04Z`; `qc.grid_consistency` 38/38 frozen lattice, AOI masks match, `determinism.identical = true`, `input_integrity.all_sha256_match = true` (11/11), feature-compatibility 11/11 true (`build_feature_frame_executed = false`, finite NDWI pixels 55,832). Radar valid fraction 1.0; optical and both-sensor 0.222199. |
| **Scientific status / limitations** | Observation stack only. `scientific_validation.performed = false`; G7 S1 10 acquisitions / 8 bins sufficient, S2 1 acquisition / 1 bin insufficient, `cell_ready_for_paired_route_comparison = false`; engineering water class is an unfitted diagnostic (VV < -17 dB; water 21,803 / non-water 229,472 / unsupported 0 px), not validated; six-class legend unchanged; **no classifier fitted**. Backend RTC/DEM/noise-removal and S2 valid-fraction differences remain; manifest limitation item about pending S1 alignment verification is preserved unmodified as executed provenance and is superseded by Task 35 empirical verification. Task 35 does not establish the cause of the legacy Task 32 backend error (OOM neither established nor excluded). |
| **State / preservation / integrity** | `state.json` migrated 1.0 -> 2.0 (sha256 `4aa032fe...`, `19:42:04Z`), all 14 steps complete, `active_job = null`, no lock; legacy `s1_stack` record untouched (failed, attempts 4, four history entries, `accepted_dir = null`); legacy `s1_stack/attempt_{1,2,3}_rejected/` and `s2_fallback/attempt_{1,2}_rejected/` untouched; accepted S2 `943a00f1...` unchanged. Assembly updated `data/aggregate_ledger.json` `used_bytes` 480,352,344 -> **518,534,452 B** (+38,182,108 B); baseline 143 rows -> 142 matched, 1 expected mismatch (ledger only), 0 missing; 12/12 Task 22 dry outputs unchanged. |
| **Tests / secret scan / git** | Full suite (system Python 3.12) **501 tests in 461.693 s, OK (skipped=6)** - 495 passed, 0 failures; 5 pre-existing skips + state-dependent refusal-test skip; two earlier Task 35 failures were test-only and fixed without product/validation changes (refusal skip guard extended for real wet interim/processed outputs; deterministic clock injected into the pending-middle-date `max_wait_seconds` test). `tests/test_openeo_wet_workflow.py` 53 tests passed; an extra project-venv run showed only the known environment-only `sarsen` engine-pin failure. Secret scan: 221 tracked files, no credential values/tokens; only pre-existing benign hits (S3 header-name prose in 7 docs, dummy fixture strings in 2 tests); `.env`/`data/` ignored and untracked. Committed and pushed to `origin/main` (clean tree, `HEAD == origin/main`; commit hash in `git log`). |
| **Next step (separate decision, no automatic authorisation)** | The wet observation stack exists; no classification is fitted or authorised. Next separate decisions: (a) re-run the Task 25 classification readiness assessment (pre-fit refusal and reference minima still apply; 0 reference samples; S2 floor unmet), (b) start independent reference-sample collection, (c) optionally still run the independent manual-download route (0/11 downloaded) for route comparison. National/LOK/NGU acquisition remains out of scope until pilot gates pass. Full evidence: [Task 35 report](task35_wet_season_execution_and_assembly.md). |
