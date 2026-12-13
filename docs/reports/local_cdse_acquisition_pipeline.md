# Local CDSE Acquisition Pipeline - Task 16

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018–2025)
**Task:** 16 — reproducible, resource-controlled local CDSE acquisition
**Date:** 2026-12-13
**Status:** **Implemented and synthetic-tested only.** No authenticated catalogue request,
imagery download, staging, processing, provider job or credit consumption occurred.

This report describes the offline acquisition package added in `pilot/acquisition/` and the
tests in `tests/test_acquisition_*.py`. It does not authorise execution and does not close
blocker B. Every evidence claim uses one of the labels below.

| Label | Meaning in this report |
|---|---|
| **Implemented** | Code exists and is reachable from the package API. |
| **Synthetic-tested** | Exercised by offline fixtures with fake transports and temporary directories. |
| **Catalogue-verified** | Confirmed against a live CDSE catalogue response. **Not used — no query was sent.** |
| **Authentication-verified** | Confirmed with real credentials or a token. **Not used — no auth test was run.** |
| **Download-verified** | Confirmed with a real product transfer. **Not used — no imagery was downloaded.** |
| **Runtime-verified** | Confirmed under an authorised pilot run with measured resources. **Not used.** |

---

## 1. Scope and boundary

Task 16 implements the local CDSE acquisition stage: discovery-contract builders, a pinned
manifest, local resource controls, and a streaming downloader with resume and integrity checks.

The following were **not** done, by instruction:

- no authenticated catalogue search, token request or authentication test;
- no real imagery download, staging, clipping or processing;
- no openEO or other provider job, no credit use;
- no national acquisition or processing;
- no change to AOIs, years, seasons, tiles, dates, footprints, methodology or gates.

Credential handling was limited to **variable names**. `docs/literature/.env` was inspected for
key names only (`CDSE_USERNAME`, `CDSE_PASSWORD`, `CDSE_EMAIL`); no value was read, printed,
logged, copied or committed. The workspace `.env` and the openEO refresh-token cache were not
opened.

---

## 2. Architecture

```
approved workload (workload.py)
        │
        ▼
catalogue requests ──► response parsing ──► duplicate/overlap checks
 (catalog.py)             (catalog.py)              (catalog.py)
        │
        ▼
pinned manifest ──► identity version ──► verification against a later response
 (manifest.py)          (manifest.py)                (manifest.py)
        │
        ▼
resource admission ──► streaming download ──► checksum/size verification
 (resources.py)            (download.py)                (resources.py)
```

| Module | Responsibility | Evidence |
|---|---|---|
| `pilot/acquisition/workload.py` | Approved 3 AOIs, tile lists, season windows and the 12 + 1 cells. | **Implemented / Synthetic-tested** |
| `pilot/acquisition/auth.py` | Presence-by-name discovery, secret redaction, logging filter. | **Implemented / Synthetic-tested** |
| `pilot/acquisition/catalog.py` | STAC and OData request builders, response parsers, duplicate/overlap and cell selection. | **Implemented / Synthetic-tested** |
| `pilot/acquisition/manifest.py` | Versioned entry schema, identity hash, revision pinning, replay and drift verification. | **Implemented / Synthetic-tested** |
| `pilot/acquisition/resources.py` | 20 GB cell guard, aggregate ledger, disk pre-check, scratch monitor, one-job lock, retry budget, integrity helpers. | **Implemented / Synthetic-tested** |
| `pilot/acquisition/download.py` | Streaming OData/S3-asset transfer, range resume, partial recovery, checksum enforcement. | **Implemented / Synthetic-tested** |

Imports perform no I/O beyond loading module constants. The live transport
(`UrllibTransport`) is constructed only if a caller explicitly builds it and invokes
`download`; the tests never do.

---

## 3. Discovery contract

Approved inputs are copied from the [AOI proposals](../datasets/pilot_aoi_proposals.md) and the
[workload manifest](../datasets/pilot_workload_manifest_proposal.md); the code refuses any
other AOI, tile, year, season or window.

| Item | Implemented contract |
|---|---|
| AOIs | OBU, LOK, NGU bounding boxes exactly as approved. |
| Tiles | OBU `T32NMM`; LOK `T32NKP` + `T31NHJ`; NGU `T32PPV`. LOK keeps both tiles. |
| Windows | DRY 1 Jan–31 Mar; WET 1 Jul–31 Oct of 2018 or 2025, inclusive last day. |
| Query bounds | STAC `datetime` and OData `ContentDate/Start` use the day after the last approved day as an exclusive bound. |
| Products | Sentinel-1 IW GRD and Sentinel-2 L2A only. |
| Identity | Exact product ID, exact processing baseline/revision, acquisition date, S2 tile and S1 relative orbit. |
| Sizes | Per-asset and summed size when every asset reports one; otherwise `null`, never guessed. |
| Duplicates | Repeated IDs are reported; conflicting revisions for one ID are refused. |
| Overlaps | Same collection + date + tile (S2) or orbit (S1) grouped; LOK's two tiles stay separate. |

STAC body construction and OData URL construction are **Implemented / Synthetic-tested**. The
endpoint strings (`https://stac.dataspace.copernicus.eu/v1/search` and the OData Products
endpoint) come from the project record; the exact OData filter syntax is **not**
Catalogue-verified and must be checked on the first authorised request.

The parsers accept the field spellings used by CDSE STAC and OData records (for example
`s2:mgrs_tile`, `grid:code`, `processing:baseline`, `processingBaseline`, `tileid`,
`relativeOrbitNumber`, `file:size`, `checksum:multihash`). They fall back to the product ID for
the MGRS tile. They preserve `unknown` as a revision marker at parse time, but the manifest
refuses to pin it.

---

## 4. Manifest and identity

`AcquisitionEntry` pins exactly what will be requested:

| Field | Rule |
|---|---|
| `cell_id` | Must be one of the 13 approved cells. |
| `mission` / `product_type` | `SENTINEL-1`/`GRD` or `SENTINEL-2`/`L2A`. |
| `acquisition_date` | ISO date inside the approved inclusive cell window. |
| `product_id` | Non-empty, exact catalogue identifier. |
| `revision` | Exact baseline; empty or `unknown` is rejected. |
| `tile` | Required S2 MGRS tile from the cell's approved list; forbidden for S1. |
| `relative_orbit` | Required `RNNN` for S1; optional for S2. |
| `size_bytes` | Non-negative integer or `null`. |
| `endpoint` | `http(s)://` or `s3://` URL. |
| `integrity` | `sha256:<64 hex>` or `md5:<32 hex>`, or `null` when the catalogue supplies none. |
| `status` | `proposed`, `reserved`, `downloading`, `downloaded`, `verified`, `failed` or `cancelled`. |

The **identity version** is SHA-256 over the canonical JSON of every entry's fields excluding
`status`. Entry order does not change it. `write_manifest` stores `schema_version`,
`manifest_version` and the entries atomically; `read_manifest` recomputes the version and
rejects a tampered file.

`verify_manifest` compares a pinned manifest with a later catalogue result and reports
**missing**, **changed** and **extra** entries. A changed revision is never accepted as a
renamed product: `assert_manifest_unchanged` raises and the caller must stop or obtain a new
approval. `replay_entries_consistent` checks that `PILOT-LOK-2025-DRY-R2` names the same
products and revisions as `PILOT-LOK-2025-DRY`.

Evidence: **Implemented / Synthetic-tested**. No manifest has been built from a live response.

---

## 5. Local resource controls

| Control | Implementation | Limit |
|---|---|---|
| Per-cell staging | `CellStorageGuard` accounts bytes before writing and recomputes from disk after cleanup. | `20,000,000,000` bytes |
| Aggregate acquired volume | `AggregateLedger` persists committed bytes, holds a reservation during transfer and refuses overrun. | `13 × 20,000,000,000 = 260,000,000,000` bytes (derived planning bound, not researcher-approved as a transfer cap) |
| Scratch monitoring | `ScratchMonitor` measures directory bytes and fails when over the cell limit. | 20 GB default |
| Pre-download disk check | `check_disk_space` requires the remaining bytes plus explicit headroom before the transport opens. | caller-supplied |
| One active job | `SingleJobLock` uses exclusive-create flags (`O_CREAT` + `O_EXCL`) and a PID record; a second process is refused. | one |
| Retries | `RetryPolicy` and the downloader's attempt loop stop at `max_attempts`; default is two attempts in the download path. | caller-supplied |
| Partial recovery | A `.part` file is resumed with a `Range` request; the server must return `206` with a matching `Content-Range`. | — |
| Integrity | SHA-256 (or MD5 when the catalogue supplies it) verified before the partial is renamed; mismatch deletes the partial. | — |
| Cleanup | `cleanup_partial` removes a failed partial; the cell guard is recomputed and the unused aggregate hold released. | — |

Important limits of these controls:

- They bound the **local** route only. A CDSE monthly quota or 1 MB/s throttle is not local
  enforcement and does not bound anything here.
- The aggregate ledger records **bytes transferred**, while the cell guard records **bytes
  retained**. A checksum failure can therefore leave the aggregate total higher than the bytes
  on disk. That is deliberate and conservative.
- A crashed process can leave a stale lock file and up to one chunk of unledgered partial data.
  An operator must inspect and remove the stale lock; the cell guard recomputes from disk on
  the next run. This is a fail-closed limitation, not an automated recovery.
- These controls do not confine libraries that create temporaries outside the cell directory.
  A real run still needs the quota/VHDX control described in the
  [resource plan](pilot_resource_enforcement_plan.md).

Evidence: **Implemented / Synthetic-tested**, including a second OS process proving the lock
cannot be bypassed by a cooperating client.

---

## 6. Download path and the bounded-access question

`DownloadRequest` accepts an HTTPS asset URL and an endpoint kind (`odata` or `s3`). The
downloader:

1. checks the aggregate reservation and free disk space;
2. opens the transport and streams fixed-size chunks to `<destination>.part`;
3. accounts every chunk against the cell guard and aggregate ledger;
4. on a short or transient failure, keeps the partial and resumes with `Range`;
5. on completion, verifies size and checksum, then renames the partial atomically.

Non-2xx, non-resume and over-length responses are refused. A server that ignores the resume
range is refused rather than silently restarted.

**Bounded access finding.** The downloader streams bytes, not whole products in memory, but an
OData product download is a **whole-product archive**: S2 L2A and S1 GRD are delivered as ZIPs.
CDSE S3 `eodata` instead exposes **unpacked** product objects, so per-object or range-backed
access is architecturally possible, but it requires SigV4 signing and a range-capable reader;
neither is implemented here. Therefore:

- The OData ZIP path requires a full-product staging decision for every product it is used for
  (S1 and, unless asset-level access is established, S2).
- If CDSE STAC advertises per-band S2 assets, the bounded path can request only the needed
  assets. **This is unverified** and must be checked on the first authorised catalogue access.
- S1 GRD has no AOI-windowed OData equivalent; either a whole ZIP is streamed to bounded
  scratch, clipped and deleted, or a signed S3 object/range reader is implemented and approved
  (or the fallback COG/RTC route is chosen).

**S3 mapping.** `s3_https_url` maps a bucket/key to a virtual-hosted HTTPS URL. CDSE's `eodata`
bucket requires SigV4 signing, which is **not implemented**. The downloader therefore accepts
an `s3` request only when the caller supplies an already-valid HTTPS asset or presigned URL.
Claiming direct `s3://` support without signing would be wrong.

Evidence: **Implemented / Synthetic-tested**. **Download-verified: no.**

---

## 7. Test evidence

`python -B -m unittest discover -s tests` → **88 tests pass** (30 existing + **58 new**). All
new tests are offline and use temporary directories and fake transports.

| Area | Cases covered |
|---|---|
| Credentials | Names-only discovery; no value in the presence report; unknown/absent names; redaction of text, headers and URL query parameters; logging filter. |
| Discovery | STAC body and OData URL shape; approved bbox and window; invalid bbox/window/collection; STAC and OData parsing; tile fallbacks; duplicate and revision-conflict handling; overlap grouping; LOK dual-tile selection; missing LOK tile reporting; inclusive last-day boundary. |
| Manifest | Window/tile/orbit validation; unknown revision rejection; order-independent version; status excluded from identity; duplicate entry rejection; replay consistency; missing/changed/extra drift; atomic round-trip; tampered version rejection. |
| Resources | Exact per-cell cap; recompute from disk; aggregate persistence and overrun; reservation release; unbounded accounting; insufficient disk; scratch limit; second lock in-process and from another process; retry budget; checksum match/mismatch; partial cleanup. |
| Download | Streaming and checksum; resume with `Range`/`206`; retry after a short stream; checksum mismatch cleanup; interrupted download bounds; per-cell abort mid-stream; aggregate refusal before transport; disk refusal before transport; complete-partial adoption; S3 URL mapping and `s3://` rejection; credential redaction in debug logs. |

The test suite does not prove catalogue field names, checksum availability, transfer speed,
provider resume behaviour, real product sizes or disk headroom. Those remain runtime evidence.

---

## 8. First-download readiness

| Condition | State |
|---|---|
| Approved AOIs, windows, tiles and 13 cells encoded | ✅ **Implemented / Synthetic-tested** |
| Manifest schema, identity and revision refusal | ✅ **Implemented / Synthetic-tested** |
| 20 GB cell guard and aggregate ledger | ✅ **Implemented / Synthetic-tested** |
| Single-job lock and retry budget | ✅ **Implemented / Synthetic-tested** |
| Resume, size and checksum enforcement | ✅ **Implemented / Synthetic-tested** |
| Live catalogue field mapping and asset names | ❌ **Catalogue-verified: no** |
| Live checksum values and sizes | ❌ **Catalogue-verified: no** |
| Credential/token flow exercised | ❌ **Authentication-verified: no** |
| Real transfer, resume and provider headers | ❌ **Download-verified: no** |
| Full-product S1 staging decision recorded | ❌ **Open** |
| G4 free-space re-measure and sign-off | ❌ **Pending** |
| Separate execution authorisation | ❌ **Not given** |

**First-download readiness: not ready.** The local code path is ready to be tested against a
small authorised catalogue response, but a real download must wait for execution authorisation,
the S1 staging decision and a fresh G4 measurement.

---

## 9. Blockers and gate impact

- **Blocker A (clip-safe routes):** no change. The downloader supplies bounded local bytes but
  does not implement clipping, RTC, DEM handling or grid alignment.
- **Blocker B (enforceable resources):** **still blocking.** Task 16 makes the 20 GB cell cap,
  aggregate accounting, single-job admission, retry bound and disk pre-check *local code*, and
  proves them on synthetic fixtures. It does not provision a filesystem/VHDX quota, does not
  measure real peak bytes and does not create a provider-enforced all-in cap. Cloud execution
  remains blocked.
- **Blocker C:** no change.
- **G4:** unchanged; the Task 11 snapshot still needs an execution-time re-measure.
- **G5:** the 20 GB ceiling now has executable local guards, but only synthetic evidence.
- **G9/G10:** unchanged; no national work.

---

## 10. Reproduction

```powershell
python -B -m unittest discover -s tests
python -B -m unittest tests.test_acquisition_catalog tests.test_acquisition_manifest tests.test_acquisition_resources tests.test_acquisition_download tests.test_acquisition_auth
```

No command in this report contacts CDSE.

---

## 11. Sources

- [Pilot AOI proposals](../datasets/pilot_aoi_proposals.md)
- [Pilot workload manifest](../datasets/pilot_workload_manifest_proposal.md)
- [Resource enforcement plan](pilot_resource_enforcement_plan.md)
- [Alternative platform assessment](alternative_platform_assessment.md)
- [Clip-safe route specification](clip_safe_route_implementation_specification.md)
- CDSE STAC and OData endpoints as recorded in the project documents (no live query in Task 16).
