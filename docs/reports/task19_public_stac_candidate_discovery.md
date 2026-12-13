# Task 19 — Public CDSE STAC candidate discovery (Sentinel-1 GRD and Sentinel-2 L2A)

Status: discovery complete; **not** an asset pinning, S3 verification, download or
processing step.

Baseline commit: `2fe49095b024cf768d4785ba344f7e0c8c901b40`
(`Implement bounded CDSE S3 access and storage controls (Task 17)`).

Generated artefacts:

- `pilot/acquisition/discovery.py` — anonymous STAC query, analysis, coverage,
  eligibility, deduplication, recommendation and snapshot/index writer.
- `docs/datasets/task19_stac_snapshots/` — 24 gzipped, full public STAC search
  responses (12 cells × 2 collections; 2,709,657 bytes total).
- `docs/datasets/task19_stac_candidate_index.json` — compact candidate inventory
  (539 candidates), per-cell recommendation summaries, a 141-record asset-bearing
  shortlist, and the 13-entry workload record.

Everything below is catalogue metadata read from the public, unauthenticated CDSE
STAC API. No `s3://eodata/...` href, size, checksum, product baseline or object
property in this report has been independently confirmed against S3.

## 1. Scope and constraints

In scope:

- The frozen 13-entry Nigerian pilot workload (12 unique AOI/year/season cells plus
  the `PILOT-LOK-2025-DRY-R2` determinism replay) from
  `pilot/acquisition/workload.py`, with the approved AOI geometries, years, seasonal
  windows and LOK tile pair `T32NKP` + `T31NHJ` unchanged.
- Public CDSE STAC only: `https://stac.dataspace.copernicus.eu/v1/`, collections
  `sentinel-2-l2a` and `sentinel-1-grd`.
- Sentinel-2 L2A and Sentinel-1 IW GRD candidates; all suitable candidates recorded,
  not just the first.
- Recommendation and a proposed (non-final) pinning table for researcher review.

Out of scope and not performed:

- No authentication, credential or environment-variable reading, no `.env` access.
- No S3 `HEAD`, `GET`, `LIST`, presign or object metadata request; no S3 client.
- No product, band, tile or archive download; no staging, clipping, resampling,
  mosaicking, processing, job submission or credit use.
- No production manifest entry, object key, integrity value or checksum is pinned.
- No change to AOIs, windows, years, tiles, workload size or the S1 core look.

## 2. Method and reproducibility

For each of the 12 unique cells, two `POST /v1/search` requests were sent (one per
collection) with the cell bbox and the cell datetime window:

```json
{
  "collections": ["sentinel-2-l2a"],
  "bbox": [<approved AOI bbox>],
  "datetime": "<start>T00:00:00Z/<end+1>T00:00:00Z",
  "limit": 100
}
```

Notes:

- The S1/S2 end is the approved inclusive end date advanced by one day, so the whole
  final UTC day is included.
- No tile, cloud, orbit or platform filter is applied server-side; filtering is
  recorded locally so the returned pool is auditable.
- `limit` is 100 (CDSE rejects larger values). The full search space is 13 workload
  entries → 12 unique queries × 2 collections = **24 searches**. The replay entry
  shares the LOK 2025 DRY query and is not queried twice.
- The largest response returned 72 features, so no page was at the 100-item limit
  and no pagination was needed. `run_live` raises rather than silently truncating if
  any future response returns the page limit.

Recorded per candidate (`Candidate.to_dict`): cell/AOI, sensor and collection, STAC
item ID, item datetime and UTC acquisition date, platform, product name/UUID,
`product:type`, processing level, baseline (where derivable), processing version,
MGRS tile, relative orbit and orbit state, polarisations, `eo:cloud_cover`, scene
cloud statistics, footprint type/bbox and coverage estimate, S3 root, exact STAC item
URL, asset count/keys, size completeness and total reported size, missing and
ambiguous fields, eligibility with exclusion reasons, and planning flags.

Assets are stored for shortlisted records with `key`, `href`, media type, roles,
reported size, reported checksum, GSD and band metadata. Full original STAC Items
(including all asset alternates and `_private`/storage fields) remain only in the
gzipped snapshots.

Each snapshot stores the exact request body, the response date header, the response
`numberReturned`/`numberMatched`, an ordered feature list, the snapshot byte size and
a SHA-256 of the *compressed snapshot file* (a transport integrity aid, not a product
checksum).

Coverage is a deterministic `21 × 21` bbox lattice point-in-polygon estimate of the
item footprint against the cell bbox, not an exact projected intersection. An S1
datatake is the union of its slices for coverage purposes (see §5). Full-AOI coverage
is `coverage_fraction >= 0.99`.

Reproduce without any network access:

```text
python -B -m pilot.acquisition.discovery --from-snapshots --write
```

Regenerate from the public API (paced at one request per 4 seconds, with retry on
CDSE WAF `429` and `Retry-After`):

```text
python -B -m pilot.acquisition.discovery --write
```

The offline rebuild reproduces all candidate, eligibility, grouping and
recommendation content; only `generated_at_utc` in the index changes.

## 3. Workload coverage

All 13 entries were covered; the 12 unique cells produced 24 snapshots. Both approved
LOK tiles are present in every LOK window, and no approved tile is missing in any
cell. No window is empty for either sensor.

| Entry | Window (UTC, inclusive) | Approved S2 tiles | S2 items | S2 ≤40 % cloud | S2 full-AOI | S1 items | S1 eligible | S1 date/orbit groups | S1 core-full dates |
|---|---|---|---|---|---|---|---|---|---|
| PILOT-OBU-2018-DRY | 2018-01-01 .. 2018-03-31 | T32NMM | 18 | 7 | 18 | 9 | 9 | 9 | 7 |
| PILOT-OBU-2018-WET | 2018-07-01 .. 2018-10-31 | T32NMM | 23 | 0 | 23 | 23 | 23 | 22 | 10 |
| PILOT-OBU-2025-DRY | 2025-01-01 .. 2025-03-31 | T32NMM | 20 | 5 | 20 | 15 | 15 | 15 | 7 |
| PILOT-OBU-2025-WET | 2025-07-01 .. 2025-10-31 | T32NMM | 36 | 0 | 36 | 19 | 19 | 19 | 9 |
| PILOT-LOK-2018-DRY | 2018-01-01 .. 2018-03-31 | T32NKP, T31NHJ | 36 | 19 | 18 | 7 | 7 | 7 | 7 |
| PILOT-LOK-2018-WET | 2018-07-01 .. 2018-10-31 | T32NKP, T31NHJ | 50 | 3 | 25 | 12 | 12 | 12 | 10 |
| PILOT-LOK-2025-DRY | 2025-01-01 .. 2025-03-31 | T32NKP, T31NHJ | 40 | 16 | 20 | 7 | 7 | 7 | 7 |
| PILOT-LOK-2025-WET | 2025-07-01 .. 2025-10-31 | T32NKP, T31NHJ | 72 | 4 | 36 | 10 | 10 | 9 | 9 |
| PILOT-NGU-2018-DRY | 2018-01-01 .. 2018-03-31 | T32PPV | 19 | 13 | 19 | 7 | 7 | 7 | 7 |
| PILOT-NGU-2018-WET | 2018-07-01 .. 2018-10-31 | T32PPV | 23 | 8 | 23 | 18 | 10 | 18 | 10 |
| PILOT-NGU-2025-DRY | 2025-01-01 .. 2025-03-31 | T32PPV | 21 | 17 | 20 | 9 | 9 | 8 | 7 |
| PILOT-NGU-2025-WET | 2025-07-01 .. 2025-10-31 | T32PPV | 35 | 17 | 35 | 10 | 10 | 10 | 10 |
| **Total** | | | **393** | **109** | **293** | **146** | **138** | **143** | **100** |

`PILOT-LOK-2025-DRY-R2` replays `PILOT-LOK-2025-DRY` over the same query and the same
candidate pool; the index records the replay under `replays` and `workload_entries`
(13 entries) so the determinism check is not lost by query deduplication.

S2 counts are item counts. LOK windows are two-tile windows, so item counts are
approximately twice the number of acquisition dates; `T31NHJ` and `T32NKP` scenes are
returned for the same dates.

## 4. Sentinel-2 L2A candidates

**393 candidate items, 393 eligible.** All returned items are L2A on an approved tile
for their cell; no S2 item was excluded by the tile check.

Distribution:

- 2018: 169 items, baseline `N0500`, processing version `05.00`, S3 prefix
  `Sentinel-2/MSI/L2A_N0500/`.
- 2025: 224 items, baseline `N0511`, processing version `05.11`, S3 prefix
  `Sentinel-2/MSI/L2A/` (no baseline directory).
- Platforms: Sentinel-2A 149, Sentinel-2B 167, Sentinel-2C 77.
- Orbits: relative orbit 36 for OBU/NGU (195 items), relative orbit 79 for LOK
  (198 items); all descending.
- 109 items report cloud cover at or below the 40 % planning indicator; 293 items
  fully cover the cell bbox.
- Tiles: `T32NMM` (OBU), `T32PPV` (NGU), `T31NHJ` + `T32NKP` (LOK).

Asset layout reported by STAC:

- `N0500`: 47 assets per item — `AOT`, `B01`–`B12`, `B8A`, `SCL`, `TCI` and `WVP` at
  the available 10/20/60 m resolutions; `CLD_20m`/`CLD_60m` and `SNW_20m`/`SNW_60m`
  probability masks; `Product`, four metadata XML assets, the SAFE manifest and a
  thumbnail.
- `N0511`: 43 assets per item — the same family without the `CLD_*` and `SNW_*`
  probability masks.

The 10/20/60 m duplicate resolutions are separate STAC assets with separate hrefs,
sizes and checksums. The `Product` asset is a whole-L2A ZIP served from
`https://download.dataspace.copernicus.eu/...`, not an S3 band object. The thumbnail
href points at `datahub.creodias.eu` in the observed responses. Neither is treated as
S3-verified.

Two `S2C` items (2025-02-12, OBU and NGU DRY windows) expose a thumbnail with no
`file:checksum`; their sizes are complete, so no total-size value is suppressed, but
the missing checksum is recorded per item.

Duplicate `(acquisition date, tile)` pairs retained as separate items:

| Cell | Date | Tile | Item IDs | Cloud % | Coverage |
|---|---|---|---|---|---|
| PILOT-NGU-2018-DRY | 2018-03-31 | T32PPV | `...20230828T004639` / `...20230902T135513` | 8.71 / 3.07 | 1.0 / 1.0 |
| PILOT-NGU-2025-DRY | 2025-01-23 | T32PPV | `...20250123T131110` / `...20250123T135803` | 0.0 / 0.02 | 0.3741 / 1.0 |

Both members of each pair are real distinct STAC Items with different IDs, assets and
checksums (processing timestamps differ). Neither is silently dropped: the coverage-
aware ranking prefers the full-coverage 2025-01-23 member, and both remain available
for explicit researcher choice. The 2018 pair differ only in cloud/coverage; the
researcher must choose the exact processing instance before any pin.

## 5. Sentinel-1 GRD candidates

**146 candidate items, 138 eligible.** Eight items are excluded, all at
`PILOT-NGU-2018-WET`: Sentinel-1B `S1_GRDH_1S_B` products in SM mode, relative orbit
161. They violate both the `product:type` IW rule and
`sar:instrument_mode == IW`, so they are not IW GRD workload candidates. They remain
in the inventory with their exclusion reasons.

Eligibility accepted 133 Sentinel-1A `IW_GRDH_1S` and 4 Sentinel-1B
`IW_GRDH_1S_B` items (the `_B` suffix is accepted when the instrument mode is IW).
All 146 items report `VV` + `VH`, processing level `L1`, `processing:version 01.00`
and no processing baseline. Orbit state is ascending for 114 items and descending for
32.

After collapsing slices into `(UTC acquisition date, relative orbit)` datatakes:
**143 groups**, of which **100 are core-look groups and all 100 fully cover the AOI
as a union**. The remaining 43 groups are retained as evidence but are not core-look
substitutes:

- OBU: orbit 124 descending S1A groups covering roughly 38 % of the bbox (32 groups
  across the four OBU windows).
- LOK 2018 WET: one S1B orbit-22 descending group and one S1B orbit-30 ascending
  group (2 groups).
- NGU 2018 WET: eight S1B orbit-161 ascending SM groups (the excluded products).
- NGU 2025 DRY: one S1C orbit-59 ascending group on 2025-03-27 (1 group).

Three datatakes are split into two slices; each pair is grouped, not mistaken for two
independent dates:

| Cell | Date | Orbit | Slice coverage | Union |
|---|---|---|---|---|
| PILOT-OBU-2018-WET | 2018-09-22 | R030 (S1B) | 0.5624 + 0.4376 | 1.0 |
| PILOT-LOK-2025-WET | 2025-09-03 | R030 (S1A) | 0.5193 + 0.4785 | 0.9977 |
| PILOT-NGU-2025-DRY | 2025-02-01 | R059 (S1A) | 0.4286 + 0.5714 | 1.0 |

The LOK 2025 WET pair is the only core-look anchor whose individual slices are
partial; the union clears the full-coverage threshold. A per-slice coverage rule would
incorrectly reject or down-rank this datatake.

The frozen core look is Sentinel-1A IW GRD `VV`+`VH` on the Task 12 ascending orbit:
relative orbit 30 at OBU and LOK, relative orbit 59 at NGU. Consequently:

- 102 items are core-look; 100 core-look datatakes supply a full-AOI anchor per cell
  (LOK 2025 WET contributes two slices to one date).
- The S1B 2018-09-22 OBU datatake is full-coverage ascending R030 but is not S1A, so
  it is evidence only.
- The S1C 2025-03-27 NGU full-coverage ascending R059 item is evidence only.

S1 assets: 11 per item — `Product` (whole-product ZIP over OData), `safe_manifest`,
six calibration/noise/product annotation XMLs (`schema-*`), a thumbnail, and the
COG measurements `vv` and `vh`. The measurement assets are the bounded-access
candidates; the whole-product ZIP is not a default. Reported total bytes include the
whole-product ZIP plus the COGs and metadata, so they overstate a measurement-only
read (see §8).

## 6. Recommended shortlist

The shortlist has two layers:

1. **All 539 candidates** are kept compactly in the index (identity, eligibility,
   orbit/tile, cloud, coverage, asset keys, reported size, flags, gaps). No candidate
   is discarded from the record.
2. **141 shortlist records** carry the full asset array: all core-look full-coverage
   S1 datatakes (to preserve every eligible core-look date) plus up to three S2
   scenes per approved tile.

S2 ranking rule: eligible items on the approved tile; full-AOI coverage first; then
the three lowest-cloud items at or below the 40 % planning indicator; if none is at or
below 40 %, the lowest-cloud scene is returned as a flagged fallback. Cloud cover is
used only as a planning indicator, never as pixel validity.

S1 recommendation rule: eligible core-look datatakes; full-AOI union coverage
preferred; if no core-look full-coverage datatake existed, the closest core-look
partial datatake would be a flagged fallback (it did not occur). The proposed anchor
is the core-look full-coverage datatake closest to the window midpoint (ties to the
earlier date), including all slices.

Why these are strongly supported:

- Every cell has at least one S2 scene on every approved tile; the LOK pair is present
  in all four LOK windows.
- Every cell has 7–10 core-look full-coverage S1 datatakes, so no cell depends on a
  partial, non-core or single-slice substitute.
- 2018 S2 uses one baseline (`N0500`) and 2025 S2 one baseline (`N0511`), avoiding a
  mixed-baseline comparison inside a year.
- All proposed S1 anchors are Sentinel-1A, ascending, IW GRD, `VV`+`VH`, orbit 30
  (OBU/LOK) or 59 (NGU), matching the frozen look.

Recommendation caveats:

- The proposed S2 and S1 anchors are ranked independently; they are not necessarily
  the same calendar day. Same-day or nearest-day pairing should be chosen explicitly
  by the researcher from the full candidate list.
- Wet-season OBU 2018 and 2025 have **no** S2 scene at or below 40 % cloud (minimum
  57.97 % and 57.88 %). The proposed OBU wet-season S2 pins are therefore flagged
  fallbacks. LOK 2018 WET and NGU 2018 WET are similarly thin (3 and 8 scenes at or
  below 40 %, respectively), though valid clear scenes exist.
- LOK `T31NHJ` scenes cover only 23.81 % of the LOK bbox in the coverage estimate,
  while `T32NKP` covers 100 %. Both are retained because the approved workload
  requires them; the raster role of `T31NHJ` needs researcher confirmation (§8).
- The shortlist is an evidence set, not a production pin. Choosing one scene per tile
  and one S1 datatake per cell still requires an explicit reviewed decision.

## 7. Proposed pinning table (not final)

These are proposals for asset-pinning review. They are **not** manifest entries:
`revision` is shown where STAC exposes it, but no production `integrity` value can be
supplied from STAC (see §8). Reported bytes sum all listed assets, including the
whole-product ZIP; they are catalogue size metadata, not verified object sizes.

### Proposed Sentinel-2 pins

| Entry | Tile | Date | Cloud % | Baseline | Item ID | Reported bytes |
|---|---|---|---|---|---|---|
| PILOT-OBU-2018-DRY | T32NMM | 2018-01-25 | 0.24 | N0500 | `S2B_MSIL2A_20180125T094249_N0500_R036_T32NMM_20230806T022639` | 2166062884 |
| PILOT-OBU-2018-WET | T32NMM | 2018-10-27 | 57.97 | N0500 | `S2A_MSIL2A_20181027T094101_N0500_R036_T32NMM_20230705T032459` | 2218363850 |
| PILOT-OBU-2025-DRY | T32NMM | 2025-01-08 | 1.75 | N0511 | `S2B_MSIL2A_20250108T094309_N0511_R036_T32NMM_20250108T124222` | 2246182697 |
| PILOT-OBU-2025-WET | T32NMM | 2025-10-20 | 57.88 | N0511 | `S2C_MSIL2A_20251020T094041_N0511_R036_T32NMM_20251020T131718` | 1713275676 |
| PILOT-LOK-2018-DRY | T31NHJ | 2018-01-23 | 0.03 | N0500 | `S2A_MSIL2A_20180123T095311_N0500_R079_T31NHJ_20230806T050935` | 2228214719 |
| PILOT-LOK-2018-DRY | T32NKP | 2018-01-23 | 0.57 | N0500 | `S2A_MSIL2A_20180123T095311_N0500_R079_T32NKP_20230806T050935` | 2219632620 |
| PILOT-LOK-2018-WET | T31NHJ | 2018-10-30 | 4.47 | N0500 | `S2A_MSIL2A_20181030T095121_N0500_R079_T31NHJ_20230706T113325` | 2239305998 |
| PILOT-LOK-2018-WET | T32NKP | 2018-10-30 | 10.08 | N0500 | `S2A_MSIL2A_20181030T095121_N0500_R079_T32NKP_20230706T113325` | 2180564219 |
| PILOT-LOK-2025-DRY | T31NHJ | 2025-01-11 | 0.0 | N0511 | `S2B_MSIL2A_20250111T095259_N0511_R079_T31NHJ_20250111T121045` | 2384472169 |
| PILOT-LOK-2025-DRY | T32NKP | 2025-01-11 | 0.01 | N0511 | `S2B_MSIL2A_20250111T095259_N0511_R079_T32NKP_20250111T121045` | 2377650172 |
| PILOT-LOK-2025-WET | T31NHJ | 2025-07-15 | 10.334687 | N0511 | `S2C_MSIL2A_20250715T095051_N0511_R079_T31NHJ_20250715T143713` | 2353241759 |
| PILOT-LOK-2025-WET | T32NKP | 2025-07-15 | 27.513924 | N0511 | `S2C_MSIL2A_20250715T095051_N0511_R079_T32NKP_20250715T143713` | 2330746480 |
| PILOT-NGU-2018-DRY | T32PPV | 2018-02-09 | 0.0 | N0500 | `S2A_MSIL2A_20180209T094141_N0500_R036_T32PPV_20230824T025416` | 2380440918 |
| PILOT-NGU-2018-WET | T32PPV | 2018-09-12 | 0.0 | N0500 | `S2B_MSIL2A_20180912T094019_N0500_R036_T32PPV_20230829T052036` | 2460092746 |
| PILOT-NGU-2025-DRY | T32PPV | 2025-02-12 | 0.0 | N0511 | `S2C_MSIL2A_20250212T094141_N0511_R036_T32PPV_20250212T133012` | 2303252427 |
| PILOT-NGU-2025-WET | T32PPV | 2025-10-22 | 0.0 | N0511 | `S2A_MSIL2A_20251022T095541_N0511_R036_T32PPV_20251022T132014` | 1849060720 |

### Proposed Sentinel-1 anchors

| Entry | Date | Orbit | State | Coverage (union) | Item ID(s) | Reported bytes |
|---|---|---|---|---|---|---|
| PILOT-OBU-2018-DRY | 2018-02-12 | R030 | ascending | 1.0 | `S1A_IW_GRDH_1SDV_20180212T174508_20180212T174533_020577_02336C_FC68_COG` | 2435036399 |
| PILOT-OBU-2018-WET | 2018-09-04 | R030 | ascending | 1.0 | `S1A_IW_GRDH_1SDV_20180904T174517_20180904T174542_023552_0290A2_6F2F_COG` | 2503779325 |
| PILOT-OBU-2025-DRY | 2025-02-23 | R030 | ascending | 1.0 | `S1A_IW_GRDH_1SDV_20250223T174517_20250223T174542_058027_0729DE_B038_COG` | 2511066824 |
| PILOT-OBU-2025-WET | 2025-09-03 | R030 | ascending | 1.0 | `S1A_IW_GRDH_1SDV_20250903T174518_20250903T174543_060827_0792B5_2862_COG` | 2541874517 |
| PILOT-LOK-2018-DRY | 2018-02-12 | R030 | ascending | 1.0 | `S1A_IW_GRDH_1SDV_20180212T174533_20180212T174558_020577_02336C_64FA_COG` | 2386040435 |
| PILOT-LOK-2018-WET | 2018-09-04 | R030 | ascending | 1.0 | `S1A_IW_GRDH_1SDV_20180904T174542_20180904T174607_023552_0290A2_2B1E_COG` | 2490119100 |
| PILOT-LOK-2025-DRY | 2025-02-23 | R030 | ascending | 1.0 | `S1A_IW_GRDH_1SDV_20250223T174607_20250223T174632_058027_0729DE_533E_COG` | 2347997480 |
| PILOT-LOK-2025-WET | 2025-09-03 | R030 | ascending | 0.9977 | `S1A_IW_GRDH_1SDV_20250903T174543_20250903T174608_060827_0792B5_4411_COG`<br>`S1A_IW_GRDH_1SDV_20250903T174608_20250903T174633_060827_0792B5_58DC_COG` | 4931678735 |
| PILOT-NGU-2018-DRY | 2018-02-14 | R059 | ascending | 1.0 | `S1A_IW_GRDH_1SDV_20180214T173015_20180214T173040_020606_02346A_9D8A_COG` | 2140749047 |
| PILOT-NGU-2018-WET | 2018-08-25 | R059 | ascending | 1.0 | `S1A_IW_GRDH_1SDV_20180825T173023_20180825T173048_023406_028C05_086C_COG` | 2431399391 |
| PILOT-NGU-2025-DRY | 2025-02-13 | R059 | ascending | 1.0 | `S1A_IW_GRDH_1SDV_20250213T173043_20250213T173108_057881_0723EA_D430_COG` | 2183043965 |
| PILOT-NGU-2025-WET | 2025-09-05 | R059 | ascending | 1.0 | `S1A_IW_GRDH_1SDV_20250905T173040_20250905T173105_060856_0793E3_8D7D_COG` | 2421287632 |

`PILOT-LOK-2025-DRY-R2` uses exactly the `PILOT-LOK-2025-DRY` pins; it is a replay of
the same query, not a fourteenth product set.

### Reported S3 roots for proposed pins

| Item ID | S3 root |
|---|---|
| `S2B_MSIL2A_20180125T094249_N0500_R036_T32NMM_20230806T022639` | `s3://eodata/Sentinel-2/MSI/L2A_N0500/2018/01/25/S2B_MSIL2A_20180125T094249_N0500_R036_T32NMM_20230806T022639.SAFE/` |
| `S1A_IW_GRDH_1SDV_20180212T174508_20180212T174533_020577_02336C_FC68_COG` | `s3://eodata/Sentinel-1/SAR/IW_GRDH_1S-COG/2018/02/12/S1A_IW_GRDH_1SDV_20180212T174508_20180212T174533_020577_02336C_FC68_COG.SAFE/` |
| `S2A_MSIL2A_20181027T094101_N0500_R036_T32NMM_20230705T032459` | `s3://eodata/Sentinel-2/MSI/L2A_N0500/2018/10/27/S2A_MSIL2A_20181027T094101_N0500_R036_T32NMM_20230705T032459.SAFE/` |
| `S1A_IW_GRDH_1SDV_20180904T174517_20180904T174542_023552_0290A2_6F2F_COG` | `s3://eodata/Sentinel-1/SAR/IW_GRDH_1S-COG/2018/09/04/S1A_IW_GRDH_1SDV_20180904T174517_20180904T174542_023552_0290A2_6F2F_COG.SAFE/` |
| `S2B_MSIL2A_20250108T094309_N0511_R036_T32NMM_20250108T124222` | `s3://eodata/Sentinel-2/MSI/L2A/2025/01/08/S2B_MSIL2A_20250108T094309_N0511_R036_T32NMM_20250108T124222.SAFE/` |
| `S1A_IW_GRDH_1SDV_20250223T174517_20250223T174542_058027_0729DE_B038_COG` | `s3://eodata/Sentinel-1/SAR/IW_GRDH_1S-COG/2025/02/23/S1A_IW_GRDH_1SDV_20250223T174517_20250223T174542_058027_0729DE_B038_COG.SAFE/` |
| `S2C_MSIL2A_20251020T094041_N0511_R036_T32NMM_20251020T131718` | `s3://eodata/Sentinel-2/MSI/L2A/2025/10/20/S2C_MSIL2A_20251020T094041_N0511_R036_T32NMM_20251020T131718.SAFE/` |
| `S1A_IW_GRDH_1SDV_20250903T174518_20250903T174543_060827_0792B5_2862_COG` | `s3://eodata/Sentinel-1/SAR/IW_GRDH_1S-COG/2025/09/03/S1A_IW_GRDH_1SDV_20250903T174518_20250903T174543_060827_0792B5_2862_COG.SAFE/` |
| `S2A_MSIL2A_20180123T095311_N0500_R079_T31NHJ_20230806T050935` | `s3://eodata/Sentinel-2/MSI/L2A_N0500/2018/01/23/S2A_MSIL2A_20180123T095311_N0500_R079_T31NHJ_20230806T050935.SAFE/` |
| `S2A_MSIL2A_20180123T095311_N0500_R079_T32NKP_20230806T050935` | `s3://eodata/Sentinel-2/MSI/L2A_N0500/2018/01/23/S2A_MSIL2A_20180123T095311_N0500_R079_T32NKP_20230806T050935.SAFE/` |
| `S1A_IW_GRDH_1SDV_20180212T174533_20180212T174558_020577_02336C_64FA_COG` | `s3://eodata/Sentinel-1/SAR/IW_GRDH_1S-COG/2018/02/12/S1A_IW_GRDH_1SDV_20180212T174533_20180212T174558_020577_02336C_64FA_COG.SAFE/` |
| `S2A_MSIL2A_20181030T095121_N0500_R079_T31NHJ_20230706T113325` | `s3://eodata/Sentinel-2/MSI/L2A_N0500/2018/10/30/S2A_MSIL2A_20181030T095121_N0500_R079_T31NHJ_20230706T113325.SAFE/` |
| `S2A_MSIL2A_20181030T095121_N0500_R079_T32NKP_20230706T113325` | `s3://eodata/Sentinel-2/MSI/L2A_N0500/2018/10/30/S2A_MSIL2A_20181030T095121_N0500_R079_T32NKP_20230706T113325.SAFE/` |
| `S1A_IW_GRDH_1SDV_20180904T174542_20180904T174607_023552_0290A2_2B1E_COG` | `s3://eodata/Sentinel-1/SAR/IW_GRDH_1S-COG/2018/09/04/S1A_IW_GRDH_1SDV_20180904T174542_20180904T174607_023552_0290A2_2B1E_COG.SAFE/` |
| `S2B_MSIL2A_20250111T095259_N0511_R079_T31NHJ_20250111T121045` | `s3://eodata/Sentinel-2/MSI/L2A/2025/01/11/S2B_MSIL2A_20250111T095259_N0511_R079_T31NHJ_20250111T121045.SAFE/` |
| `S2B_MSIL2A_20250111T095259_N0511_R079_T32NKP_20250111T121045` | `s3://eodata/Sentinel-2/MSI/L2A/2025/01/11/S2B_MSIL2A_20250111T095259_N0511_R079_T32NKP_20250111T121045.SAFE/` |
| `S1A_IW_GRDH_1SDV_20250223T174607_20250223T174632_058027_0729DE_533E_COG` | `s3://eodata/Sentinel-1/SAR/IW_GRDH_1S-COG/2025/02/23/S1A_IW_GRDH_1SDV_20250223T174607_20250223T174632_058027_0729DE_533E_COG.SAFE/` |
| `S2C_MSIL2A_20250715T095051_N0511_R079_T31NHJ_20250715T143713` | `s3://eodata/Sentinel-2/MSI/L2A/2025/07/15/S2C_MSIL2A_20250715T095051_N0511_R079_T31NHJ_20250715T143713.SAFE/` |
| `S2C_MSIL2A_20250715T095051_N0511_R079_T32NKP_20250715T143713` | `s3://eodata/Sentinel-2/MSI/L2A/2025/07/15/S2C_MSIL2A_20250715T095051_N0511_R079_T32NKP_20250715T143713.SAFE/` |
| `S1A_IW_GRDH_1SDV_20250903T174543_20250903T174608_060827_0792B5_4411_COG` | `s3://eodata/Sentinel-1/SAR/IW_GRDH_1S-COG/2025/09/03/S1A_IW_GRDH_1SDV_20250903T174543_20250903T174608_060827_0792B5_4411_COG.SAFE/` |
| `S1A_IW_GRDH_1SDV_20250903T174608_20250903T174633_060827_0792B5_58DC_COG` | `s3://eodata/Sentinel-1/SAR/IW_GRDH_1S-COG/2025/09/03/S1A_IW_GRDH_1SDV_20250903T174608_20250903T174633_060827_0792B5_58DC_COG.SAFE/` |
| `S2A_MSIL2A_20180209T094141_N0500_R036_T32PPV_20230824T025416` | `s3://eodata/Sentinel-2/MSI/L2A_N0500/2018/02/09/S2A_MSIL2A_20180209T094141_N0500_R036_T32PPV_20230824T025416.SAFE/` |
| `S1A_IW_GRDH_1SDV_20180214T173015_20180214T173040_020606_02346A_9D8A_COG` | `s3://eodata/Sentinel-1/SAR/IW_GRDH_1S-COG/2018/02/14/S1A_IW_GRDH_1SDV_20180214T173015_20180214T173040_020606_02346A_9D8A_COG.SAFE/` |
| `S2B_MSIL2A_20180912T094019_N0500_R036_T32PPV_20230829T052036` | `s3://eodata/Sentinel-2/MSI/L2A_N0500/2018/09/12/S2B_MSIL2A_20180912T094019_N0500_R036_T32PPV_20230829T052036.SAFE/` |
| `S1A_IW_GRDH_1SDV_20180825T173023_20180825T173048_023406_028C05_086C_COG` | `s3://eodata/Sentinel-1/SAR/IW_GRDH_1S-COG/2018/08/25/S1A_IW_GRDH_1SDV_20180825T173023_20180825T173048_023406_028C05_086C_COG.SAFE/` |
| `S2C_MSIL2A_20250212T094141_N0511_R036_T32PPV_20250212T133012` | `s3://eodata/Sentinel-2/MSI/L2A/2025/02/12/S2C_MSIL2A_20250212T094141_N0511_R036_T32PPV_20250212T133012.SAFE/` |
| `S1A_IW_GRDH_1SDV_20250213T173043_20250213T173108_057881_0723EA_D430_COG` | `s3://eodata/Sentinel-1/SAR/IW_GRDH_1S-COG/2025/02/13/S1A_IW_GRDH_1SDV_20250213T173043_20250213T173108_057881_0723EA_D430_COG.SAFE/` |
| `S2A_MSIL2A_20251022T095541_N0511_R036_T32PPV_20251022T132014` | `s3://eodata/Sentinel-2/MSI/L2A/2025/10/22/S2A_MSIL2A_20251022T095541_N0511_R036_T32PPV_20251022T132014.SAFE/` |
| `S1A_IW_GRDH_1SDV_20250905T173040_20250905T173105_060856_0793E3_8D7D_COG` | `s3://eodata/Sentinel-1/SAR/IW_GRDH_1S-COG/2025/09/05/S1A_IW_GRDH_1SDV_20250905T173040_20250905T173105_060856_0793E3_8D7D_COG.SAFE/` |

Every candidate also carries its exact STAC item URL of the form
`https://stac.dataspace.copernicus.eu/v1/collections/{collection}/items/{item_id}` in
the index; the full asset hrefs (SAFE-relative granule, measurement, annotation,
metadata, `Product` OData and thumbnail URLs) are in the 141 shortlist records and in
the raw snapshots.

## 8. Gaps, anomalies and ambiguities

1. **No S3-verified facts.** All sizes, checksums, S3 roots and object paths are
   catalogue-reported. No `HEAD`, range read, listing, ETag or version ID exists yet.
   The index `access` block records `s3_requests: 0`, `downloads: 0`, `jobs: 0`,
   `credits: 0`.
2. **Integrity cannot populate the manifest contract.** STAC `file:checksum` values
   are undecoded CDSE multihash-like strings: S2 band assets start `1620…` (32-byte
   digest), S1/XML assets start `1610…`, and `Product`/thumbnail assets start `d501…`
   (shorter digest). None is in the manifest's required `sha256:<64 hex>` or
   `md5:<32 hex>` form. All 539 candidates are flagged with this ambiguity. Pinning
   must wait for a verified checksum or an approved derivation rule.
3. **S1 processing baseline is absent.** Every one of the 146 S1 items lacks a
   `processing:baseline` property; STAC exposes only `processing:version: 01.00`,
   which is not a baseline. The baseline must come from the product manifest during
   an authorised verification step, so the proposed S1 pins have no revision value.
4. **S2 baseline is derived, not a property.** `N0500`/`N0511` are recovered from the
   item ID and S3 directory (`L2A_N0500` vs `L2A`), and `processing:version` is
   `05.00`/`05.11`. This is consistent across all 393 items but is not an explicit
   `processing:baseline` field.
5. **Duplicate processing instances.** Two S2 `(date, tile)` pairs and three S1
   `(date, orbit)` datatakes have multiple items. The S1 pairs are genuine datatake
   slices and are grouped. The S2 pairs are distinct reprocessing items with different
   IDs, cloud values, coverage and assets; one of each pair must be chosen explicitly.
6. **Missing thumbnail checksum.** Two S2C items (2025-02-12, OBU and NGU DRY) have a
   thumbnail asset without `file:checksum`; all other sizes are present. This is
   recorded per candidate rather than imputed.
7. **Coverage is an estimate.** The 21 × 21 bbox lattice is reproducible but not a
   projected polygon intersection; edge effects and the antimeridian/projection are
   not modelled. `0.99` is a heuristic full-coverage cut.
8. **LOK tile roles need confirmation.** The LOK bbox is covered 100 % by `T32NKP`
   but only 23.81 % by `T31NHJ` in the estimate. The approved workload requires both
   tiles, and both are reported, but whether `T31NHJ` contributes unique AOI area or
   only an overlap fringe should be settled before raster work.
9. **S1 availability is platform-dependent.** The S1B 2018-09-22 OBU datatake and the
   S1C 2025-03-27 NGU datatake are full-coverage and eligible, but the frozen core
   look is S1A. They are retained as evidence, not substitutes; changing that rule is
   a methodology decision, not a discovery decision.
10. **Cloud cover is scene-level.** The 40 % figure is a planning indicator, not a
    guarantee of AOI pixel validity. The two OBU wet-season windows have no S2 scene
    at or below 40 %, so their proposed pins are explicit fallbacks. SCL/CLD masks are
    recorded as assets but not evaluated.
11. **Reported totals include whole-product ZIPs.** S2 totals include a ~1.0–1.1 GB
    `Product` ZIP; S1 totals include a ~1.2 GB ZIP plus both COGs. They are not
    bounded measurement-only download estimates. The COG/band assets and their hrefs
    are the appropriate basis for Task 17 bounded access.
12. **STAC provenance varies.** `_private` and product UUID/name are inconsistently
    populated; UUIDs and names were recovered from the `Product` href and
    `file:local_path` where possible. Thumbnails point at a CREODIAS datahub asset,
    not S3.
13. **No page-limit truncation.** The largest response is 72 items; `run_live` would
    fail loudly at 100 rather than silently drop a page. No search used a server-side
    cloud or tile filter, so the pool is the full bbox/datetime return.
14. **Rate limiting is real.** CDSE's WAF returned `429` during development; the
    runner paces at 4 seconds and retries up to 8 times. Regeneration is intentionally
    slow and should not be looped.

## 9. Tests and no-access confirmation

Offline tests added in `tests/test_acquisition_discovery.py` (no network, no
credentials):

- coverage estimates for full, half and absent footprints;
- S2 field extraction (tile, baseline, processing version, cloud, coverage, asset
  count, total reported size) and eligibility;
- tile rejection outside the approved list; both LOK tiles accepted;
- missing cloud cover recorded without inventing a value;
- partial-footprint S2 deprioritisation behind a full-coverage scene;
- S1 `IW_GRDH_1S_B` eligibility without core-look status, SM-mode rejection;
- core-look gating on S1A and the proposed ascending orbit;
- datatake slice grouping with union coverage;
- gzip snapshot round-trip, request-body retention, snapshot byte/hash metadata;
- index totals, shortlist presence, 13 workload entries and the LOK replay record.

Results:

- Focused: `python -B -m unittest tests.test_acquisition_discovery -v` → 12 tests, OK.
- Full suite: `python -B -m unittest discover -s tests -q` → **136 tests, OK**.

No-access confirmation:

- The runner imports only standard-library HTTP (`urllib.request`) and targets the
  fixed public STAC search URL; it has no S3 client, no signing code and no credential
  or environment lookup.
- No authenticated request, S3 `HEAD`/`GET`/`LIST`, download, staging, clipping,
  processing, job or credit operation was performed.
- The index records `authentication: anonymous public STAC only` and zero S3
  requests, downloads, jobs and credits.
- `s3://eodata/...` strings appear only as catalogue hrefs copied from STAC, never as
  requests.

## 10. Repository state and next gate

Baseline `HEAD` and `origin/main`:
`2fe49095b024cf768d4785ba344f7e0c8c901b40`.

Files added by this task:

- `pilot/acquisition/discovery.py`
- `tests/test_acquisition_discovery.py`
- `docs/datasets/task19_stac_candidate_index.json`
- `docs/datasets/task19_stac_snapshots/` (24 `.json.gz` files)
- `docs/reports/task19_public_stac_candidate_discovery.md` (this report)

No existing workload, catalogue, manifest, methodology or access-control file was
modified.

Next gate — a separate, explicitly authorised step, not started here:

1. Researcher reviews the §7 proposals and confirms, per cell: one S2 scene per
   approved tile (including the LOK tile-role decision), one S1 core-look datatake
   (all slices), and how to treat the OBU wet-season S2 fallbacks and the S2/S1 date
   offset.
2. Resolve the S1 baseline and the S2 duplicate-processing choice.
3. Define an approved integrity rule for the CDSE checksum encoding, or obtain
   `sha256`/`md5` values from an authorised product manifest.
4. Only then perform bounded, authenticated S3 `HEAD`/range verification for the one
   exact pinned asset set, per the Task 17 controls. That step remains blocked until
   credentials, exact pinned assets and scope are supplied.

Discovery stops here: no production asset has been pinned, verified or downloaded.
