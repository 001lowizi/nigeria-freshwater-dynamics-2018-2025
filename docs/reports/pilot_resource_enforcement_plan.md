# Pilot Resource Enforcement Plan - Tasks 13-14, 16-17

**Date:** 2026-12-12; Task 16 addendum 2026-12-13; Task 17 addendum 2026-12-13;
Task 23 credit-control addendum 2026-12-17.
**Decision: NOT READY.** No backend
guarantee has been established that limits total openEO charges for this pilot to **500
credits**. Keep submission disabled. The approved **20 GB peak per cell** and workload remain
binding. No account check, quota change, scratch provisioning, job submission or billing
operation was performed **through Task 17**. Task 23 then performed an authenticated,
read-only account check (`GET /me`, job list `count = 0`), a backend endpoint enumeration and
a `GET /jobs/{id}/estimate` probe that returned **501 FeatureUnsupported**, plus read-only
process inspection — still **no job submission, no sync request and no billing operation
(0 credits)** — and stopped before submission exactly as this plan requires
([report](task23_paired_route_comparison_controlled_stop.md)).

## 1. What can enforce a limit

| Control type | Available evidence | Implication for this pilot |
|---|---|---|
| Provider-enforced pilot ceiling | The public material reviewed in Task 14 establishes no non-overrunning project allowance applicable to this pilot. Organisation administration describes credit distribution; the federation contract describes central usage accounting. | No evidence of a hard aggregate guard. Require an applicable provider confirmation of its enforced scope and settlement terms. |
| Entitlements and concurrency quotas | CDSE documents a general monthly credit allowance (typically 10,000, resetting monthly) and up to two concurrent batch jobs per account in the public guide. Account, balance and entitlements were not inspected. | The published quota does not enforce this pilot's **500 credits** or **one active job**. A low account balance is not evidence of no overrun, renewal or other bills. |
| Provider request-level controls | openEO API 1.2 defines `budget` in backend currency and describes possible rejection or partial results. CDSE documents CPU/memory settings without a verified all-in bound for the actual request. | `budget`, job settings and estimates do not establish an aggregate ceiling. Require evidence of applicable enforced bounds across success, timeout, cancellation, failure and provider-side retries. |
| Client-side controls | A single dispatcher with an exclusive persistent lock and a reserving ledger can deny duplicate or over-budget launches. This is a design; no dispatcher or live ledger is deployed. | Gate every authorised call before submission and disable automatic retries. This cannot cap an accepted job's charges or prevent other clients using a shared identity. |
| Monitoring and alerts | Usage, job state, cancel acknowledgement and local size telemetry can be observed if separately authorised. | Monitoring detects departures; cancellation may leave charges or a posting delay. Neither protects the hard cap. |
| Retrospective billing | CDSE documents the billing view and charge components, including a fixed batch startup/storage cost (currently two credits). | Reconcile the invoice/posted amounts with each held reservation, including canceled/error jobs. No estimate or apparent unused balance may substitute for reconciliation. |

**Before any submission:** require a provider-enforced pilot allowance at or below 500 with
no overflow, automatic top-up or reset that expands the pilot, plus an enforceable maximum per
job; alternatively require documented, enforceable all-in per-job ceilings whose aggregate
with every other billable action cannot exceed 500. Confirm the evidence applies to the actual
entitlement/backend and covers startup, compute, storage, outputs/transfers if billable, and
cancellation and delayed charges. If any component is unbounded, neither alternative is met.
No test job may be launched to discover whether the cap works.

For closure, record provider evidence tying the hard restriction to the participating backend,
account/project, currency/credit conversion and lifetime of this pilot. Verify denial when an
admission would exceed the restriction even with simultaneous requests, and that no path can
charge an unbounded external account. For equivalent per-job ceilings, the admission/hold
mechanism must serialise every in-scope charge and prevent bypass; creating and starting a job,
an uncertain submission and a retry cannot receive untracked allowances. A guard that stops
compute but permits a cancellation or storage tail beyond the ceiling is insufficient.

## 2. Credit reservation and one active job

Use a dedicated pilot dispatch path and exclusive use of its authorised account context for the
pilot. Check that no other operator, client, synchronous process, schedule or pending request can
bypass the lock. Disable automatic submission, HTTP replays of job mutations, resubmits and
budget top-ups. Provider retries or speculative execution must fit the same enforced charges.

Use decimal credit arithmetic. Before staging any billable request, verify available balance
with separate permission and reconcile the ledger. Let `S` be posted charges, `H` the unposted
portion of committed worst-case charges, and `F` the sum of verified maxima for all remaining
approved actions not yet reserved. Require **`S + H + F ≤ 500`** and an all-in enforced maximum
for the next job within the verified available balance net of outstanding unreflected holds.
Include preflight, setup/storage or egress where billable, entry 13 and any separately approved
retry in these amounts. An unknown is a stop, not zero. Move the next job's maximum from `F`
to `H` atomically under the lock before sending it; do not double-count it.

- Treat submission with unknown outcome, queued, running and cancel-pending as **active**.
  Keep the lock and reservation through verified terminal state and reconciliation of its
  charges. If the client loses its response, retain the hold; reconcile the job identity rather
  than submit again. On a restart, restore the persisted state before any further action.
- Move each newly posted charge from `H` to `S` once, using its reconciled billing reference.
  Release unused hold only when all charges have settled. Do not release it on a cancel
  acknowledgement or unposted terminal job. Stop on unknown job state, inability to reconcile,
  cap reach, forecast breach, or lack of a guard. Report under [G6/G8](pre_pilot_gate_checklist.md);
  do not change the cap.

## 3. Peak staging and scratch control

**Inspected in Task 14:** the byte ceiling, workspace design and ledger are documented. The
repository has no quota provisioning, quota-confined route writer, scratch pre-write guard or
deployed dispatcher. Synthetic diagnostic tests do not exercise disk capacity. No workload
peak or new G4 free-space measurement was taken.

**Proposed mechanism, not provisioned:** put all per-cell staged work under a dedicated
filesystem quota or approved fixed-size scratch volume (e.g. Windows fixed-size VHDX), with
usable allocations bounded by **20,000,000,000 bytes** and no unmetered spill. Use one cell at
a time. Attribute retained and downloaded outputs, halos, decoded chunks, warp/RTC scratch,
cache files and partial attempts to the cell. Account for both routes' files when co-resident.
Retained outputs from earlier cells also subtract from available drive space; moving a live
cell's data elsewhere does not make it free staged capacity. Use [R1/G4](pre_pilot_gate_checklist.md#4-pre-execution-rechecks-not-performed-by-this-checklist)
to measure actual staging and scratch headroom before execution.

Require a pre-write reserve for worst-case uncompressed chunks, temporary copies, output and
metadata before opening each stage. Redirect process temp and sidecar paths to the bounded
workspace; constrain worker/decoder count and both GDAL and range caches. Measure logical
staged bytes as well as physical use (compressed/sparse allocations and backing files differ).
If a library can create uncontrolled temporaries, cannot be confined, or would escape the
quota, stop before using it. Monitor peak size for evidence, not enforcement. Validate refusal
of an over-reservation and an attempted spill using a small disposable quota with non-research
fixtures before any authorised run. A configured disk or polling alone does not certify G5.

**Task 16 status (2026-12-13): partially mechanised, not provisioned.** The
[local acquisition report](local_cdse_acquisition_pipeline.md) records an executable package
that enforces the per-cell cap (`CellStorageGuard`), persists aggregate accounting
(`AggregateLedger`, `13 × 20,000,000,000` bytes), refuses a second job (`SingleJobLock`,
including from another OS process), bounds retries (`RetryPolicy`), checks disk before the
transport opens (`check_disk_space`), resumes partials with `Range`, and verifies size and
checksum before renaming. All of this is **synthetic-tested only**. It is not a filesystem
quota, does not confine library temporaries outside the cell directory, and has no runtime
peak-byte or G4 evidence. The provisioned VHDX/quota and pre-write reservation remain
requirements, not completed controls.

**Task 17 status (2026-12-13): taxonomy recorded, still not provisioned.** The
[Task 17 report](bounded_cdse_access_and_storage_controls.md#7-windows-storage-enforcement-hard-versus-application)
separates application accounting (`CellStorageGuard`, `AggregateLedger`, `ScratchMonitor`,
`SingleJobLock`) from hard controls (NTFS per-user quota, fixed-size VHDX) and process isolation
(Windows Job Objects). `pilot/acquisition/enforcement.py` records that no hard disk control is
provisioned and that job objects cap memory/processes, not disk bytes. A dedicated low-privilege
user with a 20,000,000,000-byte NTFS quota, or a fixed-size VHDX of the same usable size, is a
candidate hard control; neither was created, mounted, resized or formatted. Before a run, redirect
`TEMP`/`TMP`, GDAL temporary/cache paths and all cell writes to the bounded volume, then prove
refusal with a non-cooperating writer and measure actual peak bytes and cleanup. The runtime
measurement plan is in the [Task 17 report](bounded_cdse_access_and_storage_controls.md#9-runtime-measurement-plan-not-executed).

## 4. Resource ledger template

**Copy before a future authorised run.** `—` means unknown/unfilled, never zero. The ledger
starts blocked. Record one run ID, backend/account context without secrets, approved manifest
and configuration digests, guard evidence and date, balance, drive/quota and G4 signature.
Record non-cell shared charges separately and include them in `S/H/F` (not another cell).

| # | Approved cell ID | Job/hold reference | Remaining all-in max (credits) | Held/unposted (credits) | Posted (credits) | Peak staged bytes (both routes) | Disposition / evidence |
|---|---|---|---|---|---|---|---|
| 1 | `PILOT-OBU-2018-DRY` | — (no job created) | — (no enforceable max exists: estimate 501, no billing route) | 0 | 0 | 993,471,042 (local route, Tasks 20-22; 0 new in Task 23) | Task 23 2026-12-17: **stopped before submission**; estimate unavailable, balance not API-readable; 0 of 500 credits ([report](task23_paired_route_comparison_controlled_stop.md)) |
| 2 | `PILOT-OBU-2018-WET` | — | — | — | — | — | Pending |
| 3 | `PILOT-OBU-2025-DRY` | — | — | — | — | — | Pending |
| 4 | `PILOT-OBU-2025-WET` | — | — | — | — | — | Pending |
| 5 | `PILOT-LOK-2018-DRY` | — | — | — | — | — | Pending |
| 6 | `PILOT-LOK-2018-WET` | — | — | — | — | — | Pending |
| 7 | `PILOT-LOK-2025-DRY` | — | — | — | — | — | Pending; include any authorised paired preflight |
| 8 | `PILOT-LOK-2025-WET` | — | — | — | — | — | Pending |
| 9 | `PILOT-NGU-2018-DRY` | — | — | — | — | — | Pending |
| 10 | `PILOT-NGU-2018-WET` | — | — | — | — | — | Pending |
| 11 | `PILOT-NGU-2025-DRY` | — | — | — | — | — | Pending |
| 12 | `PILOT-NGU-2025-WET` | — | — | — | — | — | Pending |
| 13 | `PILOT-LOK-2025-DRY-R2` | — | — | — | — | — | Pending; exact replay of 7 |

Keep an append-only event line per stage/job: `cell / route / stage / UTC time / event / local
request ID / provider job ID if assigned / enforced all-in maximum and evidence / reservation
delta / state / charge components and settlement reference / reserved and measured bytes /
decision`. Summarise each cell from the event lines. Verify aggregate credit arithmetic and
that every cell independently satisfies the byte ceiling; summing peaks across sequential
cells is not the per-cell check.

**Event line (append-only), Task 23:** `PILOT-OBU-2018-DRY / openEO / pre-submission credit
check / 2026-12-17 UTC / estimate-unavailable / local request id n-a / provider job id none /
enforced all-in maximum: none exists (estimate route 501 FeatureUnsupported, ref
r-2612172236534ca8931a0afbcffd103b; no billing route advertised) / reservation delta H=0 S=0 /
state stopped-before-submission / charges none / reserved and measured bytes 0 / decision:
do not submit - unknown bounds and unreadable balance block submission (gate checklist §2);
0 of 500 credits consumed`.

**Sources (accessed 2026-12-12):** [CDSE openEO overview and concurrency](https://documentation.dataspace.copernicus.eu/APIs/openEO/openEO.html),
[credit usage and billing](https://documentation.dataspace.copernicus.eu/APIs/openEO/credit_usage.html),
[CDSE quotas](https://documentation.dataspace.copernicus.eu/Quotas.html),
[Plaza organisation administration](https://documentation.dataspace.copernicus.eu/Applications/PlazaDetails/ManageOrg.html),
[federation accounting](https://documentation.dataspace.copernicus.eu/APIs/openEO/federation/backends/contract.html),
[job configuration](https://documentation.dataspace.copernicus.eu/APIs/openEO/job_config.html),
[openEO API 1.2](https://api.openeo.org/1.2.0/),
[GDAL cache configuration](https://gdal.org/en/stable/user/configoptions.html) and
[Windows fixed-size virtual disks](https://learn.microsoft.com/en-us/windows-server/storage/disk-management/manage-virtual-hard-disks).
