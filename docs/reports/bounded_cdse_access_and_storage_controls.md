# Bounded CDSE Access and Storage Controls — Task 17

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018–2025)
**Task:** 17 — bounded S3 access, hard-storage analysis and the Sentinel-1 staging decision
**Date:** 2026-12-13
**Status:** **Offline implementation and synthetic tests only.** No authenticated CDSE or S3
request, token refresh, imagery download, provider job, processing run, quota provisioning or
disk modification occurred. Blocker B remains blocking and the first download is **not ready**.

| Label | Meaning in this report |
|---|---|
| **Implemented** | Code exists and is reachable from the package API. |
| **Synthetic-tested** | Exercised with fake transports, synthetic bytes and temporary directories. |
| **Documented** | Confirmed against public CDSE/AWS/Microsoft documentation listed in §13. |
| **Catalogue-verified** | Confirmed against a live CDSE catalogue response. **Not used.** |
| **Runtime-verified** | Confirmed by an authorised authenticated transfer. **Not used.** |

The approved 13-cell manifest, inclusive windows, both LOK tiles, 20,000,000,000-byte per-cell
limit, 260,000,000,000-byte derived aggregate and all prior methodology decisions are unchanged.

---

## 1. Decision summary

| Question | Task 17 position |
|---|---|
| Is SigV4 S3 access now implemented? | **Yes, offline.** `pilot/acquisition/s3.py` builds path-style CDSE URLs, SigV4 headers, temporary-credential handling, HEAD metadata, bounded range plans, a range reader with retry/resume and a credential-free provenance trace. |
| Has any signed request been sent? | **No.** No credential was read, no token generated, no socket opened. |
| Is a whole-product Sentinel-1 ZIP acceptable because the AOI is small? | **No.** A bounded S3 range route is now the required S1 path. A whole-product OData ZIP is only a separately approved fallback with bounded scratch → clip → delete and a within-limit estimate. |
| Is hard Windows storage enforcement provisioned? | **No.** The task classifies hard versus application controls and documents NTFS quotas, fixed-size VHDX and job objects. It does not create, resize or configure any of them. |
| Is runtime measurement specified? | **Yes.** §9 defines the metrics, sampling points, acceptance rules and stop conditions. It has not been executed. |
| Is the first download ready? | **No.** §10 lists the specific missing evidence and the smallest safe authorised sequence. |

---

## 2. What changed

| Path | Change | Evidence |
|---|---|---|
| [`pilot/acquisition/s3.py`](../../pilot/acquisition/s3.py) | CDSE path-style location, SigV4 signer, `S3SigningTransport`, HEAD metadata/revision checks, `ByteRange`/`RangePlan`, bounded `S3RangeReader`, retry/resume, transfer budget, provenance JSON. | **Implemented / Synthetic-tested** |
| [`pilot/acquisition/staging.py`](../../pilot/acquisition/staging.py) | Explicit peak-scratch estimator and Sentinel-1 route comparison/recommendation. | **Implemented / Synthetic-tested** |
| [`pilot/acquisition/enforcement.py`](../../pilot/acquisition/enforcement.py) | Hard-versus-application control taxonomy and readiness report. | **Implemented / Synthetic-tested** |
| [`pilot/acquisition/download.py`](../../pilot/acquisition/download.py) | `DownloadRequest` accepts `s3://` only for `endpoint_kind="s3"`; the OData path still requires HTTPS. | **Implemented / Synthetic-tested** |
| [`pilot/acquisition/auth.py`](../../pilot/acquisition/auth.py) | `CDSE_S3_*` names are treated as sensitive; values remain unread by presence checks. | **Implemented / Synthetic-tested** |
| [`tests/test_acquisition_s3.py`](../../tests/test_acquisition_s3.py), [`test_acquisition_staging.py`](../../tests/test_acquisition_staging.py), [`test_acquisition_enforcement.py`](../../tests/test_acquisition_enforcement.py) | 36 new offline tests in total, including the extended `s3://` downloader cases. | **Synthetic-tested** |

The full suite is **124 passing tests** (§11). No live object, key, bucket listing or catalogue
record was used.

---

## 3. CDSE S3 contract

### 3.1 Endpoint and object layout — **Documented**

- Default endpoint: `https://eodata.dataspace.copernicus.eu/`; an OTC-specific endpoint is
  `https://eodata.ams.dataspace.copernicus.eu/`. Access uses an S3-compatible HTTPS API.
- Access is **path-style**: the bucket is `eodata` and an object key appears after it, for
  example `https://eodata.dataspace.copernicus.eu/eodata/Sentinel-1/SAR/SLC/...`.
- The CDSE boto3 example uses `endpoint_url='https://eodata.dataspace.copernicus.eu'` and
  `region_name='default'`. The implementation therefore defaults to region `default`, service
  `s3`, and path-style URLs.
- Documented object prefixes include `Sentinel-1/SAR/SLC/<YYYY>/<MM>/<DD>/<PRODUCT>.SAFE/...`
  and `Sentinel-2/MSI/L2A/<YYYY>/<MM>/<DD>/<PRODUCT>.SAFE/...`.
- Sentinel-1 GRD is available packed or unpacked (IAD). A **COG_SAFE** unpacked variant with
  Cloud Optimized GeoTIFFs exists for the whole archive (IAD); original SAFE older than one year
  is Deferred Available Data (DAD).
- Compressed Sentinel-1 products are **not** accessible through S3. DAD cannot be ordered
  through OData, STAC or S3; only the Data Workspace can order it.
- The exact `eodata` keys for the pinned OBU/LOK/NGU products are **not verified**. They must be
  read from the first authorised catalogue/HEAD response, not guessed from these examples.

### 3.2 Temporary credentials — **Documented**

CDSE issues S3 access and secret keys through its S3 keys manager after login. The user chooses
an expiration date; the secret is displayed once and cannot be viewed again. The documentation's
boto3 example passes `access_id` and `secret` directly, and its scripted example deletes the
temporary key afterwards. Keys are therefore **temporary secrets**, not the account password and
not the existing `CDSE_USERNAME`/`CDSE_PASSWORD`/`CDSE_EMAIL` variables.

Task 17 adds `CDSE_S3_ACCESS_KEY`, `CDSE_S3_SECRET_KEY`, `CDSE_S3_SESSION_TOKEN` and
`CDSE_S3_EXPIRES_AT` as recognised sensitive names. Their presence was **not** checked and no
value was read. The implementation accepts credentials from an approved source; it does not
generate them.

### 3.3 SigV4 — **Documented / Implemented / Synthetic-tested**

The signer follows the AWS SigV4 canonical request:

1. canonical URI and sorted, URI-encoded query string;
2. lowercase, sorted canonical headers, including `host`, `range`, `x-amz-content-sha256`,
   `x-amz-date` and, for temporary credentials, `x-amz-security-token`;
3. signed-header list;
4. SHA-256 payload hash (`UNSIGNED-PAYLOAD` for S3 GET/HEAD);
5. credential scope `<YYYYMMDD>/<region>/s3/aws4_request`;
6. HMAC-SHA256 signing key and `Authorization: AWS4-HMAC-SHA256 Credential=..., SignedHeaders=...,
   Signature=...`.

The implementation is checked against the AWS published `GET /` example: the test asserts the
documented signature
`5fa00fa31553b73ebf1942676e86291e8372ff2a2260956d9b8aae1d763fbf31`. It also checks that a
range and a session token are included in `SignedHeaders`.

### 3.4 Transfer limits — **Documented, not local enforcement**

The public quota table shows **12 TB** per 30 days for immediately available data (IAD) and
**0.1 TB** for deferred data (DAD), with 20 MB/s per connection and four concurrent connections
for the relevant user class. After the monthly transfer limit, bandwidth drops to 1 MB/s and one
connection. These are provider throttles/quotas, not a local scratch cap and not an all-in
project ceiling. A small AOI does not make a whole-product transfer free or acceptable.

---

## 4. Credential handling and redaction

- `S3Credentials.__repr__` prints `access_key='[REDACTED]'`, `secret_key='[REDACTED]'`, token
  presence only and the expiry. Tests assert that neither key appears in the representation.
- `credentials_from_env` is an explicit runtime entry point; it is never called at import. It
  raises when keys are absent or the expiry is malformed rather than proceeding with empties.
- `S3Credentials.assert_valid` refuses an expired key before signing. Expiry is mandatory
  evidence at runtime: a key generated for a short window can expire between HEAD and range GET.
- The `Authorization` header necessarily contains the access-key ID (not the secret) and the
  signature. Headers must never be logged; `Redactor.mapping` already redacts `authorization`,
  `cookie`, `set-cookie`, `x-amz-security-token` and `x-auth-token`.
- The provenance trace records bucket, key, size, ETag/checksum, range digests and byte counts.
  It contains no credential, header or signed URL. Tests assert this.
- The existing `docs/literature/.env` is still ignored/untracked and its values were not read.
  There is no evidence that it contains S3 keys; it was previously confirmed to contain only the
  CDSE account names.

---

## 5. Object metadata and exact revision verification

`head_object` signs a `HEAD` and parses:

| Field | Use |
|---|---|
| `Content-Length` | Required object size; compared with the manifest size. |
| `ETag` | Revision token; normalised (quotes/weak prefix removed). |
| `x-amz-checksum-sha256` | Provider SHA-256, decoded from base64 to 64 hex characters when present. |
| `Last-Modified` | Human-readable revision evidence. |
| `x-amz-version-id` | Version evidence when the bucket exposes it. |
| `x-amz-meta-*` | Object metadata such as layout/COG markers. |
| `x-amz-storage-class` | Storage-class evidence. |

`S3ObjectMetadata.assert_matches(expected_size, expected_etag, expected_sha256)` raises a
revision error on any mismatch. A range GET carries `If-Match: <etag>`; a `412` is treated as a
changed revision, never silently retried.

**ETag caveat.** An ETag is not guaranteed to be the MD5 of the object; multipart uploads use a
different form. It is used as a revision token, not as the content checksum. Where CDSE supplies
`x-amz-checksum-sha256`, that is the checksum evidence; otherwise the per-range SHA-256 in the
trace is the integrity evidence. The product revision still comes from the pinned manifest
(product ID, processing baseline, acquisition date, S2 tile or S1 relative orbit). A matching
ETag alone is not proof that the scientific product revision is unchanged.

---

## 6. Bounded range access

### 6.1 Primitives — **Implemented / Synthetic-tested**

- `ByteRange(start, length)` is inclusive and validates non-negative integers and positive
  lengths.
- `plan_ranges(object_size, windows, cap_bytes, max_chunk_bytes)` sorts, coalesces and chunks the
  caller's byte windows, refuses a plan above the per-object cap, and **refuses a plan that
  covers the complete object** unless `allow_full_object=True` is explicitly set.
- `TransferBudget` counts actual streamed bytes, including retried bytes, and raises before an
  over-budget write.
- `S3RangeReader.fetch`:
  1. requires `206 Partial Content`;
  2. refuses `200 OK` as a full-body fallback before consuming it;
  3. validates `Content-Range` start, end and total against the HEAD size;
  4. writes to a seekable sink at absolute offsets, or to bounded memory;
  5. retries a transient status or transport error within `RetryPolicy.max_attempts`;
  6. verifies the body length and resumes a short body with a new range, within the same
     attempt budget;
  7. records per-range SHA-256, attempts and bytes read;
  8. attaches the HEAD size, ETag and provider checksum when `metadata=` is supplied;
  9. returns `S3ReadTrace`, which can be written atomically as credential-free JSON.

### 6.2 AOI-window planning — **Implemented, format-agnostic**

`plan_ranges` enforces a byte plan; it does **not** parse COG IFDs or JPEG2000 tile-parts. The
caller must derive byte windows from the actual object layout:

- For a COG, a windowed read maps to internal tiles/overviews plus headers and possibly
  masks/statistics. The block offsets, compressed block sizes and overview choice come from a
  bounded reader (for example GDAL's block API) and must be recorded.
- For a JP2, GDAL documents that virtual I/O exists but that network reads depend on the file
  layout. A windowed API call does not prove a windowed transfer or bounded decoding.
- For S1 COG_SAFE measurement GeoTIFFs, the AOI window plus terrain/geolocation halo maps to
  COG blocks. Calibration, noise, geolocation and orbit annotations are small separate objects
  that can be read whole within an explicit ancillary budget.

The planner's guarantee is therefore **negative and enforceable**: it refuses an over-cap plan,
a plan outside the object, and a complete-object plan. It cannot prove that GDAL issued only
those ranges; only the runtime `Content-Range` trace can. This distinction is the reason the
first authorised check is a HEAD and a single small range, not a "windowed read" assumed to be
bounded.

### 6.3 S2 and S1 application

- **Sentinel-2.** If the live STAC response advertises per-band assets, the bounded path can
  request only B02/B03/B04/B08/B11/B12/SCL. This remains **Catalogue-verified: no**. If it does
  not, a whole-asset read may be required; that is a separate staging decision, not an
  assumption hidden inside a window call.
- **Sentinel-1.** COG_SAFE is documented for GRD. The range reader can fetch VV/VH measurement
  windows and small annotation objects. It does **not** perform RTC. GRD is detected ground-range
  data; COG packaging does not terrain-correct it. A qualified local RTC engine, GLO-30 DEM
  identity and orbit/geolocation handling are still required (blocker A).

---

## 7. Windows storage enforcement: hard versus application

| Control | Enforcement point | Hard limit? | Bounds disk spill? | Status |
|---|---|---|---|---|
| `CellStorageGuard` | Application code before each write | No | No | **Implemented / Synthetic-tested** |
| `AggregateLedger` | Application code and JSON ledger | No | No | **Implemented / Synthetic-tested** |
| `ScratchMonitor` | Read-only directory measurement | No | No | **Implemented / Synthetic-tested** |
| `SingleJobLock` | Cooperative OS file lock | No | No | **Implemented / Synthetic-tested** |
| NTFS per-user disk quota | Windows filesystem | **Yes** | **Yes, for that user/volume** | **Not provisioned** |
| Fixed-size VHDX scratch volume | Virtual disk capacity | **Yes** | **Yes, inside that volume** | **Not provisioned** |
| Windows Job Object memory/process limits | Windows kernel job object | **Yes for memory/processes** | **No for disk bytes** | **Not provisioned** |
| CDSE monthly quota/throttle | Provider | No (throttle) | No | Documented only |

### 7.1 Why application checks are not enforcement

The guards account bytes in the cooperating process. They can be bypassed by:

- a second process or a library worker that writes without calling the guard;
- a decoder, GDAL cache, PAM sidecar, temporary copy or crash dump outside the cell directory;
- a process crash between the write and the ledger update;
- a retry or tool that writes to `%TEMP%` or the current directory.

They fail closed only on the code path that uses them. They are necessary accounting and
detection controls, but they are not a filesystem boundary.

### 7.2 NTFS per-user quotas

Windows can enforce a per-volume, per-user disk quota. Once the user reaches the limit, further
writes fail; the user's quota-aware free-space view also shrinks. This is a real filesystem
limit for that user on that volume. Limitations for this pilot:

- it is **per user and per volume**, not per cell; all processes of the same user share it;
- it requires administrator provisioning and a decision about which account runs the job;
- it does not by itself confine a library that writes to another volume;
- it does not replace a per-cell accounting ledger, because a single quota cannot distinguish
  cell 1 from cell 7.

A dedicated low-privilege execution user with a 20,000,000,000-byte quota on a dedicated scratch
volume would be a defensible hard control, but it was **not** created or tested here.

### 7.3 Fixed-size VHDX

A fixed-size virtual disk gives a capacity bound independent of the application: the mounted
volume cannot exceed its size, and a fixed VHDX allocates its full backing file immediately
rather than growing unexpectedly. It still requires administrator provisioning, a mount point,
a filesystem format, and redirection of `TEMP`/`TMP`, GDAL temporary paths and every sidecar to
that volume. A dynamic VHDX or a volume that is not the actual scratch path would not provide
the same evidence. No VHDX was created, mounted, resized or formatted.

### 7.4 Job objects and process isolation

Windows Job Objects can enforce `JOB_OBJECT_LIMIT_PROCESS_MEMORY`, `JOB_OBJECT_LIMIT_JOB_MEMORY`
and `JOB_OBJECT_LIMIT_ACTIVE_PROCESS`, and can kill processes when the job closes. That is a hard
bound on memory and process count, not on bytes written to disk. I/O rate-control information can
throttle bandwidth, but a rate limit is not a total-byte cap. Job objects are therefore useful
for isolating the RTC/GDAL workers and preventing process sprawl, but they do not close the
storage blocker.

### 7.5 Required provisioning evidence (not performed)

Before a run can claim hard storage enforcement, a separately authorised operation must:

1. provision a dedicated scratch volume (fixed-size VHDX or dedicated NTFS quota) with a usable
   allocation at or below 20,000,000,000 bytes;
2. redirect `TEMP`, `TMP`, GDAL temporary/cache paths and all cell writes to it;
3. prove refusal with a non-cooperating writer that ignores the application guard;
4. prove that a library temporary cannot escape to an unmetered volume;
5. record the provisioned capacity, mount point, quota identity and date;
6. measure actual peak bytes and cleanup at runtime.

Without those steps, blocker B stays blocking even though the code guards are tested.

---

## 8. Sentinel-1 staging decision

### 8.1 Options compared

| Route | What is transferred | Full product? | AOI-bounded? | Main remaining requirement |
|---|---|---|---|---|
| OData ZIP | Whole-product archive, streamed to bounded scratch, extracted, clipped, deleted | **Yes** | No | Separate approval for whole-product staging; within-limit peak estimate; cleanup proof |
| S3 prefix | Every needed unpacked object under the SAFE prefix | **Yes** | No | Signed access; still a whole-product object download |
| S3 ranges / COG_SAFE | Only the AOI windows and small annotations | **No** | **Yes** | Signed range reader, COG_SAFE keys, RTC engine, GLO-30 DEM, runtime range trace |

### 8.2 Peak-scratch estimator

`pilot/acquisition/staging.py` computes:

```
peak = ceil(safety_factor × (
    route_transfer_bytes
  + clipped_output_bytes
  + working_bytes          # decode/warp/RTC scratch
  + dem_bytes
  + orbit_bytes
))
```

where `route_transfer_bytes` is the archive plus selected objects for OData ZIP, selected
objects for an S3 prefix, or the planned ranges for bounded access. The safety factor covers
allocator overhead, temporary copies and retries; it is not a substitute for measurement.

**Illustrative only — not measured.** The following uses `illustrative_assumptions()`:
archive 1.2 GB, unpacked product 2.4 GB, selected objects 1.0 GB, range reads 50 MB, clipped
output 50 MB, working copies 200 MB, DEM 100 MB, orbit 10 MB, safety factor 1.25.

| Route | Estimated peak | Within 20 GB? |
|---|---:|---|
| OData ZIP | 3.20 GB | Yes |
| S3 prefix | 1.70 GB | Yes |
| S3 ranges / COG_SAFE | 0.51 GB | Yes |

These numbers are **synthetic placeholders**, not product measurements. They demonstrate the
comparison logic and the order of magnitude; the first authorised HEAD must replace every input.
The fact that all three fit is not an approval: the ZIP route still downloads a whole product,
and the range route still lacks RTC/DEM qualification.

### 8.3 Decision

**Adopt bounded S3 range access as the required Sentinel-1 staging path. Do not approve a
whole-product OData ZIP as the default merely because the AOI is small.** A whole-product ZIP is
a fallback only with:

- a separate explicit approval for whole-product staging;
- a HEAD- or catalogue-derived estimate below 20,000,000,000 bytes including archive, selected
  objects, working copies, DEM/orbit and retries;
- bounded scratch, clip-before-retain and verified deletion;
- a runtime peak-byte and cleanup trace.

The range route is not yet runnable. It requires, in order:

1. an authorised S3 HEAD on one pinned S1 COG_SAFE object, confirming entitlement, key validity,
   object key, size, ETag/checksum and annotation objects;
2. one authorised small range GET (for example one COG block plus one annotation), confirming
   `206`, `Content-Range`, `If-Match`, per-range digest and no full-body fallback;
3. confirmation that the pinned 2018 products are available as COG_SAFE IAD (the original SAFE
   may be DAD, and DAD cannot be ordered through S3/STAC/OData);
4. a qualified local RTC engine that reads the bounded VV/VH windows and annotations and applies
   calibration, noise handling, geocoding and terrain correction with the pinned GLO-30 DEM;
5. a recorded DEM identity, vertical handling and peak estimate;
6. approval of the per-object byte caps and the full runtime measurement plan.

If steps 1–5 fail, the decision is **stop and report**, not "download the whole ZIP and hope it
fits". The 20 GB ceiling and the small-AOI justification do not authorise a whole-product
transfer.

---

## 9. Runtime measurement plan (not executed)

The plan measures evidence; it is not an enforcement mechanism. A provisioned hard control (§7)
must exist before the measurements mean anything.

### 9.1 Pre-run record

- fresh G4 free/total snapshot for the actual staging and scratch volumes;
- provisioned hard-control identity, capacity and mount point;
- pinned manifest version and exact product revisions;
- HEAD metadata for every object (size, ETag, checksum, last modified);
- planned `ByteRange` list and per-object cap for every range read;
- expected peak from `staging.peak_estimate` and the stop threshold;
- credential expiry and a no-secret confirmation.

### 9.2 Metrics and sampling

| Metric | Source | When | Acceptance |
|---|---|---|---|
| `downloaded_bytes` | Sum of actual response bodies from the downloader/range trace, including retries | Per object and per cell | ≤ per-object cap and ≤ planned cell transfer |
| `peak_scratch_bytes` | `directory_bytes` over the cell, scratch, `TEMP`/`TMP` and redirected GDAL paths | At least every 1 s during staging and at every stage boundary | < 20,000,000,000 bytes; approaching it is a finding |
| `peak_process_memory` | Windows `GetProcessMemoryInfo` peak working set / private usage, or `Get-Counter '\Process(...)\Working Set - Peak'` for each child | Per process and per stage | Within the approved memory budget; no unexplained child growth |
| `temp_growth` | `directory_bytes(TEMP)` delta attributable to the job, plus redirected GDAL paths | Before/after each stage and periodically | No unaccounted growth outside the bounded volume |
| `per_cell_retained` | Logical and physical bytes in the cell directory after each stage | After clip and after cleanup | ≤ 20 GB and no retained full-product archive |
| `cleanup_effectiveness` | Directory bytes and file count before/after deletion; residual list | After every cleanup | Returns to the expected baseline; no orphan `.part`, archive or cache |
| `download_volume` | Sum of `Content-Length`/range bytes and retry bytes | Per cell | Matches the plan within the declared margin |
| `range_contract` | 206 count, `Content-Range` checks, full-body refusals, `412` count | Per object | Every read is 206 and matches the plan; any 200 is a stop |
| `open_files`/handles | OS process counters | Periodic | No unbounded growth; one window at a time |

### 9.3 Sampling method without new packages

- Python: the existing `directory_bytes` and `shutil.disk_usage`; a small sampler can record
  timestamp, cell bytes, scratch bytes, temp bytes and free bytes.
- PowerShell (read-only): `Get-Process`, `Get-Counter`, `Get-PSDrive`, `fsutil volume
  diskfree`/`fsutil quota query` only if the operator already has the required rights.
- No package installation, no environment change, no disk provisioning.

### 9.4 Stop conditions

Stop immediately, retain the trace and report if:

- peak scratch reaches 20,000,000,000 bytes or the next stage is forecast to exceed it;
- any full-body `200` is offered for a range request;
- a checksum, ETag, size or `Content-Range` check fails;
- download volume exceeds the per-object or per-cell plan;
- a temporary file appears outside the bounded volume;
- cleanup leaves an archive, `.part` or unexplained residual;
- memory or process count exceeds the approved budget;
- credentials expire or a request is refused for entitlement reasons.

No retry may be used to work around a cap, a checksum failure, a revision change or a scope
violation. A stopped run is a valid finding.

---

## 10. First-download readiness

**Recommendation: not ready.** The code path is ready for a small authorised metadata/range
test, but a real imagery download must wait for the following, in order.

| # | Required evidence | State |
|---|---|---|
| 1 | Separate explicit authorisation for authenticated S3 access (HEAD only first) | **Not given** |
| 2 | S3 key generation/storage under an approved local procedure; presence without values | **Not verified** |
| 3 | One authorised HEAD confirming entitlement, key, object path, size, ETag/checksum | **Not performed** |
| 4 | One authorised small range GET confirming 206, `Content-Range`, `If-Match`, digest | **Not performed** |
| 5 | Live catalogue field/asset mapping and per-band S2 availability | **Catalogue-verified: no** |
| 6 | Pinned S1 COG_SAFE availability (especially 2018 IAD vs DAD) | **Not verified** |
| 7 | Qualified local RTC engine and GLO-30 DEM identity | **Not established** |
| 8 | Provisioned hard storage control (quota or fixed VHDX) and refusal test | **Not provisioned** |
| 9 | Fresh G4 measurement and researcher acceptance | **Pending** |
| 10 | Frozen runtime plan, byte caps and stop thresholds | **Documented only** |

The smallest safe sequence after approval is: **HEAD one object → one small range → one
annotation → a disposable quota/VHDX refusal test → fresh G4 → RTC/DEM qualification → a bounded
cell pilot.** No whole-product ZIP is part of that sequence unless separately approved.

---

## 11. Test evidence

`python -B -m unittest discover -s tests` → **124 tests pass**. Task 17 adds **36 tests**:

| Area | Cases covered |
|---|---|
| SigV4 | AWS published `GET /` vector; range and session-token signing; expiry refusal; redacted `repr`. |
| Location | CDSE path-style URL; region default; traversal, scheme and bucket refusal; `s3://` mapping; HTTPS passthrough. |
| Metadata | HEAD size/ETag/checksum/metadata parsing; size/ETag/checksum mismatch; missing length; signed HEAD. |
| Ranges | Coalescing and chunking; cap refusal; full-object refusal; out-of-object refusal; seekable sink; in-memory cap; 200 refusal; transient-status retry and exhaustion; short-body resume; wrong `Content-Range`; `412`; retry-byte budget; HEAD metadata attached to the trace; metadata/revision mismatch refusal; credential-free trace. |
| Staging | Route ordering; safety factor; invalid assumptions; explicit full-product flags; range recommendation only with all prerequisites; RTC blocker; over-limit block. |
| Enforcement | Application controls are not hard; hard controls present but unprovisioned; job object is not disk enforcement; readiness flips only when a hard control is provisioned; blocker reporting. |

What the tests do **not** prove: real entitlement, key validity, object keys, CDSE checksum
availability, COG/JP2 block layout, GDAL's actual byte usage, Windows quota/VHDX behaviour,
RTC/DEM processing, peak scratch, cleanup or transfer speed. Those are runtime evidence.

---

## 12. Reproduction

```powershell
python -B -m unittest discover -s tests
python -B -m unittest tests.test_acquisition_s3 tests.test_acquisition_staging tests.test_acquisition_enforcement tests.test_acquisition_download
```

No command in this report contacts CDSE, AWS, Microsoft or any provider.

---

## 13. Sources

**CDSE**
- [S3 access](https://documentation.dataspace.copernicus.eu/APIs/S3.html) — endpoint, path-style
  examples, temporary keys, object prefixes, compressed-product limits.
- [Quotas and limitations](https://documentation.dataspace.copernicus.eu/Quotas.html) — 12 TB
  IAD, 0.1 TB DAD, 20 MB/s, four connections, post-limit 1 MB/s.
- [Sentinel-1 data collection](https://dataspace.copernicus.eu/explore-data/data-collections/sentinel-data/sentinel-1)
  — GRD packed/unpacked, COG_SAFE, DAD behaviour, S3 compressed-product exclusion.

**AWS**
- [Create a signed AWS API request](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_sigv-create-signed-request.html)
  — canonical request, string to sign, signing key.
- [Request signature examples](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_sigv-examples.html)
  — the `GET /` worked example used by the test.

**Microsoft**
- [Manage virtual hard disks](https://learn.microsoft.com/en-us/windows-server/storage/disk-management/manage-virtual-hard-disks)
  — fixed-size VHDX.
- [Job objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects) — memory
  and process limits.

**Project**
- [Local CDSE acquisition pipeline](local_cdse_acquisition_pipeline.md)
- [Resource enforcement plan](pilot_resource_enforcement_plan.md)
- [Clip-safe route specification](clip_safe_route_implementation_specification.md)
- [Pre-pilot blocker register](pre_pilot_blocker_register.md)
- [Infrastructure readiness update](pre_pilot_infrastructure_readiness_update.md)
- [Decision log](decision_log.md)
