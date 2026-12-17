# Task 23 — Paired-route comparison (PILOT-OBU-2018-DRY): controlled stop before submission

**Status: STOPPED BEFORE SUBMISSION under the frozen credit stop conditions.** No openEO
job was created, submitted or started, no synchronous request was made, **0 of the 500
pilot credits were consumed**, and no local decode/export ran. Authentication and backend
verification succeeded, the frozen inputs were re-verified, and route feasibility was
inspected read-only — but the CDSE backend cannot produce a defensible pre-submission cost
estimate, and no provider-side control can bound or reliably reconcile spend against the
500-credit hard ceiling. Both are recorded stop conditions, so the comparison was **not**
run and is **not** claimed.

Baseline commit: `f018031` (`Complete the G7 observation stack for the first pilot cell
(Task 22)`), which equalled `origin/main` with a clean working tree at start.

Prepared against the frozen [paired comparison specification](paired_route_comparison_specification.md)
(§6 credits/stop conditions, §7 preconditions), the [resource enforcement plan](pilot_resource_enforcement_plan.md)
(§1 "Before any submission"), the [gate checklist](pre_pilot_gate_checklist.md) §2 rule
("Unknown bounds or credit balance block job submission") and the
[blocker register](pre_pilot_blocker_register.md) B row.

## 1. Starting state and frozen-input verification

| Check | Result |
|---|---|
| Remote | `origin` = `https://github.com/001lowizi/nigeria-freshwater-dynamics-2018-2025.git` |
| HEAD | `f018031c1ad40224daf8878ac8c9f1d6c0d939e9` = `origin/main`, branch `main` |
| Working tree | Clean at start (`git status --porcelain` empty) |
| Credentials file | `.env` present, gitignored, no tracked `.env` anywhere (`git ls-files` empty) |

Every WindowContract digest in specification §3 was recomputed from the committed files and
matched — **verified, never regenerated**:

| Digest | Pinned value (spec §3) | Recomputed | Result |
|---|---|---|---|
| Workload manifest (`pilot_workload_manifest_proposal.md`) | `4b496f880aea465e…a38d24` | same | PASS |
| Feature recipe subset (canonical JSON of frozen parts) | `45223384f2258976…7cbfd` | same | PASS |
| `pilot/scoring.py` | `fcee774cc77ac0d4…d9f60` | same | PASS |
| `ENGINEERING_CONFIGURATION_SHA256` | `c072ee6532ded06…8f191` | same | PASS |
| Stack manifest (`task22_PILOT-OBU-2018-DRY_stack.json`) | `7cff3847cc6011ce…fcca7` | same | PASS |
| Comparator `pilot/agreement.py` (recorded at specification time) | `19f420002cbb5841…e548f` | same | PASS |

Guard state read before anything else (precondition §7.3): `data/aggregate_ledger.json`
= **469,671,606 bytes** (unchanged from Task 22), **no** `data/single_job.lock` present,
free disk 134,463,508,480 bytes. The storage guards are application-level accounting only;
**no hard filesystem cap exists on this host** (unchanged, still recorded as such).

## 2. Authentication and backend (no secrets printed or stored)

- Client: researcher-approved root venv, `openeo` **0.55.1** (recorded in `requirements.txt`
  and the decision log), Python 3.10.11.
- Method: non-interactive OIDC refresh from the existing local token cache only
  (`%APPDATA%\openeo-python-client\refresh-tokens.json`, never read, never printed), with
  the device-code fallback bounded to 5 s so no browser flow could start. Result:
  **`Authenticated using refresh token.` — AUTH OK.**
- Backend verified: **Copernicus Data Space Ecosystem openEO API**, API version **1.2.0**,
  backend id `copernicusdataspaceecosystemopeneoapi-0.75.0a1.dev20261206+492`, currency
  **credits**. `GET /me` → 200 (account described; personal identifiers and token material
  not reproduced in this report).
- `GET /jobs` (authenticated) → **`count = 0`**: no jobs exist on the account.

No token, password, refresh token or client secret was printed, logged, written to any file
in the repository, or committed.

## 3. Route feasibility observed (free, read-only — `GET /processes` only)

To satisfy precondition §7.5 as far as possible without charge, the backend's process
catalogue (147 processes) was inspected:

- `sar_backscatter` exposes `coefficient` with **`gamma0-terrain`** in its enum and an
  **`elevation_model`** parameter (collection-id) → γ° convention and **DEM identity are
  controllable at graph level**, as specification §2 requires.
- `load_stac` present → exact pinned product revisions can be loaded by URL/ID;
  `mask`, `aggregate_temporal`, `resample_cube_spatial`, `merge_cubes`, `ndvi` and the
  arithmetic set are present. There is **no built-in `ndwi`/`mndwi` process** — the frozen
  index formulas would be built from arithmetic nodes (graph construction, not a
  methodology change).
- **No job, graph submission or sync request accompanied this inspection.** The full
  process graph and its options checksum (precondition §7.5) remain *unbuilt* — they belong
  to a future authorised execution task, after the credit controls below are satisfied.

## 4. Credit estimation — what was attempted and what was found

Specification §6 requires a recorded cost estimate and `estimate + consumed ≤ 500`
**before any submission**. Every available method was attempted:

| # | Method | Exact result |
|---|---|---|
| A | Provider estimate endpoint `GET /jobs/{job_id}/estimate` (the standard openEO estimation route, exposed by `openeo` 0.55.1 as `BatchJob.estimate`) | **`[501] FeatureUnsupported: Feature not supported. (ref: r-2612172236534ca8931a0afbcffd103b)`** — the feature does not exist on this backend (probed with a syntactically valid dummy id; 501, not 404) |
| B | Backend self-description: the **21 advertised endpoints** from `GET /` | Routes exist for `/jobs`, `/jobs/{id}`, `/results`, `/logs`, `/process_graphs`, `/me`, `/credentials/oidc`, … — **no estimate route, no billing/balance/credits route of any kind** |
| C | Documented CDSE cost factors ([credit usage](https://documentation.dataspace.copernicus.eu/APIs/openEO/credit_usage.html), [controlled pilot design §6](controlled_pilot_design.md)) | Only **fixed** components are known: batch startup/storage **2 credits/job**, sync request **7 credits** (flat, *before* compute — not a cap). The variable components (mb-s, CPU-s) depend on runtime, which the provider states is **"not trivial to determine without running the job"**, and the conversion factors are **"subject to change, as it is determined by the backend"** |
| D | Area arithmetic from the documented 10 ha example (8.2 credits) | **Forbidden and unusable as a bound:** the design doc records "credits per km² per composite — must be measured, **never extrapolated from the 10 ha example**" (risk R23), and the gate checklist adds "the illustrative average does not bound a job". For the record, the cell grid is 251,275 × 400 m² = **100.51 km² (≈10,051 ha)**, ≈1,005× the example; naive linear scaling would imply ≈8,200 credits — i.e. the only available area arithmetic *exceeds* the 500-credit ceiling while simultaneously being explicitly disallowed as an estimate |
| E | Request-level `budget` field (present in openEO API 1.2 and in `Connection.create_job(budget=…)`) | CDSE's [Job configuration](https://documentation.dataspace.copernicus.eu/APIs/openEO/job_config.html) documents **only CPU/memory `job_options` — no `budget` parameter and no per-job credit ceiling**. The enforcement plan already records that `budget`, job settings and estimates "do not establish an aggregate ceiling", and verifying any enforcement would require launching a test job — explicitly forbidden ("No test job may be launched to discover whether the cap works"; "never submit speculative jobs to discover cost") |
| F | Workload composition | At minimum one batch job for the openEO route run; specification §5 row 6 (determinism) requires the route run repeated from identical inputs, i.e. most plausibly **≥2 billable runs**, plus any export splits. Per-job and total cost therefore indeterminate even in structure |

**Estimate: NOT AVAILABLE — no defensible per-job or total upper bound exists.** The only
known quantities are fixed costs (2 credits/batch job, 7 credits/sync); the compute
component cannot be bounded before execution by any non-speculative means, and the provider
itself states it cannot be. Recording any other number would be speculation, which §6
forbids ("do not submit 'to see what it costs'").

## 5. Prior consumption and remaining budget

| Quantity | Value | Evidence |
|---|---|---|
| Prior openEO credit consumption | **0 credits** | Live authenticated `GET /jobs` → `count = 0` (this task); repo records agree: Tasks 20/21/22 reports ("0 of 500 credits used"), decision log, approval register §3.0/§3.1 ("zero credits consumed") |
| Project ceiling | **500 credits hard aggregate, no top-up** (gate G6) | Gate checklist G6, specification §6 |
| Remaining budget (project accounting) | **500 of 500 credits (0 % used)** | 500 − 0 |
| Provider-side balance | **Not readable** | No billing/balance endpoint on the backend (§4 B); CDSE publishes balance only in the Algorithm Plaza web UI. Recorded as *unknown*, never as zero — consistent with reconciliation item U5 |

Reconciliation of estimate vs actual: **not possible** — there is no actual consumption to
reconcile (0 jobs), and no estimate exists to compare against the ceiling. The required
check `estimate + consumed ≤ 500` therefore **cannot be evaluated**, which is itself the
stop.

## 6. Overrun prevention and detection — second independent stop

| Control | Status |
|---|---|
| Provider-enforced ≤500 allowance | **None.** CDSE grants an unrelated 10,000-credit monthly allowance with no project sub-cap (enforcement plan §1; blocker B) |
| Enforceable per-job maximum | **None documented** (§4 E) |
| API-readable balance for post-job reconciliation | **None** (§4 B) — balance is web-portal only |
| Local ledger / single-job lock | Application-level only; **explicitly not a provider-enforced cap**, and it cannot bound a charge already accepted by the backend |
| Detection between sequential jobs | Would rest on post-hoc job `usage` metrics (CPU/memory/duration) converted with factors the provider marks *subject to change*, with no posted-credit endpoint to verify against — **not a reliable reconciliation path for a hard ceiling** |

This independently fires the recorded stop condition "no reliable way to prevent/detect
budget overrun before further jobs" and the gate §3.1 rule ("the guard cannot bound new
spend → prevent further submissions").

## 7. Stop determination

Stopped **before submission**, with all jobs left unsubmitted, because:

1. **Credit estimation is unavailable/ambiguous/without a defensible upper bound** (§4) —
   primary stop condition of this task and the frozen §6 rule.
2. **No reliable way to prevent or reconcile budget overrun before further jobs** (§6) —
   corroborating stop condition; blocker B's closure evidence (provider-documented
   non-overrunning allowance or enforceable all-in per-job maxima) does not exist.

Authentication (§2) succeeded and prior consumption is zero, so those conditions did **not**
fire; the ceiling arithmetic itself is untestable only because the estimate is missing.

## 8. Boundaries respected

- No openEO job created, submitted, started, cancelled or repeated; no sync request; no
  process graph posted; **0 credits consumed** (account job list still `count = 0`).
- Only `PILOT-OBU-2018-DRY` was considered. **No** OBU 2025 acquisition/processing, **no**
  Lokoja/Nguru/other AOI, **no** national acquisition, processing, classification, change
  mapping or publication claim.
- No frozen input, digest, threshold, formula or methodology was changed; no workload was
  silently expanded; no retries or wider fetches.
- No credential value printed, logged or committed; inspection scripts lived in the system
  temp directory, not the repository. Application-level storage guards are **not** a hard
  filesystem quota (unchanged statement).

## 9. G7 tolerance status — all seven rows (nothing evaluated, nothing fabricated)

The G7 rows need **both** routes' decoded payloads. With the openEO route not executed,
no agreement metric can be computed; local-only values are not substitutes.

| # | Metric | Frozen threshold | Observed | Pass/Fail | Provenance / uncertainty |
|---|---|---|---|---|---|
| 1 | Observation-inventory parity | = 0 difference | **Not evaluated** | Not determined | Needs openEO-route counts; no payload exists |
| 2 | Valid-mask agreement | ≥ 99 % | **Not evaluated** | Not determined | Same |
| 3 | Index parity (NDWI/MNDWI/NDVI) | median \|Δ\| ≤ 0.02 and ≥ 95 % within ±0.05 | **Not evaluated** | Not determined | Same |
| 4 | Class agreement (`compare_classes`) | ≥ 98 % | **Not evaluated** | Not determined | No `PairedOutputs` can be built without the openEO `ClassOutput` |
| 5 | Change agreement (`compare_changes`) | ≥ 95 % | **Deferred (phase 2)** | Not determined | Requires `PILOT-OBU-2025-DRY` on both routes; cell does not exist — **not fabricated** |
| 6 | Determinism | Identical payload SHA-256 and metrics on repeat | Local route: byte-identical re-run already evidenced (Task 22 double-run, ledger Δ0). **openEO route: not evaluated** | Not determined for the pair | openEO repeat run is one of the unbudgeted billable runs (§4 F) |
| 7 | Provenance | 100 % | Local route: 60/60 records verified, 0 exclusions (Task 22). **openEO route: none** → pair-level 100 % **not met** | Not determined for the pair | No openEO source IDs, graph checksum, DEM evidence or handoff digests exist |

Exclusions/errors: none to report — no comparison ran, so there are no pixel supports,
error rows or uncertainty bands to publish. Sentinel-1 information-resolution and
±3-pixel co-registration limits stand unchanged; any future outputs remain
`engineering_only`, not validated products.

## 10. Checks run for this documentation change

- Full test suite: `python -B -m unittest discover -s tests -q` → see §11 summary below.
- Secret scan over the tracked diff: no token/password/refresh-token/secret material; only
  environment-variable *names* and public identifiers.
- Full `git diff` reviewed for unintended changes, credentials and oversized files; only
  documentation files changed; no temp files, no `.env`, no data outputs committed.

## 11. Blockers and the next research gate

- **Blocker B (enforceable resources) — now with live evidence:** the backend's estimate
  route returns **501 FeatureUnsupported**, the API advertises **no billing/balance route**,
  and CDSE's job-configuration documentation contains **no budget/credit ceiling parameter**.
  B remains **blocking**; the register is updated with this evidence.
- **Blocker A:** still no *executed* openEO route — researcher permission for this task was
  granted, but the run stopped at the credit controls before any submission.
- **Next research gate (unchanged, researcher-controlled):** B's closure evidence as
  written in the register — provider documentation or written confirmation, specific to this
  account/backend, of a non-overrunning pilot allowance at or below 500 credits or
  documented enforceable all-in per-job maxima covering success, failure, timeout,
  cancellation, retries and cancel tails, **plus** a reconciliation path for posted charges
  (API-readable balance or billing record). Only after that, plus a defensible cost estimate,
  does the paired comparison for `PILOT-OBU-2018-DRY` become executable. No part of this
  report authorises it.

**Reported state at stop:** estimate = *unavailable (no defensible bound)*; method =
*provider estimate endpoint (501), endpoint enumeration, documented fixed factors, forbidden
area extrapolation ruled out*; prior consumption = *0 credits*; remaining budget = *500 of
500 (project), provider balance unread*; jobs = *none submitted*; G7 = *no row evaluated;
row 5 deferred*.
