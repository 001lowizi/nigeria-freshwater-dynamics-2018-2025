# Pilot Workload Manifest Proposal

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018–2025)
**Task:** 10 — how the complete AOIs (including LOK's two MGRS tiles) are represented in a
future workload manifest
**Date:** 2026-12-11
**Status:** **PROPOSAL ONLY — not executed, not approved.** No imagery was acquired, no query
was run against any authenticated endpoint, and no workload exists. This manifest may be
executed only after gate **G1** (AOI geometry approval) and the researcher's separate
execution authorisation. It changes no approved geometry, window, cap or tolerance.

**Evidence classes:** **[V] Verified evidence** · **[I] Interpretation** · **[R] Recommendation**
· **[U] Unresolved** · **[A] Researcher approval required**.

**Basis:** [pilot AOI proposals](pilot_aoi_proposals.md) (geometry, tile membership) ·
[controlled pilot design](../reports/controlled_pilot_design.md) (12 cells, windows, caps,
QC tolerances) · [acquisition readiness verification](../reports/acquisition_readiness_verification.md)
(scene counts, overlap-duplication evidence §5.3) · [pre-pilot gate checklist](../reports/pre_pilot_gate_checklist.md).

---

## 1. Scope

- **3 AOIs × 2 years × 2 seasons = 12 workload cells per route**, plus **1 determinism repeat
  cell** (pilot design §3) = **13 manifest entries**.
- Both routes (local and openEO) receive **identical** manifest entries — same AOI geometry,
  same date windows, same product types, same tile lists — so the G7 parity checks compare
  like with like.
- Product types per cell: **S2 L2A** and **S1 IW GRD** (pilot design §4.1).
- Windows (P4): **DRY = Jan 1 – Mar 31**; **WET = Jul 1 – Oct 31** of the stated year (P3:
  2018 and 2025).

---

## 2. Site register (AOI → tiles)

| Code | Place **[I]** (pending researcher confirmation) | Centre (EPSG:4326) | AOI bbox (W,S,E,N) | S2 MGRS tile(s) | Dominant S2 orbit (metadata sample) |
|---|---|---|---|---|---|
| **OBU** | Obubra, Cross River State | 8.330000, 6.080000 | 8.284757, 6.034714, 8.375235, 6.125283 | **T32NMM** (single) | R036 |
| **LOK** | Lokoja, Kogi State | 6.740000, 7.800000 | 6.694437, 7.754564, 6.785553, 7.845434 | **T32NKP (primary) + T31NHJ (dual-tile)** | R079 |
| **NGU** | Nguru, Yobe State | 10.460000, 12.880000 | 10.413676, 12.834541, 10.506341, 12.925453 | **T32PPV** (single) | R036 |

Geometry of record (WKT, projected bounds, geodesic areas): the
[AOI proposals](pilot_aoi_proposals.md) §2–§4 — **unchanged by this document**.
Tile membership was established by anonymous STAC point checks at centre + 4 corners
(proposal §5) **[V]**; it is **re-confirmed from metadata at execution time**, never assumed
(proposal §7.4).

---

## 3. Cell manifest (12 + 1)

| # | cell_id | AOI | Year | Season | Window | S2 tile list (staged) | S1 (IW GRD) | Recorded scenes at centre **[V]** |
|---|---|---|---|---|---|---|---|---|
| 1 | `PILOT-OBU-2018-DRY` | OBU | 2018 | dry | 2018-01-01→2018-03-31 | T32NMM | AOI-intersecting, both passes | 11 (7 ≤40 %) |
| 2 | `PILOT-OBU-2018-WET` | OBU | 2018 | wet | 2018-07-01→2018-10-31 | T32NMM | AOI-intersecting, both passes | 17 (**0 ≤40 %**) |
| 3 | `PILOT-OBU-2025-DRY` | OBU | 2025 | dry | 2025-01-01→2025-03-31 | T32NMM | AOI-intersecting, both passes | 12 (5 ≤40 %) |
| 4 | `PILOT-OBU-2025-WET` | OBU | 2025 | wet | 2025-07-01→2025-10-31 | T32NMM | AOI-intersecting, both passes | 27 (**0 ≤40 %**) |
| 5 | `PILOT-LOK-2018-DRY` | LOK | 2018 | dry | 2018-01-01→2018-03-31 | **T32NKP + T31NHJ** | AOI-intersecting, both passes | 12 (8 ≤40 %) |
| 6 | `PILOT-LOK-2018-WET` | LOK | 2018 | wet | 2018-07-01→2018-10-31 | **T32NKP + T31NHJ** | AOI-intersecting, both passes | 19 (**0 ≤40 %**) |
| 7 | `PILOT-LOK-2025-DRY` | LOK | 2025 | dry | 2025-01-01→2025-03-31 | **T32NKP + T31NHJ** | AOI-intersecting, both passes | 12 (7 ≤40 %) |
| 8 | `PILOT-LOK-2025-WET` | LOK | 2025 | wet | 2025-07-01→2025-10-31 | **T32NKP + T31NHJ** | AOI-intersecting, both passes | not recorded at probe — counted by Workload A |
| 9 | `PILOT-NGU-2018-DRY` | NGU | 2018 | dry | 2018-01-01→2018-03-31 | T32PPV | AOI-intersecting, both passes | not recorded at probe |
| 10 | `PILOT-NGU-2018-WET` | NGU | 2018 | wet | 2018-07-01→2018-10-31 | T32PPV | AOI-intersecting, both passes | not recorded at probe |
| 11 | `PILOT-NGU-2025-DRY` | NGU | 2025 | dry | 2025-01-01→2025-03-31 | T32PPV | AOI-intersecting, both passes | not recorded at probe (Landsat 7/7 clear) |
| 12 | `PILOT-NGU-2025-WET` | NGU | 2025 | wet | 2025-07-01→2025-10-31 | T32PPV | AOI-intersecting, both passes | 11 ≤40 % (total not recorded) |
| 13 | `PILOT-LOK-2025-DRY-R2` | LOK | 2025 | dry | same as #7, identical parameters | **T32NKP + T31NHJ** | as #7 | determinism repeat **[R]** |

- **[R] The determinism repeat (entry 13) should be a LOK cell** so the repeat simultaneously
  exercises the dual-tile mosaic path; the design does not mandate which cell — **[A]**
  researcher/executor may substitute another.
- "Recorded scenes" are point-probe counts from the Task 8 verification (metadata, one
  window); they are **planning figures**, not guarantees. Workload A counts the true in-AOI
  inventory at execution.
- **S1 has no MGRS tile issue** (radar swaths, not tiling): each cell stages every S1 IW GRD
  product whose footprint intersects the AOI in the window, both pass directions, deduplicated
  by (date, orbit) as below.

---

## 4. LOK dual-tile representation (the required four points)

### 4.1 Complete AOI coverage — both tiles are requested, always **[R]**

Every LOK query requests **`T32NKP` and `T31NHJ` together** for the full window. A single-tile
request is **prohibited** in the manifest: the AOI's western corners intersect T31NHJ
(proposal §3, §5), and a T32NKP-only request would under-sample the western strip — relying
on the incidental overlap margin of T32NKP products for the strip's validity is exactly the
kind of silent under-coverage the pilot is designed to detect.

### 4.2 The western part is never excluded **[R]**

- The **west strip** is defined *empirically at execution*: `west_strip = AOI ∩ footprint(T31NHJ)`
  computed from the returned product metadata (tile footprints are not hard-coded here —
  **[U]** the exact boundary longitude is not in the documentation and must not be guessed).
- Workload A must report observation counts **separately for the west strip and for the
  remainder**; a window in which the west strip has fewer observations than the remainder
  beyond the documented tile geometry is a **flagged finding**, not a silent pass.
- Pixel-level source rule (§4.3) guarantees a strip pixel can always fall back to the tile
  that actually covers it.

### 4.3 No duplicate observations — the (date, orbit) key **[R]**

**Observation identity = (sensing_date, relative_orbit). MGRS tile is an attribute of the
assets, never part of the identity.**

| Situation | Handling | Evidence |
|---|---|---|
| Same date + same orbit present in **both** tiles (the overlap zone) | **One** observation with **two** assets attached | Verification §5.3 (JOS example: 144 rows / 72 distinct dates — naive row counts double the truth) and R20 |
| Same date, **different** orbit | **Two** distinct observations (genuine two-stream revisit) | verification §5.3 dual-orbit example (ADO) |
| Two platforms, same (date, orbit) | One observation row; **platform recorded per asset** (R18: platform/baseline must be recorded) | verification §4.3 |

This keeps the G7 parity check ("identical distinct (date, orbit) sets on both routes")
meaningful for LOK: **both routes must deduplicate identically or parity fails by
construction.**

### 4.4 Tile-level assets → one AOI-level inventory (reconciliation algorithm) **[R]**

```
for each manifest cell:
    assets_s2 = query(S2 L2A, bbox = AOI, window, tiles = cell.tile_list)   # LOK: BOTH tiles
    obs = group_by(assets_s2, key = (sensing_date, relative_orbit))
    for each observation in obs:
        record: date, orbit, platform(s), baseline(s), cloud stats,
                assets = [ {tile, product_id, role} ... ]        # role: primary | fallback
    # pixel-level mosaicking when compositing (Workload B):
    #   pixel source = primary tile's pixel if valid (SCL-valid & mask-pass)
    #                  else fallback tile's pixel if valid
    #                  else NO OBSERVATION (never "no change" — R20)
    inventory_cell = observations + west_strip flag + per-observation provenance
```

- **Role assignment:** T32NKP = primary for the LOK AOI (proposal §3), T31NHJ = fallback; a
  pixel valid only in T31NHJ (the west strip, or a cloud gap in one tile) is taken from the
  fallback and its source tile recorded in provenance.
- The AOI-level inventory is the **union keyed by (date, orbit)** — not a concatenation of
  tile-level lists (concatenation is what double-counts, per R20).
- QC hook: the inventory's (date, orbit) key set is the object compared across routes (G7
  parity = 0 difference).

---

## 5. Storage and processing implications **[R]**

### 5.1 Staging rules (all cells, LOK most acutely)

| Staging mode | Size per product | LOK worst window (#6, 19 scenes × 2 tiles) | Within 20 GB/cell ceiling (P6)? |
|---|---|---|---|
| Full S2 L2A scene | **2.39 GB** (43 assets) | ≈ **90.8 GB** | ❌ **Prohibited** |
| Band subset (design-doc working assumption) | ≈ 0.4 GB | ≈ 15.2 GB | ⚠️ Under, but close — batch it |
| **AOI-clipped (10 × 10 km + margin)** | **tens of MB** (≈12 bands × 1000² px × 2 B ≈ 24 MB + SCL/QA) | ≈ **1.5 GB** | ✅ Comfortable |

- **Manifest rule:** stage **AOI-clipped** assets (band subset as the acceptable fallback);
  **full-scene staging is prohibited** for any cell (it breaches P6 in the LOK wet window
  alone and is unnecessary for a 100 km² AOI).
- **LOK batching:** if band-subset staging is used, LOK windows are processed in date batches
  (e.g. ≤10 dates staged at once), inputs released after each batch (R11 bounded staging) —
  keeps the 19×2 window well under the ceiling with retry headroom.
- S1 GRD: same rule — AOI-clipped GRD (full GRD 2.44 GB each; dual-tile does not apply, but
  dual-pass windows still add up).
- G4 (fresh free-disk measurement) remains mandatory immediately before execution; the
  124.4 GB audit figure is stale.

### 5.2 Processing cost **[I]**

- LOK cells read/mosaic **two** tiles per date → roughly double the S2 input bytes and an
  extra reprojection/mosaic step versus OBU/NGU; on openEO this means more bytes processed
  per LOK job → **expect higher credit burn for entries 5–8 and 13** (**[U]** actual rate must
  be measured, never extrapolated — R23).
- Credit context: 500-credit hard aggregate (P7) ÷ 12 cells ≈ **41 credits/cell average**; if
  LOK cells run hot, the aggregate still governs — execution stops at the cap and is
  re-scoped, never topped up (gate G6 rule).

---

## 6. QC hooks this manifest must satisfy (existing tolerances, unchanged)

| Hook | Where it binds |
|---|---|
| (date, orbit) key-set parity between routes — **0 difference** | G7 inventory parity; §4.3 |
| West-strip observation counts reported separately | §4.2 (new reporting field, no tolerance change) |
| Valid-mask agreement ≥99 % — mosaic fallback must behave identically on both routes | G7; §4.3 pixel rule |
| <3 valid observations per composite → **flagged, not failed** (expected at OBU wet) | G7 usable-observation floor |
| 100 % provenance: every output carries input product IDs, tiles, baselines, platforms, roles | G7 provenance completeness; §4.4 |
| Determinism: entry 13 must reproduce entry 7 within tolerances | G7 determinism; §3 |

---

## 7. Explicitly NOT included

- No imagery or reference-data acquisition (none performed for this proposal).
- No authenticated endpoint was queried while writing it; all figures come from Task 8/9
  documentation and public metadata.
- No national scope: 13 entries only; no other AOI, tile, year or season may be added without
  a new approval (gate G9/G10, P9).
- No change to the approved geometries, windows, caps (P6/P7) or QC tolerances (P8/G7).

---

## 8. Approval block (researcher)

| Item | Decision | Date |
|---|---|---|
| Manifest structure: 12 cells + 1 determinism repeat (§3) | ☐ Approved ☐ Revised | |
| Determinism-repeat cell = LOK 2025 dry (§3, entry 13) | ☐ Approved ☐ Revised | |
| LOK dual-tile rules: both tiles requested; (date, orbit) dedupe; primary/fallback mosaic (§4) | ☐ Approved ☐ Revised | |
| Staging rule: AOI-clip mandatory, full-scene prohibited, LOK batching (§5.1) | ☐ Approved ☐ Revised | |
| Site-code name expansions (§2) | ☐ Confirmed ☐ Corrected | |

**This manifest is inert until G1 is signed and the researcher separately authorises
execution.**
