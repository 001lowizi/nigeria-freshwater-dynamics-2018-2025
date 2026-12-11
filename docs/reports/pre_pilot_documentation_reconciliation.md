# Pre-Pilot Documentation Reconciliation

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018–2025)
**Task:** 10 — reconcile the CDSE/openEO access, credential and `.env` statements across the
pre-pilot documentation
**Date:** 2026-12-11
**Status:** Documentation audit only. **No authentication test, token request or other
credential operation was performed for this task** (the only prior test is the G2-approved one
of the same date, already recorded in [approval register §3.0](researcher_approval_register.md)).
No imagery was downloaded, no processing run, no credits consumed, no pilot executed.

**Task 11 update:** this report preserves the Task 10 audit. Use the
[infrastructure readiness update](pre_pilot_infrastructure_readiness_update.md) for current
presence checks, five-state access evidence and the secure relocation proposal. The workspace
`.env` already exists; do not overwrite or merge it by default. The
[gate checklist](pre_pilot_gate_checklist.md) records G1 approval and G4 pending sign-off.

**Evidence classes:** **[V] Verified evidence** · **[I] Interpretation** · **[R] Recommendation**
· **[U] Unresolved** · **[A] Researcher approval required**.

**Companion deliverables:** [AOI scientific review](aoi_scientific_representativeness_review.md) ·
[Sentinel-1 methodology decision note](sentinel1_methodology_decision_note.md) ·
[pilot workload manifest proposal](../datasets/pilot_workload_manifest_proposal.md)

---

## 1. Documents audited and method

| Document | Audited for |
|---|---|
| [researcher_approval_register.md](researcher_approval_register.md) | CDSE token status, openEO auth status, `.env` location claims, credential inventory |
| [pre_pilot_gate_checklist.md](pre_pilot_gate_checklist.md) | G2/G3 evidence lines, gate-rule pending set, R5 repository-clean check |
| [acquisition_stage_risk_updates.md](acquisition_stage_risk_updates.md) | §7 Task 9 cross-reference (access-approval state) |
| (cross-check) [decision_log.md](decision_log.md) | Task 9 outstanding-decisions table vs the access-test entry |

**Method — existing evidence only.** All findings below come from (a) the documents
themselves, (b) git state (`ls-files`, `check-ignore`, `status`), (c) file **presence** checks
(`Test-Path` — key names and values were *not* read), and (d) the already-recorded G2 test
results of 2026-12-11. The openEO token-cache path was obtained from the installed client's
own source (`openeo.rest.auth.config`, path constant only) and its file checked for
**existence and size only** — contents never read. No credential value appears anywhere in
this document.

---

## 2. Contradictions found and their resolutions

Eleven inconsistencies were identified. Each was **resolved by a targeted factual edit** to
the affected document (history preserved: no decision, approval or measurement was altered —
only stale status text was corrected, and every change is recorded here).

| # | Location | Statement as found (stale/contradictory) | Resolution applied |
|---|---|---|---|
| **C1** | Register header (Status line) | "No authentication was attempted, no credentials were requested or read…" — written before the G2 test, contradicts §3.0 of the same document | Header now records that no authentication had been attempted *at writing* and points to §3.0 for the subsequently approved single test; "no datasets downloaded, no processing" unchanged |
| **C2** | Register §3.1, CDSE route row | "openEO still pending its OIDC device login (§3.0)" | Replaced with "openEO login completed 2026-12-11 (§3.0)" |
| **C3** | Register §3.1, openEO route row | "**account entitlement not verified**" | Replaced with: authenticated account access **verified** (`AUTH_OK`, job list `count=0`, zero credits consumed); **remaining credit balance not yet read** — to be confirmed at gate recheck **R2** against the 500-credit cap. (Account existence ≠ credit entitlement; the distinction is now explicit) |
| **C4** | Register §3.1, credential inventory paragraph | "**Not present:** any `CDSE_USERNAME`/`CDSE_PASSWORD`, any openEO account token… the two routes the pilot actually depends on are the ones still missing… **No key has been tested**" | Replaced with the current inventory (presence only): CDSE credentials **present** in `docs/literature/.env` (email used as username); openEO session established via OIDC with refresh token cached **outside** the repo (§4 below); NASA/Earthdata still absent; CDS/EWDS/WEkEO keys present but **untested**; CDSE + openEO **tested 2026-12-11 under G2** |
| **C5** | Register §3.2, binding rule 3 | "The repository … **contains no `.env` file**; credentials live outside the repository (workspace root `.env`)… This must remain true" — contradicted by the researcher-placed `docs/literature/.env` | Rule restated to match reality: the repository must contain no **tracked or staged** `.env`; the actual state (file present inside the working tree, **ignored and untracked**, verified) is recorded, workspace-root consolidation re-recommended |
| **C6** | Register §3.3 | "That test… is complete for CDSE; **openEO awaits the researcher's browser login**" | Replaced: test complete for **both** routes — CDSE token + asset entitlement, openEO OIDC login `AUTH_OK` |
| **C7** | Gate checklist, gate rule (§ intro) | "**Items 1–4 are currently pending**" | Replaced: **G1 and G4 pending**; G2–G3 signed 2026-12-11; items 5–10 set and re-checked at gate time |
| **C8** | Gate checklist, G2 evidence cell | "openEO **pending device-code login**" | Replaced: "openEO OIDC device login **`AUTH_OK`** + authenticated job list `count=0` (zero credits consumed)" |
| **C9** | Risk updates §7, row 2 | "**Pending (G2)** — no authentication or credential test performed" | Replaced: "**Signed 2026-12-11 (limited scope)** — one credential/access test performed; CDSE token + asset entitlement verified; openEO login verified (register §3.0); no imagery downloaded, zero credits consumed" |
| **C10** | Decision log, Task 9 outstanding-decisions table | "**G1–G4** (AOI approval, access approval, credential provisioning, disk measurement) **remain pending**" | Replaced: "**G1 and G4 remain pending; G2 and G3 were signed on 2026-12-11** (access test, see below)" — the document's own access-test entry had already contradicted this line |
| **C11** | Gate checklist, recheck **R5** | "Confirm repository is clean and **contains no `.env` or credential material**" — literally impossible while G3 documents `docs/literature/.env` | Restated to the enforceable form: no `.env` or credential material is **tracked or staged** (`git ls-files` empty); any local `.env` must remain untracked and ignored, and the move to the workspace root remains the recommended end-state |

**[I]** Root cause: Task 9's registers were written *before* the G2 test of the same day, and
the test results were appended (correctly) but the pre-test status lines were not all swept.
Nothing indicates a disagreement about *decisions* — only stale *status* text.

**[V] Verification of the applied edits:** after editing, a re-read confirms the three audited
documents + decision log now state one consistent story: G2 signed (limited scope), G3 signed,
both routes verified, zero credits consumed, pilot not authorised, G1/G4 pending.

---

## 3. Access status — the five states that must not be conflated

Per Task 10 §7, separated strictly (all evidence: register §3.0, 2026-12-11):

| Route | 1. Access route verified | 2. Authentication verified | 3. Account entitlement verified | 4. Imagery **asset access** verified | 5. Imagery **actually downloaded** |
|---|---|---|---|---|---|
| **CDSE** (OData + asset) | **[V] yes** — catalogue/STAC anonymous 200; token endpoint live | **[V] yes** — password grant → 200, 30-min token (never printed) | **[V] yes** — asset `HEAD` returns **200 with token, 401 without** = download entitlement proven | **[V] yes** (HEAD only, content-length visible) | **[V] NO — 0 bytes.** HEAD requests only |
| **openEO** (`/openeo/1.2`) | **[V] yes** — API, `/collections`, `/credentials/oidc` → 200 | **[V] yes** — researcher device-code + PKCE login, `AUTH_OK`, job list retrieved | **[U] partial** — account active and API-authorised (job list `count=0`); **credit balance never read** (planned at gate R2) | **[U] no** — no authenticated asset/process fetch was performed | **[V] NO — no job ever run; zero credits consumed** |
| **CDS / EWDS** | keys present in workspace-root `.env` (presence only) | **[U] untested** | **[U] untested** | n/a (supporting datasets, not Sentinel) | **[V] NO** |
| **WEkEO HDA** | keys present (presence only) | **[U] untested** | **[U] untested** | **[U] untested** — and using it would be a route change requiring approval | **[V] NO** |

**[I] The governing interpretation:** states 1–4 are *technical facts about access*. None of
them authorises anything. The G2 approval covered exactly one test; the **pilot, all imagery
acquisition, all processing and any further authenticated activity remain unauthorised** until
the gate checklist is signed and the researcher issues the separate execution authorisation
(register §3.3, gate sign-off block).

---

## 4. Credential and token-cache locations (presence only — values never read)

Checked 2026-12-11 with existence tests only; **no file contents were opened**:

| Item | Location | Inside git repository? | State |
|---|---|---|---|
| Workspace-root `.env` | `<workspace>\.env` | **No** (workspace root is not a git repo) | **Present** |
| Repo-root `.env` | `nigeria-freshwater-dynamics-2018-2025\.env` | n/a | **Absent** |
| Researcher CDSE credential file | `nigeria-freshwater-dynamics-2018-2025/docs/literature/.env` | **Inside the working tree**, but **untracked** and **ignored** by the repository `.gitignore` (verified: `git check-ignore` matches; `git ls-files` returns no `.env`) | **Present** — recommended to move to workspace root (register §3.0 note, G3 evidence) |
| openEO refresh-token cache | `%APPDATA%\openeo-python-client\refresh-tokens.json` (path from the installed `openeo` 0.55.1 client source) | **No — outside the repository** (git confirms "outside repository") | **Present** (995 bytes; contents never read) |
| openEO auth config | `%APPDATA%\openeo-python-client\auth-config.json` | No | **Absent** |
| Any `.env` tracked by git | — | — | **None** (`git ls-files` empty for `.env`) |

**[V]** The file was untracked and `.gitignore` protected against normal accidental staging;
ignore rules do not prevent force-add or disclosure through workspace sharing. The Task 10
recommendation to consolidate in the workspace-root `.env` has been superseded by the
[Task 11 private-file proposal](pre_pilot_infrastructure_readiness_update.md#2-credentials-and-token-storage-presence-only).

**[U]** Whether any *other* credential material exists inside the repository was checked only
for `.env` filenames — a broader content sweep would require reading files and was not
performed beyond the Task 9 secret-shape scan of documentation (which found none).

---

## 5. Unresolved questions and safe verification procedures

| # | Unresolved | Why unresolved | Safe procedure (to run only under the appropriate gate/approval) |
|---|---|---|---|
| U1 | Is the cached openEO **refresh token still valid**? | Verifying requires authorised authentication — outside this task's remit | Under separate approval, verify session access without displaying token contents. Use an authorised account/billing view for the separate R2 credit balance; a job listing does not report it. |
| U2 | Do the **CDS/EWDS keys** work? | Untested by design (routes not selected) | Only if ERA5-Land/GloFAS are selected: one authenticated metadata call under separate approval; record HTTP status only |
| U3 | Contents/expiry of `docs/literature/.env` beyond the Task 9 key-name inventory | Values must never be read into any output | Presence-and-key-name check only (parse key names, print nothing else) |
| U4 | Does the **OBU state straddle** (Cross River/Ebonyi, 84.2/15.8 %) match an authoritative boundary? | Would require downloading COD-AB/OSGOF or GRID3 full-precision data — prohibited here | See [AOI review §7](aoi_scientific_representativeness_review.md); researcher decides timing; metadata already recorded |
| U5 | Exact **openEO credit balance** at pilot start | Never fetched | Gate **R2** (already specified in the gate checklist) |

---

## 6. What this reconciliation does *not* change

- **No decision or approval was created.** G1 (AOI geometries), G4 (disk measurement),
  V1–V5, the licence decisions, P9 and the separate pilot-execution authorisation are all
  still open, exactly as before.
- **No authentication was performed** while producing this document; all statements reuse
  evidence from the G2-approved test of 2026-12-11 or from git/file-presence checks.
- **Status A — READY FOR CONTROLLED PILOT** and the risk register
  ([acquisition_stage_risk_updates.md](acquisition_stage_risk_updates.md)) are unchanged.
- Task 8's measurements, Task 9's P1–P9 and the QC tolerances are untouched.

**[A]** The current actions, including relocation approval, G4 and separate execution
authorisation, are tracked in the [Task 11 decision log](decision_log.md#task-11--unified-methodology-and-open-research-decisions-2026-12-11).

---

## 7. Checks run for this reconciliation (audit trail)

| Check | Result (2026-12-11) |
|---|---|
| `git ls-files` for `.env` | **empty** — no credential file tracked |
| `git check-ignore docs/literature/.env` | **ignored** by repository `.gitignore:2` |
| Presence tests (names only) | workspace `.env` **present**; repo `.env` **absent**; `docs/literature/.env` **present** |
| openEO client token-store path (source constant) + file existence | `%APPDATA%\openeo-python-client\refresh-tokens.json` **present** (995 B), outside repo; `auth-config.json` **absent** |
| Secret-shape scan of the audited documents | **no credential assignments** (key names only) |
| Cross-document status consistency (post-edit) | **consistent** — G2/G3 signed, both routes verified, zero credits, pilot unauthorised, G1/G4 pending |
