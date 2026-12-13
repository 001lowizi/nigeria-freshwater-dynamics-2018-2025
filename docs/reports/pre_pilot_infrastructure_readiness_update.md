# Pre-Pilot Infrastructure Readiness Update

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018–2025)

**Review:** Task 11, 2026-12-11 · **Task 15 addendum, 2026-12-12** · **Task 16 addendum,
2026-12-13** · **Task 17 addendum, 2026-12-13** · **Controlled pilot execution not
authorised.**

**Evidence key:** **[V] Verified evidence** · **[I] Interpretation** · **[R] Recommended approach** ·
**[U] Unresolved limitation** · **[A] Researcher approval required**.

## 1. G4 — current storage snapshot

| Check | **[V] Read-only result** |
|---|---|
| Measurement time | **2026-12-11 23:43:19.003 UTC+01:00** |
| Target drive | **`C:\`**, the workspace/repository drive and the local OpenCode temp drive; any alternate execution-time scratch path must be confirmed at the gate |
| Free for the current user | **138,471,370,752 bytes = 138.47 GB = 128.96 GiB** |
| Total capacity | **254,747,340,800 bytes = 254.75 GB = 237.25 GiB** |
| Method | Windows `.NET DriveInfo.AvailableFreeSpace`, with a corroborating earlier Windows logical-disk measurement. No write test or stress test. |

**[I]** This snapshot has ample raw capacity for one sequential AOI-clipped cell within the
**20 GB** maximum; peak storage and fit of the actual route remain unverified. Capacity must
cover inputs, clipped parts and ancillary files, scratch/intermediates, retries and retained
outputs, including any caches on the same drive. The 12 primary cells and repeat do not imply
13 simultaneous allocations. The earlier audit's nominal 124.4 GB used binary units and is
historical. The national archive estimate (~445 TB at catalogue sizes) remains far outside
this disk budget and out of scope.

**[R]** Execute only within the approved bounded staging design after authorisation: process one
local cell at a time within the cap, track peak total bytes and cumulative retained outputs, reuse
space after verified completion, and check free-space headroom before starting a repeat or retry.
AOI clipping (plus only the necessary processing margin) is required for both sensors; band
selection may reduce the clipped footprint. No additional drive is indicated by this snapshot for
sequential clipping. If a route cannot stage a valid clipped subset or would exceed the cell limit,
stop and report rather than switch to full-scene or full-tile staging. Any additional temporary
storage is contingent on actual overhead and the gate recheck; it is not provisioned here.

**[U/A] G4: measured for Task 11; pending sign-off.** Re-measure the actual staging/scratch drive
immediately before any future execution, confirm the peak-byte plan and headroom for retries, and
record executor result and researcher acceptance. This snapshot does not sign G4.

## 2. Credentials and token storage (presence only)

**[V]** Windows file-presence tests and Git index/ignore checks on 2026-12-11 yielded:

| Location (relative to workspace or standard Windows location) | Finding |
|---|---|
| Workspace-root `.env` | **Present**, outside the Git repository |
| Repository-root `.env` | **Absent** |
| `docs/literature/.env` (the CDSE file documented in the G2 test) | **Present inside** the repository working tree, **ignored and untracked** |
| `%APPDATA%\openeo-python-client\refresh-tokens.json` | **Present outside** the repository; path consistent with the Task 10 installed-client check |
| `%APPDATA%\openeo-python-client\auth-config.json` | **Absent** at the documented path |

There are no `.env` files indexed by Git. File contents, permission details and cached-token
validity were not inspected. Git ignore reduces accidental staging; it does not prevent
force-add, sharing or backups of a working tree. No file was moved or deleted.

**[R] Relocation procedure — for a separately approved local operation:**

1. Choose a private user-controlled folder outside the repository and shared/synchronised
   folders, with restrictive Windows permissions. Keep CDSE credentials in a dedicated file
   there. The workspace-root `.env` already exists: do not overwrite it or blindly merge it
   with `docs/literature/.env`.
2. Verify the final path, owner, access controls, a vacant destination and which loader will
   use it. After approval, use a local same-volume move where possible; do not print values,
   paste them in commands or chat, or generate extra copies, backups or logs. Permit only a
   non-secret path setting in any loader configuration and keep credentials out of templates.
3. Recheck only destination presence, source absence, Git index/ignore status and local access
   permissions. Verify any later authentication only under its own authorisation. Leave the
   openEO client-managed cache in `%APPDATA%` and keep it outside Git; do not open/export tokens.

**[U/A]** Request separate researcher approval for relocation and any necessary loader-path
change. G3 remains signed for provisioning only; this report does not certify permissions,
cache validity or ongoing entitlement. There was no credential-value inspection in Task 11.

## 3. Access status — reused G2 evidence, no re-authentication

| Route | Access route verified | Authentication verified | Account entitlement verified | Imagery asset access verified | Imagery downloaded |
|---|---|---|---|---|---|
| **CDSE direct** | **[V]** Public OData/STAC discovery, token route reachable | **[V]** Prior, limited G2 CDSE test | **[V]** Demonstrated for the one S2 asset in the test; broader product/window entitlement and quota **[U]** | **[V]** HEAD 200 authenticated / 401 anonymous for that S2 asset; byte-range/clip capability and S1 assets **[U]** | **[V]** No; HEAD only |
| **CDSE openEO** | **[V]** Public API metadata, collections/processes listed | **[V]** Prior researcher OIDC login succeeded; authenticated job list returned `count=0` at that test | **[V]** Authenticated job-list access only. **[U]** Current compute entitlement and actual available credits; recheck R2 under explicit consent | **[U]** No asset read or computation on either collection verified | **[V]** No imagery, no executed job or credits in the prior test or this review |

**[U]** CDS/EWDS supporting-data catalogues are publicly reachable; authenticated access was
not tested. WEkEO is not an approved alternate route. G2's prior one-test approval was used;
any new authenticated recheck needs explicit permission. A cache presence check is not an
authentication test. The advertised free-tier allowance is not the project's balance or budget.

## 4. Approved pilot consistency and remaining technical checks

**[V]** The [AOI record](../datasets/pilot_aoi_proposals.md) and
[manifest](../datasets/pilot_workload_manifest_proposal.md) specify **12 primary cells per route**
(OBU/Obubra, LOK/Lokoja, NGU/Nguru × 2018/2025 × Jan–Mar/Jul–Oct) plus **one determinism
repeat** of LOK 2025 dry (entry 13 replays entry 7). The repeat uses the same geometry, dates,
tile list, pinned inputs and parameters as the original, on each route, for G7 comparison. It
does not extend the geographic or temporal workload. LOK retains **T32NKP and T31NHJ** including
western coverage, with one AOI-level inventory grouped by **(sensing date, relative orbit)**,
contributing tile provenance, and deterministic valid-pixel overlap resolution.

**[V]** The 20 GB-per-cell staging maximum and **500-credit aggregate** ceiling bind the
entire approved pilot; the latter includes any billable stages, repeat and retries. No automatic
top-up. Neither a per-cell average nor an advertised credit allowance is authorisation. G7
quality and repeat tolerances stand, and no route is selected or verified for operational parity.

| **[U] Execution-dependent assumption** | **[R] Evidence to record in a separately authorised check/run** |
|---|---|
| LOK coverage, source equivalence and deduplication across every window | Compare product IDs, manifests, baselines and exact AOI footprints, including west-side coverage; check parity of observation keys and flag any collision or actual valid-pixel gaps. |
| True clipped access and peak capacity on both routes | Verify subset or windowed retrieval/processing support, S1 required metadata and terrain-margin feasibility, and measured peak local staging incl. scratch/retries. Metadata `Online` and an authorised asset HEAD do not settle it. |
| Equivalent masking, geocoding, harmonisation and repeat | Freeze test parameters and route-specific implementations before execution. Check baseline/platform offsets, backend coefficient/DEM/version, mosaic rule, alignment, usable support and known tolerances. Record any difference and compare the replay to the original, not a freshly discovered asset set. |
| Entitlement, balance, credit burn and operational reliability | With separate permission, verify balance, budget trip points and asset access; measure real charges, retry/restart behaviour and partial outputs. Stop under the existing gate rules if ceilings or QC conditions cannot be met. |

**[A] Gate state:** G1 approved; G2 signed for the completed limited test; G3 signed for
provisioning; G4 measured but pending execution-time recheck/acceptance; G5–G8 binding as set;
G9–G10 national prohibitions in force. The methodology and validation settings remain proposals
under V3/V4, with the V1/V2/V5 and supporting-data decisions in the
[approval register](researcher_approval_register.md). Functional input and implementation details
needed for the bounded comparison must be frozen under the existing gate. The researcher must
still grant **separate explicit execution authorisation**. No imagery or reference data were
downloaded, no processing, authentication or pilot was attempted, and no credits were consumed.

## 5. Alternative platform assessment — Task 15 addendum (2026-12-12)

**[V]** A public-evidence and anonymous-catalogue assessment of alternatives to openEO is
recorded in the [alternative platform assessment](alternative_platform_assessment.md). It
compared bounded local CDSE access, Google Earth Engine (noncommercial), Microsoft Planetary
Computer, Element 84 Earth Search and the incumbent CDSE openEO. No imagery was downloaded, no
authentication, job or credit operation was performed, and no cost estimate was invented.

| Finding | Consequence for readiness |
|---|---|
| **[V] No platform provides a provider-enforced all-in spending cap.** Published mechanisms are monthly quotas (CDSE ~10,000 openEO credits; CDSE 12 TB/month IAD transfer; Earth Engine tier EECU-hours), throttles (CDSE 1 MB/s; Earth Engine restricted mode; PC SAS/egress limits) or retrospective billing. GCP budgets are alerts-only, Azure budgets do not stop consumption and AWS Budgets do not block spend. | **[U]** Blocker B remains open on every platform. The [resource enforcement plan](pilot_resource_enforcement_plan.md) controls stand; the 500-credit ceiling is not closed by a platform change. |
| **[V]** Local CDSE is the only route that preserves the pinned S1 revisions, local γ° RTC with GLO-30, both LOK tiles and full grid/mask control without a methodology change. | **[R]** Primary architecture: bounded local CDSE, with openEO retained as the paired comparison route. |
| **[V]** Earth Engine's S1 GRD is σ° with SRTM/ASTER, 2017–2018 S2 L2A coverage is not yet global and quotas are not hard cut-offs. | **[R]** Rejected for core production; using it would require a methodology change and new approvals. |
| **[V]** Planetary Computer 2018 LOK S2 items use older baselines than CDSE (0 exact matches); 2025 matches exactly. PC S1 RTC uses PlanetDEM in UTM. | **[U]** Usable only as a conditional fallback after a recorded baseline/DEM/RTC re-freeze. |
| **[V]** Earth Search `sentinel-2-c1-l2a` matches CDSE products exactly in all four LOK windows, but S1 is requester-pays, there is no RTC collection and there is no SLA. | **[I]** Conditional S2-only fallback; S1 stays on CDSE. |
| **[V]** National volume (~445 TB full, ~55–70 TB band subset) against 12 TB/month transfer and 138.47 GB local free space. | **[U]** National scale remains a separate decision under P9/G9–G10; no platform choice is justified by national scale alone. |

**Decision:** no new controlled preflight is designed. The existing
[Task 13 paired LOK preflight](clip_safe_route_implementation_specification.md#4-small-paired-preflight--specification-only)
already tests the binding unknowns; a fallback preflight would be meaningful only after a
recipe re-freeze, and no preflight would close blocker B. The §1 G4 snapshot and its pending
sign-off are unchanged; this addendum does not authorise execution and consumed no credits.

## 6. Local acquisition pipeline — Task 16 addendum (2026-12-13)

**Implemented and synthetic-tested only.** The [local CDSE acquisition
report](local_cdse_acquisition_pipeline.md) records the offline package in
`pilot/acquisition/`: approved workload constants, STAC/OData request builders and parsers,
a versioned manifest with revision pinning, the 20 GB cell guard, aggregate ledger, single-job
lock, retry budget, disk pre-check and a streaming downloader with range resume and checksum
enforcement. **58 new tests** were added; the suite now has **88 passing tests**.

| Finding | Consequence for readiness |
|---|---|
| **[I]** The approved AOIs, tile lists, inclusive windows and 13 cells are encoded and enforced by validation; `PILOT-LOK-2018-DRY` etc. cannot be replaced by another footprint or date. | Discovery and manifest are reproducible offline; no live search was run. |
| **[I]** The 20 GB cell cap, aggregate ledger, one-job lock and retry limit are executable controls, proven with temporary fixtures and a second OS process. | Blocker B has local code evidence, but **no provisioned filesystem quota and no runtime measurement**; it remains blocking. |
| **[I]** OData transfers whole-product ZIPs; CDSE S3 `eodata` exposes unpacked objects but needs SigV4 and a range reader, neither implemented. | A **full-product S1 staging decision** is still required: bounded scratch → clip → delete, an approved signed S3 object/range reader, or a COG/RTC fallback route. |
| **[I]** `eodata` S3 requires SigV4, which is not implemented. | Direct `s3://` download is not claimed; only a supplied HTTPS/presigned asset is accepted. |
| **[U]** Live catalogue field names, asset names, sizes and checksum availability are unverified. | First authorised catalogue response must confirm them before a manifest is pinned. |

The §1 G4 snapshot and pending sign-off are unchanged. No authentication test, catalogue
query, imagery download, processing, provider job or credit use occurred.

## 7. Bounded S3 access and storage enforcement — Task 17 addendum (2026-12-13)

**Implemented and synthetic-tested only.** The [Task 17
report](bounded_cdse_access_and_storage_controls.md) records the CDSE path-style SigV4 signer,
temporary-credential handling, HEAD metadata/revision checks, per-object range planning, a
bounded range reader and a credential-free provenance trace in `pilot/acquisition/s3.py`. It
also records the Sentinel-1 staging comparison and the hard-versus-application storage taxonomy.
**36 new tests** were added; the suite now has **124 passing tests**.

| Finding | Consequence for readiness |
|---|---|
| **[I]** SigV4 signing is implemented offline and checked against the AWS published `GET /` vector; `S3SigningTransport` accepts `s3://` only for `endpoint_kind="s3"`. | The code gap is closed, but **no signed request has been sent**; entitlement, key validity and object keys remain **Runtime-verified: no**. |
| **[I]** `S3RangeReader` requires `206`, validates `Content-Range`, refuses a `200` full body, supports `If-Match` and short-body resume, and accounts retried bytes. | A bounded read can now be attempted safely; the first authorised check is a HEAD and one small range, not a whole-product fallback. |
| **[I]** Peak-scratch estimation compares OData ZIP, S3 prefix and S3 ranges; bounded ranges are the required S1 route and a whole-product ZIP is only a separately approved fallback. | The S1 staging decision is recorded; the range route still needs COG_SAFE availability and a local RTC engine/DEM. |
| **[I]** `pilot/acquisition/enforcement.py` classifies NTFS quota, fixed-size VHDX and job objects and reports no provisioned hard disk control. | **Blocker B remains blocking**: application guards and job objects do not bound disk bytes; G4 is still pending. |
| **[U]** Product sizes, checksums, COG block layouts and actual GDAL byte usage are unverified. | Replace the illustrative staging assumptions with HEAD/catalogue values before any estimate is evidence. |

The §1 G4 snapshot and pending sign-off are unchanged. No credential value was read, no S3
token was generated, no socket was opened, and no quota, VHDX, mount point or disk setting was
created or modified.

## 8. Evidence sources (accessed 2026-12-11; Task 15 addendum 2026-12-12; Task 16 addendum 2026-12-13; Task 17 addendum 2026-12-13)

- Local Windows read-only storage, presence and Git index/ignore checks (§§1–2).
- Project: [approval register — prior G2 evidence](researcher_approval_register.md#30-access-test-results-2026-12-11),
  [Task 10 reconciliation](pre_pilot_documentation_reconciliation.md),
  [pre-pilot gate checklist](pre_pilot_gate_checklist.md),
  [acquisition verification](acquisition_readiness_verification.md),
  [approved manifest](../datasets/pilot_workload_manifest_proposal.md).
- Provider documentation: [CDSE S3 access](https://documentation.dataspace.copernicus.eu/APIs/S3.html),
  [CDSE terms](https://dataspace.copernicus.eu/terms-and-conditions),
  [ESA S1 product specification overview](https://sentiwiki.copernicus.eu/web/s1-products).
- Task 15 addendum (accessed 2026-12-12): [alternative platform assessment](alternative_platform_assessment.md)
  and its cited provider documentation (Earth Engine, CDSE quotas/openEO, Planetary Computer,
  Earth Search) plus local OS/cgroup/Slurm and cloud-budget sources.
- Task 16 addendum (2026-12-13): [local CDSE acquisition pipeline](local_cdse_acquisition_pipeline.md),
  `pilot/acquisition/` and `tests/test_acquisition_*.py` (offline fixtures only).
- Task 17 addendum (2026-12-13): [bounded CDSE access and storage controls](bounded_cdse_access_and_storage_controls.md),
  `pilot/acquisition/{s3,staging,enforcement}.py` and their offline tests; CDSE
  [S3 access](https://documentation.dataspace.copernicus.eu/APIs/S3.html),
  [quotas](https://documentation.dataspace.copernicus.eu/Quotas.html), AWS SigV4 request-signing
  documentation and Microsoft NTFS-quota/VHDX/job-object documentation cited there.
