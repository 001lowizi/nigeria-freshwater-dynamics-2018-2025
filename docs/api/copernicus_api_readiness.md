# Copernicus API Readiness Note

Project: Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018–2025)

Evidence: `copernicus_probe_raw.json` (round 1), `copernicus_probe_round3_raw.json`,
`copernicus_probe_round5_raw.json`, `copernicus_probe_round6_raw.json`,
`copernicus_probe_round7_raw.json`, `copernicus_probe_round8_raw.json` — all raw probe
responses saved in this folder.

**Credential handling:** no credential, token, key or password was read, printed, logged
or stored at any point. `.env` key *names* in the workspace were noted only. All
authenticated endpoints were probed without credentials to determine whether they permit
anonymous access.

---

## 1. Endpoint status matrix

| Endpoint | URL probed | Method | Result | Implication |
|---|---|---|---|---|
| CDSE token | `identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token` | POST | **401 `invalid_client`** (no credentials) | Authenticated access remains to be checked at acquisition |
| CDSE OData root (v1.0) | `catalogue.dataspace.copernicus.eu/odata/v1.0/` | GET | 404 | Wrong path version — superseded (round 1) |
| **CDSE OData Products** | `catalogue.dataspace.copernicus.eu/odata/v1/Products` | GET | **200** with `@odata.count` (round 8) | **Anonymous metadata search works** — used for product counts below |
| CDSE STAC (catalogue host) | `catalogue.dataspace.copernicus.eu/stac` | GET | 200 (asset-level STAC root `cdse-stac`) | Valid STAC entry point |
| **CDSE STAC API** | `stac.dataspace.copernicus.eu/v1/` | GET/POST | 200; root links, conformance, queryables, `/api` | Primary STAC API for item search |
| STAC `/collections` | same host | GET | 200; **443 collections** when fully paginated (first page showed only 10 non-Sentinel entries) | Must paginate; collection IDs include `clms_*`, `ccm_*` |
| STAC `/search` (`sentinel-2-l2a`) | same host | POST | **200**, items with asset names (e.g. `AOT_10m`, `B02_10m`, `B03_10m`, `B04_10m`), `numberReturned=2`, `numberMatched=null` | Item search worked anonymously; these responses did not include total match counts |
| STAC `/search` (`sentinel-1-grd`) | same host | POST | **200**, S1A IW GRDH items returned | S1 GRD discoverable anonymously |
| openEO root | `openeo.dataspace.copernicus.eu/openeo/1.2/` | GET | **200**, API version **1.2.0**, backend billing = credits | Processing available after login |
| openEO `/collections` | same | GET | 200, **138 collections** incl. `SENTINEL2_L2A`, `SENTINEL1_GRD`, `SENTINEL2_L1C`, `ESA_WORLDCOVER_10M_2020_V1`, `ESA_WORLDCOVER_10M_2021_V2`, `COPERNICUS_30`, `CLMS_LC_GLOBAL_100M_YEARLY_V3` | Cloud processing route for large S2 stacks without local download |
| openEO `/account` | same | GET | requires login | Credits/account needed for execution |
| Sentinel Hub process API | `services.sentinel-hub.com/api/v1/process` | POST | **401** Bearer token required | Alternative processing route; needs its own credential |
| Copernicus CDS | `cds.climate.copernicus.eu/datasets/reanalysis-era5-land` | GET | 200 (catalogue) | ERA5-Land download via CDS API key (env key name present, value untouched) |
| Old `sentinels.copernicus.eu` mission docs | `/web/sentinel/missions/sentinel-1` and `/web/sentinel/missions/sentinel-2` | GET | 404 | Use the [CDSE documentation](https://documentation.dataspace.copernicus.eu/) instead |

## 2. Anonymous product availability over Nigeria (OData `$count`)

Query: `OData.CSC.Intersects(area=geography'SRID=4326;POLYGON((2.68 4.27,14.68 4.27,14.68 13.86,2.68 13.86,2.68 4.27))')`
plus collection and productType filters, `$count=true&$top=0` (metadata only — no
download):

| Collection / productType | 2018 | 2024 | 2025 |
|---|---|---|---|
| SENTINEL-2 `S2MSI2A` (L2A) | 19,907 | 20,704 | **27,839** |
| SENTINEL-1 `IW_GRDH_1S` | 2,090 | 2,086 | 2,256 |

The three tested years confirm that the catalogue returned both Sentinel product types.
Counts are products intersecting a screening rectangle, including overlaps and any
intersections outside Nigeria. They do not establish usable national coverage by tile,
month, season or year. For example, its northern edge is 13.86°N, while the local ADM1
snapshot reaches approximately 13.886°N. Use the verified national geometry for later
coverage checks.

## 3. Readiness verdict

| Capability | Status | Blocking? |
|---|---|---|
| Discover Sentinel-2/S1 metadata | Anonymous OData `$count` and STAC `/search` verified on sample queries | Metadata route established; usable coverage for every year still to be checked |
| Read Sentinel assets / run openEO processes | Authenticated access and entitlements not tested | Confirm route-specific credentials and quotas at the acquisition stage |
| CDS ERA5-Land download | Authenticated access not tested | Confirm account and applicable terms if the dataset is selected |
| Sentinel Hub route | Requires separate bearer token | Optional alternative |
| No-credential metadata dry-runs for query design | **Ready now** | No |

## 4. Candidate access routes for a controlled pilot

At acquisition, use OData counts for sizing and paginated STAC queries for an input
manifest limited to approved test areas, dates and bands. Confirm available cloud
metadata filters and compare them with pixel-level quality masks. Log product IDs and
versions, query or process parameters, dates, and output checksums where available.

- **Local:** read or stage only the pilot assets needed; measure transfer, memory,
  storage, processing time, and recoverability.
- **openEO/cloud:** run the equivalent workload server-side and export the pilot
  outputs and quality layers. Verify access to the same inputs, backend processing
  equivalence, account quotas, credits and export limits.

Use the [readiness report's controlled pilot design](../reports/research_readiness_report.md#9-task-7--processing-strategy-and-acquisition-gate)
to compare both routes before choosing the national architecture. The scientific
extent is all Nigeria; test areas may be regional. A download of the national Sentinel
archive is outside the plan for either route.
