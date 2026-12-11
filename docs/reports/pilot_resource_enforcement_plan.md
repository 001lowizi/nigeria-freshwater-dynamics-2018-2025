# Pilot Resource Enforcement Plan — Task 13

**Date:** 2026-12-12. **Decision: NOT READY.** No backend guarantee has been established that
limits total openEO charges for this pilot to **500 credits**. Keep submission disabled. The
approved **20 GB peak per cell** and workload remain binding. No account check, quota change,
scratch provisioning, job submission or billing operation was performed.

## 1. What can enforce a limit

| Control type | Available evidence | Implication for this pilot |
|---|---|---|
| Provider account/concurrency controls | CDSE documents a general monthly credit allowance (typically 10,000) and up to two concurrent batch jobs per account in the public guide. The actual account, balance and entitlements were not inspected. | The published allowance and job limit do not enforce **500 credits** or **one active job**. An account balance is not a pilot ceiling. |
| Provider per-job controls | openEO API 1.2 defines a `budget` field in backend currency and describes possible rejection or partial results. CDSE documents CPU/memory settings, not a verified all-in charge bound for this account. | Do not rely on `budget`, graph estimates, fixed overhead alone, or resource settings. Require provider evidence of what is enforced **before launch**, in credits, across success, timeout, cancellation, failure and provider-side retries. |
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

## 4. Resource ledger template

**Copy before a future authorised run.** `—` means unknown/unfilled, never zero. The ledger
starts blocked. Record one run ID, backend/account context without secrets, approved manifest
and configuration digests, guard evidence and date, balance, drive/quota and G4 signature.
Record non-cell shared charges separately and include them in `S/H/F` (not another cell).

| # | Approved cell ID | Job/hold reference | Remaining all-in max (credits) | Held/unposted (credits) | Posted (credits) | Peak staged bytes (both routes) | Disposition / evidence |
|---|---|---|---|---|---|---|---|
| 1 | `PILOT-OBU-2018-DRY` | — | — | — | — | — | Pending |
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

**Sources (accessed 2026-12-12):** [CDSE openEO overview and concurrency](https://documentation.dataspace.copernicus.eu/APIs/openEO/openEO.html),
[credit usage and billing](https://documentation.dataspace.copernicus.eu/APIs/openEO/credit_usage.html),
[job configuration](https://documentation.dataspace.copernicus.eu/APIs/openEO/job_config.html),
[openEO API 1.2](https://api.openeo.org/1.2.0/),
[GDAL cache configuration](https://gdal.org/en/stable/user/configoptions.html) and
[Windows fixed-size virtual disks](https://learn.microsoft.com/en-us/windows-server/storage/disk-management/manage-virtual-hard-disks).
