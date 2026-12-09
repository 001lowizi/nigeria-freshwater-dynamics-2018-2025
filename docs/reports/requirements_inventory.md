# Requirements Inventory — Environment, Installed and Deferred Packages

Project: Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018–2025)
Environment: **reused** existing workspace `.venv` (Python 3.10.11, CPython, Windows 10/
11 x64) at `<workspace>\.venv` — no new virtual environment was created, per the
researcher's instruction to reuse existing packages.

Raw audit output: `environment_audit_postinstall.txt` (this folder).
Full freeze of the environment after this phase: `../requirements-environment-freeze.txt`.

---

## 1. Interpreter

| Item | Value |
|---|---|
| Python | 3.10.11 (MSC v.1929 64-bit, AMD64) |
| Executable | `<workspace>\.venv\Scripts\python.exe` |
| Platform | Windows-10-10.0.26300-SP0 |
| Disk at audit | 124.4 GB free of 237.3 GB |

## 2. Audit totals (target list of 48 packages)

| State | Count | Notes |
|---|---|---|
| Installed **before** this phase | 22 | pre-existing workspace packages |
| **Installed during this phase** (Tier A) | **9** | see §3 |
| Installed **after** this phase | **31** | all import successfully |
| Missing (deferred) | 17 | see §5 — each with rationale |
| Import failures | **0** | verified for all 31 |
| `pip check` | **clean** — "No broken requirements found." | |

## 3. Packages installed during this phase (Tier A — minimal, justified set)

| Package | Version | Why it was needed |
|---|---|---|
| pystac | 1.16.1 | STAC item/catalog handling for CDSE metadata probing and later tile selection |
| pystac-client | 0.9.1 | querying STAC APIs (CDSE `stac.dataspace.copernicus.eu/v1`) |
| aiohttp | 3.14.5 | async HTTP for efficient metadata harvests |
| fsspec | 2026.9.0 | filesystem/remote-file abstraction for ranged reads of raster stores |
| rasterstats | 0.21.0 | zonal statistics of rasters over watershed/admin polygons |
| statsmodels | 0.15.0 | time-series/trend and regression diagnostics (non-ML statistics) |
| seaborn | 0.13.2 | statistical plotting for the report figures |
| libpysal | 4.13.0 | spatial weights (neighbourhood structure for autocorrelation analysis) |
| esda | 2.7.0 | exploratory spatial data analysis (Moran's I etc.) for pressure mapping |

Install method: `pip install <pkg>` into the reused `.venv` only. No existing package was
upgraded, downgraded or removed; `pip check` remained clean afterwards.

## 4. Verified working core stack (pre-existing, unchanged — versions recorded)

| Category | Packages (version) |
|---|---|
| Scientific | numpy 2.2.6, pandas 2.3.3, scipy 1.15.3 |
| Plotting | matplotlib 3.10.9, seaborn 0.13.2 (new), statsmodels 0.15.0 (new) |
| ML (classical) | scikit-learn 1.7.2 |
| Geospatial vector | geopandas 1.1.4, shapely 2.1.2, pyproj 3.7.1, fiona 1.10.1, pyogrio 0.13.0 |
| Raster / array | rasterio 1.4.4, rioxarray 0.19.0, xarray 2025.6.1, netCDF4 1.7.4 |
| Remote sensing / access | pystac 1.16.1 (new), pystac-client 0.9.1 (new), requests 2.34.2, aiohttp 3.14.5 (new), fsspec 2026.9.0 (new) |
| Spatial statistics | libpysal 4.13.0 (new), esda 2.7.0 (new), rasterstats 0.21.0 (new) |
| Workspace extras | hda 2.40, pyflwdir 0.5.11, python-dotenv 1.2.4, PyYAML 6.0.4, pytest 9.2.0, Pillow 12.3.0, ipykernel 7.3.0 |

No deep-learning framework (PyTorch/TensorFlow/JAX) was installed or is present in the
target list — none is required by the approved scope.

## 5. Deferred packages (17 missing) and rationale

Installation is deferred until the acquisition stage, when the processing route is
approved. None of them blocks the readiness phase; each would be installed only if a
concrete step requires it.

| Package(s) | Deferred because |
|---|---|
| sentinelhub, openeo, earthengine-api, geemap | SDKs for cloud processing. The CDSE **openEO API works over plain HTTP** for discovery (probed); an SDK is only needed once a processing route is chosen and credentials exist. Earth Engine is not part of the approved data sources. |
| odc-stac, stackstac | Bulk STAC→array loaders built on dask; `pystac-client` + `requests` cover metadata needs now. Install only if server-side/openEO processing is rejected in favour of local stacking. |
| dask, distributed, duckdb, pyarrow, zarr, h5netcdf | Scale-out compute/columnar IO. Not required while queries are scoped to the study area; openEO offers server-side aggregation as the lighter alternative. Avoid unnecessary installs. |
| jupyterlab | `ipykernel` 7.3.0 is already present, so notebooks can be attached to an existing frontend; the full JupyterLab stack is deferred as optional. |
| plotly, folium | Interactive visualisation; static matplotlib/seaborn figures satisfy the report requirements. |
| networkx, scikit-image | No graph-analysis or image-morphology step exists in the approved scope. |

## 6. Reproducibility artifacts

| File | Content |
|---|---|
| `../requirements-environment-freeze.txt` | complete `pip freeze` of the environment after this phase |
| `environment_audit_postinstall.txt` | per-package status (installed/missing/version/import check), interpreter and disk info |
| `../requirements.txt` (workspace) | pre-existing workspace requirement list — untouched |
| `../requirements-lock.txt` (workspace) | pre-existing lock file — untouched |

**Change policy observed:** reuse working installs; no blind installs (every Tier A
addition is justified above); no unnecessary upgrades; exact versions recorded; imports
verified; no deep-learning frameworks.
