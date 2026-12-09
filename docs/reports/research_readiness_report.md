# Research Readiness Report

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018–2025)
**Phase:** Foundation/readiness (Tasks 1–7), revised after researcher review  
**Date:** 2026-12-09  
**Status:** Initial readiness audit accepted. This revision completes the documentation
follow-up. Acquisition and processing await separate authorisation.

---

## 1. Executive summary

**All Nigeria is the approved study area.** The primary annual 2018–2025 series will
apply a consistent Sentinel-based methodology to all eight years. JRC Global Surface
Water v1.5 provides a separate comparison through 2024.

- **Processing:** Local and openEO/cloud processing are candidates. A controlled pilot
  should compare both before selecting the national architecture (§9). Regional pilots
  are technical tests within the national study. A full national archive download is
  excluded.
- **Evidence:** The [literature matrix](../literature/literature_matrix.md) records the
  five mandated DOI records, first-online and issue dates, and content access for the
  22 studies. The [gap assessment](../literature/gap_assessment.md) uses supported
  findings and states the limits of the reviewed evidence.
- **Data readiness:** Copernicus metadata discovery worked in sample queries; usable
  national coverage by year and season and authenticated access still need checks.
  The [provenance checklist](../datasets/local_dataset_provenance_checklist.md) records
  which local inputs have national footprints and which are regional or incomplete.
- **Environment:** The initial audit verified 31 of 48 target packages in the existing
  Python 3.10.11 `.venv`, with zero import failures and a clean `pip check`.

---

## 2. Scope, objectives and constraints of this phase

The scientific study covers inland freshwater ecosystems across **all Nigeria**, from
2018 through 2025 inclusive. Regional areas can test technical workflows; national
results require national coverage and validation. Pressure estimates will be reported
as associations. Dynamic World and other mapped comparisons stay separate from
independent validation.

The initial audit covered the environment, packages, literature, dataset availability,
Copernicus metadata access, and methodological risks. This follow-up is limited to
documentary sources, read-only metadata inspection of existing local files, and report
updates. It did not start coding, acquisition, imagery downloads, classification, or
analysis. Decisions and remaining approvals are in the [decision log](decision_log.md).

---

## 3. Task 1 — Environment inspection

| Item | Finding |
|---|---|
| Python (project env) | **3.10.11** CPython, `<workspace>\.venv\Scripts\python.exe`, Windows x64 |
| System Python | 3.12.10 present but **not used** (project runs on `.venv`) |
| Target packages | 48 audited; **31 installed / 17 missing** after this phase |
| Import failures | **0** (all 31 verified by import at the initial audit) |
| `pip check` | clean |
| Disk | **124.4 GB free** of 237.3 GB at the initial audit; recheck before the pilot |
| Secrets | workspace `.env` / `.env.example` key **names** only inspected (WEKEO_USER/PASSWORD/TOKEN, CDSAPI_URL/KEY, EWDS_API_URL/KEY); **values never read, printed or stored** |
| Baseline files | `requirements.txt`, `requirements-lock.txt` present and untouched |

Evidence: `docs/reports/environment_audit_postinstall.txt`.

## 4. Task 2 — Package audit, installations, verification

- **Installed (Tier A, 9):** pystac 1.16.1, pystac-client 0.9.1, aiohttp 3.14.5,
  fsspec 2026.9.0, rasterstats 0.21.0, statsmodels 0.15.0, seaborn 0.13.2,
  libpysal 4.13.0, esda 2.7.0 — each justified (STAC metadata work, zonal statistics,
  time-series diagnostics, spatial autocorrelation, reporting plots).
- **Deferred (17):** sentinelhub, openeo, earthengine-api, geemap, odc-stac, stackstac,
  dask, distributed, duckdb, pyarrow, zarr, h5netcdf, networkx, scikit-image,
  jupyterlab, plotly, folium — rationale per group in
  `docs/reports/requirements_inventory.md` §5 (install only when the acquisition route
  is approved; no blind installs).
- **Verification:** all 31 import successfully with recorded versions; full freeze in
  `requirements-environment-freeze.txt`; `pip check` clean; no deep-learning framework
  present or added; no existing package modified.

## 5. Task 3 — Literature review and quality control

The [matrix](../literature/literature_matrix.md) covers 5 mandated and 17 supporting
papers. Its verification table links the DOI, first-online publication record, and
issue record for each mandated paper. Akinyemi and Ifejika Speranza (M2) appeared online
in 2024 and in a 2025 issue. Akinpelu et al. (M5) also has a 2024 indexed first-online
year and a 2025 issue; indexes disagree on the exact February day. Its abstract and
full text were not retrieved, so no methods or findings from M5 support the gap.

The reviewed evidence includes a **2018 southern Nigeria** Sentinel wetland map (M1),
a **national Landsat land-cover** study whose second change interval ends in 2022 (M2),
and continental studies with different periods, resolutions, and definitions (M3/M4).
The verified evidence in this corpus did not identify an annual national inland
freshwater extent and type series using a consistent Sentinel method for 2018–2025.
The [gap assessment](../literature/gap_assessment.md) explains the limits of that
conclusion and the implications for validation, land-cover comparisons, fragmentation
and environmental pressure. Differences in extent, classes, or error estimation prevent
transferring published regional figures directly to this study.

## 6. Task 4 — Dataset availability audit and mandated JRC GSW verification

The [dataset catalogue](../datasets/dataset_availability_catalogue.md) and
[JRC release notes](https://global-surface-water.appspot.com/download) distinguish:

- **JRC v1.4 historical Yearly History:** 1984–2021; no annual observations after 2021.
- **JRC v1.5 updated historical product:** 1984–2024. The revised 2016–2021
  Seasonality and corresponding Yearly History remain Collection 1-based; the
  2022–2024 extension uses **Landsat Collection 2**. Long-period summaries and annual
  history assets have different temporal support. There is no JRC annual value for 2025.
- **Implication:** Differences in calibration and processing, and spatially variable
  geolocation offsets around the 2021/2022 transition, can create apparent changes
  along shorelines and narrow rivers. Compare JRC and Sentinel open-water estimates on
  common spatial and temporal support with valid-observation masks. Report results by
  Landsat epoch. Combining JRC assets for a JRC-only history does not harmonise those
  epochs. The primary Sentinel series uses Sentinel observations for **all eight years**;
  JRC contributes no observations or gap fills to it.

ESA WorldCover offers two comparison epochs (2020 and 2021). Local CHIRPS daily files
have national footprints for three years only; the local ERA5-Land and GloFAS copies are
Benue-area subsets. The national ADM1 file is a reporting-boundary candidate. The local
HydroRIVERS directory did not open, and the local JRC seasonality footprint differs
from the prior manifest. The [provenance checklist](../datasets/local_dataset_provenance_checklist.md)
documents each reuse constraint, including the incomplete GRID3 point inventory.

## 7. Task 5 — Copernicus API readiness

Full detail: `docs/api/copernicus_api_readiness.md`; raw probes:
`copernicus_probe_raw.json` + rounds 3/5/6/7/8.

- **CDSE token endpoint:** returned 401 `invalid_client` without credentials in the
  initial audit. Authenticated asset access remains untested.
- **OData product search (anonymous):** `catalogue.dataspace.copernicus.eu/odata/v1/Products`
  returned product counts intersecting a screening rectangle in three tested years.
  S2 L2A: **19,907 (2018) / 20,704 (2024) / 27,839 (2025)**; S1 IW GRD: 2,090 /
  2,086 / 2,256. These counts do not establish usable national coverage in the test
  years or the other five years.
- **STAC API:** `stac.dataspace.copernicus.eu/v1/` returned 443 collections when
  paginated. June 2024 searches returned `sentinel-2-l2a` and `sentinel-1-grd`
  item metadata for the screening rectangle.
- **openEO:** API 1.2.0, **138 collections** incl. `SENTINEL2_L2A`, `SENTINEL1_GRD`,
  WorldCover 2020/2021, `COPERNICUS_30`; execution needs an account (billing in credits).
- **Sentinel Hub:** process API 401 (Bearer). **CDS:** ERA5-Land catalogue 200; download
  needs CDS API key.
- **Verdict:** the metadata route was demonstrated. Actual asset access, cloud job
  capabilities, quotas, and costs remain untested and are acquisition-stage checks.

## 8. Task 6 — Methodological risk register

See the [risk register](methodological_risk_register.md) for likelihood, impact,
evidence and mitigation. The decisions on extent and primary series are closed;
the remaining risks concern implementation and evidence quality.

| # | Risk | Why it matters |
|---|---|---|
| R1/R2/R18 | Sentinel temporal consistency and JRC comparison limits | Check valid observations and Sentinel baselines across all eight years; interpret Collection 1/2 comparison separately. |
| R3–R7 | Limited comparison epochs, validation bias, dependence, and causal overstatement | Independent reference sampling, error-adjusted area estimates, and association-only reporting. |
| R8/R9 | Cloud and vegetated-wetland detection limits | Document observation support and class-specific uncertainty. |
| R11/R12/R19 | Capacity, access, and route equivalence | Measure both routes on a controlled pilot before choosing national production. |
| R15/R20/R21 | Partial local coverage and misleading catalogue counts | Check actual footprint, dates, licence and usable observations against the national extent. |
| R16/R17 | Literature and biotic evidence limitations | Limit synthesis to verified sources and distinguish pressure proxies from measured ecological condition. |

## 9. Task 7 — Processing strategy and acquisition gate

| Candidate | Workflow to test | Main constraints to measure |
|---|---|---|
| Local processing | Use a tile/season manifest and read or stage only the needed scenes, bands or windows in bounded batches; retain outputs and provenance. | Transfer volume, peak disk and memory, runtime, intermediate storage, ability to resume or rerun. |
| openEO/cloud processing | Run an equivalent pipeline beside the archive and export comparable outputs, quality layers and processing metadata. | Input and algorithm parity, backend versions and supported operations, queue/runtime, job limits, credits, export and reproducibility. |

**Recommendation: run a controlled pilot before selecting the national architecture.**
After authorisation, choose small, contrasting test areas (e.g., humid south, a central
floodplain, and the drier north), including wet and dry conditions and early and late
study years. Hold area, dates, sensor products and vintages, masks, grid, compositing
rules, and expected outputs constant across routes. Record any unavoidable input or
backend differences and test their effect. Agree on tolerances in advance for observation
counts, valid-area masks, and agreement of comparable outputs. Measure end-to-end time
(including queues and transfer), failures/retries, storage, memory or cloud credits,
egress, and ease of replay. Compare quality first, then reliability and estimated
national cost/capacity. Record the route choice and evidence in the decision log. A
pilot does not authorise national acquisition or a national archive download.

Required acquisition-stage approvals include the pilot workload/caps and access,
selection of national inputs and validation references, and final method settings
for a consistent Sentinel series. See the [decision log](decision_log.md).

## 10. Evidence index

| Deliverable | Path (under `nigeria-freshwater-dynamics-2018-2025/`) |
|---|---|
| This report | `docs/reports/research_readiness_report.md` |
| Decision log | `docs/reports/decision_log.md` |
| Requirements inventory | `docs/reports/requirements_inventory.md` |
| Environment audit (post-install) | `docs/reports/environment_audit_postinstall.txt` |
| Environment freeze | `requirements-environment-freeze.txt` |
| Risk register | `docs/reports/methodological_risk_register.md` |
| Literature matrix (CSV / MD) | `docs/literature/literature_matrix.csv` / `.md` |
| Gap assessment | `docs/literature/gap_assessment.md` |
| Initial abstract snapshots | `docs/literature/shortlist_abstracts.md`, `semantic_scholar_abstracts.md`; use the matrix for corrected citations and access flags |
| Initial literature harvests | `docs/literature/openalex_*.json`, `crossref_*.json`, `semantic_scholar_supplement.json` |
| Dataset catalogue | `docs/datasets/dataset_availability_catalogue.md` |
| Local dataset provenance checklist | `docs/datasets/local_dataset_provenance_checklist.md` |
| Dataset probe evidence | `docs/datasets/dataset_endpoint_probe_raw.json` |
| Copernicus API readiness | `docs/api/copernicus_api_readiness.md` |
| API probe evidence | `docs/api/copernicus_probe_raw.json`, `copernicus_probe_round3/5/6/7/8_raw.json` |

## 11. Limitations of this readiness phase

1. This is a targeted literature review. Where only an abstract or bibliographic
   record was available, the matrix states the evidence level and the missing details.
2. Catalogue access and product date ranges do not establish national valid-pixel
   coverage or readiness to run authenticated jobs. The original scene counts were
   metadata spot checks with overlaps.
3. Local checks used headers, inventory and provider metadata. File completeness,
   decoded dates, valid coverage and several release identifiers still need validation
   before reuse.

---

**Stop point:** Documentation revisions complete. The pilot, acquisition, and analysis
have not begun.
