# Task 39 — Historical reference acquisition and interpretation, Obubra 2018

**Date:** 2026-12-27 · **Pilot domain:** `NGA:OBU:2018` · **Starting commit:** `0bc68775150a67eabdf222689c271517426938b5`

**All 150 original points were inspected on dated, non-Sentinel imagery.** A 5 m March image resolves sand bars and channel margins that the previous coarse screening could not separate. Only 87 of the 150 centres have a passing Tier 1 Landsat surface-reflectance observation in both approved windows. Nine sites merit a channel-continuity check, nine a bar-versus-bank check and 18 closer examination of a seasonal contrast. These are visual review questions, not ecosystem labels.

**The release contains zero accepted labels.** The first pass was AI-assisted visual inspection, not a named independent human interpretation. There were no human submissions, no eligible fine site records and no completed second readings. The 150 remain unresolved; none was formally rejected. The 1,660 new sites are queued separately. No model-development rows, geographic split, fit, prediction or accuracy estimate were created.

**Use the evidence:** [review package](../../outputs/reference/PILOT-OBU-2018-TASK39/) · [reader guide](task39_reader_guide.md) · [150 site readings](../datasets/task39_obu_2018_image_readings.csv) · [15 six-view plates](../../outputs/reference/PILOT-OBU-2018-TASK39/panels/) · [110 product digests](../datasets/task39_obu_2018_reference_audit.json). Download the package locally and open `desk/index.html` in a browser. Keep coordinator notes away from blind readers.

## 1. What was actually acquired

The [35-entry investigation register](../datasets/task39_source_investigation.csv) records source, publisher, URL, dates, scale or resolution, terms and limitations including unsuccessful enquiries. The [acquisition manifest](../datasets/task39_acquisition_manifest.json) lists **197 cache records** with direct source URLs, acquisition UTC, bytes and SHA-256. Each raster receipt includes CRS, native window, transform, object length, ETag where available, exact HTTP ranges and a digest of the bytes transferred. A window digest is not a claim to have verified an entire remote scene. Acquisition ran on 2026-12-27 from 19:24:38 to 20:00:00 UTC.

**160 native single-band GeoTIFF windows + 37 metadata, historical vector and browse files.** Recorded transfers total **154,085,269 bytes**; the corresponding staged files occupy **37,191,078 bytes** (37,390,058 with receipts and local QA table). Data were read in bounded intervals and decoded locally. No full-scene archives, paid imagery, new CDSE/openEO jobs or cloud computation. Public read links for Planetary Computer assets were transient and are not stored in the published inventory. The [scene inventory](../../outputs/reference/PILOT-OBU-2018-TASK39/scene_inventory.csv) separates 57 scene/product records: 31 Landsat QA-only records, 22 displayed products and four rejected CBERS products. These are not 57 independent dates.

### 1.1 Images and dates

All dates below are **2018 capture dates**. The native windows span at least 8.273–8.387°E and 6.023–6.137°N, covering the pilot plus a margin. A rectangular footprint is not proof of visible ground. Native imagery remains local in `data/raw/task39/windows/`. Only rendered research views, measurements and metadata are delivered.

| Publisher / product | Date(s) and actual download | Resolution, licence | OBU use |
|---|---|---|---|
| INPE [CBERS-4 PAN5M](https://data.inpe.br/bdc/stac/v1/collections/CB4-PAN5M-L2-DN-1) and [PAN10M](https://data.inpe.br/bdc/stac/v1/collections/CB4-PAN10M-L2-DN-1), path/row 104/093 | 20 March and 14 October; two pan and six green/red/NIR crops, with XML | 5 m / 10 m; [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) per INPE collection | Both March products cover all original centres. Local translations applied for display. October products rejected. |
| INPE [CBERS-4 MUX](https://data.inpe.br/bdc/stac/v1/collections/CB4-MUX-L2-DN-1) | 20 August (105/093), 14 October (104/093); eight blue/green/red/NIR crops plus metadata and previews | 20 m; CC BY 4.0 | Both views heavily obscured. No dependable pilot surface delineation. |
| USGS EROS [Landsat 7 ETM+ C2 L2](https://doi.org/10.5066/P9C7I13B) | 1 and 17 January; 2 and 18 February; 6 March; 9 May; 14 and 30 September | 30 m; US public domain | Tier 1; scan-line gaps are explicitly masked. May is extra-window context only. |
| USGS EROS [Landsat 8 OLI C2 L2](https://doi.org/10.5066/P9OGBGM6) | 9 and 25 January; 10 February; 4 and 20 July; 22 September; 27 December | 30 m; US public domain | Both July scenes are Tier 2 and excluded from paired support. December is extra-window context. |
| USGS [Landsat Collection 1](https://www.usgs.gov/landsat-missions/landsat-collection-1) Tier 1 Level 1 via the Google public Landsat archive | L8: 9 and 25 January, 27 December. L7: 14 September. Four B8 pan windows plus MTL files. | 15 m; US public domain | Unmasked visual context. 25 January is the local alignment anchor; 27 December is the held-out alignment check, not evidence of the dry or wet study window. |
| [JAXA/EORC ALOS-2 PALSAR-2 v200](https://planetarycomputer.microsoft.com/api/stac/v1/collections/alos-palsar-mosaic/items/N07E008_18_F02DAR_MOS) | `N07E008_18_F02DAR_MOS`: HH, HV, date, mask and XML. Local centre dates **1 August (116)** and **29 August (34)**. | Nominal 25 m; JAXA ownership, acknowledge results; raw bands local | Wet L-band structural context at all 150 centres. A mosaic date varies by cell. No radar water or vegetation class inferred. |

Landsat C2 at WRS 188/056: **all 46 annual QA_PIXEL crops**, then five spectral bands and QA_RADSAT on 15 selected dates (136 windows total). The [full QA table](../../outputs/reference/PILOT-OBU-2018-TASK39/landsat_2018_qa.csv) lists the other 31 dates and their availability; only QA was downloaded for those. All in-window dates with at least one initial QA-passing legacy centre were included in the second pass. The USGS Level 1 STAC catalogue also returned 46 items, but the tested LandsatLook band URL returned HTML. The Planetary Computer Level 1 collection ends in 2013. We used free historical C1 pans rather than the AWS requester-pays alternative. C1 and C2 calibration and geometry are not interchangeable.

**Capture date correction.** The CBERS catalogue IDs carry 21 March, 21 August and 15 October. INPE's `viewing/center`, `image/timeStamp` and band filenames identify **20 March**, **20 August** and **14 October**. For example, March PAN5M viewing centre is `2018-03-20T09:49:11.995`; reception is `2018-03-21T01:40:34.983`. The register preserves both timestamps, plus the original scene ID. For PALSAR-2 the XML zero reference is 2014-05-24: 1,530 and 1,558 days decode to August 1 and 29. The full 1° tile also includes August 24, absent from the OBU centre readings. A January 1 annual catalogue timestamp is not used as its observation date.

**Image rejections are not site rejections.** October PAN5M has pronounced striping, 13.42% zero fill and 34.04% at DN 255 in the native OBU bounding rectangle. Each October PAN10M channel has approximately 94.6% at DN 255 and approximately 5.3% zero fill. The August MUX view shows cloud texture without interpretable terrain, and October MUX is nearly featureless with 93.8% blue-band saturation. These four products were acquired and inspected but excluded from the interpretation views.

### 1.2 Hydrography, records, photographs and finer imagery

- **Historical mapping actually acquired:** [OpenStreetMap](https://www.openstreetmap.org/copyright) via Overpass, 31 December 2017 and 31 December 2018. Way `30063042` and relation `2342812` provide two riverbank areas, including two island holes; way `79682494` is a Cross River line. The two snapshots have identical geometry and tags. They are not two hydrological observations. Their combined footprint within the approved polygon is about **8.924 km²**; **22** original centres fall inside, and **5** are within 30 grid metres of an edge on either side. This is a connectivity and positioning check only. A third query returned 31 road ways in a padded area; no weir, dam or canal record was found by that query. Incomplete mapping cannot exclude small works.
- **Authoritative sources:** the [Task 38 source inventory](../datasets/task38_source_manifest.json) and previously verified HydroATLAS/GDW/GLWD overlays were reused. [NIHSA](https://nihsa.gov.ng/request-data) provides station/period-specific hydrological information by request, subject to conditions and possible fees. No request, purchase or free dated OBU series resulted. The 2018 HDX/iMMAP settlement product covers Borno, Yobe and Adamawa, not the pilot. OCHA's checked flood series covers later years. No sufficiently detailed independent wetland or hydric-soil survey was obtained.
- **Aerial and sub-3 m checks:** [OpenAerialMap](https://api.openaerialmap.org/meta?bbox=8.284757,6.034714,8.375235,6.125283&limit=100) returned zero records at the pilot, across all indexed dates. The [Maxar Open Data](https://maxar-opendata.s3.amazonaws.com/?list-type=2&prefix=events/&delimiter=/) Nigeria events checked have footprints near 13.1°E/11.8°N and 5.0°E/9.3°N, outside OBU and the study year. No commercial archive order was placed.
- **Esri Wayback:** sampled 2018 releases r01, r09 and r17 returned **2010-12-11** as the source date for 0.5 m WV02 imagery. Later metadata queries yielded **2019-01-11** and **2020-01-10**. These are not 2018 observations. Requests were for footprint/attribution metadata, not offline tiles. Some endpoints timed out. This is not a claim that no commercial 2018 capture exists. Google Earth's [historical timeline](https://support.google.com/earth/answer/148094?hl=en) is a manual lead; no capture date or permitted bulk access was established. No tiles were copied.
- **Planet NICFI:** the [4.77 m Africa basemaps](https://developers.google.com/earth-engine/datasets/catalog/projects_planet-nicfi_assets_basemaps_africa) are subject to NICFI non-commercial purposes. The [Planetary Computer catalogue](https://planetarycomputer.microsoft.com/api/stac/v1/collections/planet-nicfi-visual) describes restricted access. No entitled 2018 OBU asset was obtained; a biannual mosaic would still need per-site capture provenance.
- **Ground and canopy evidence:** the 2018 OBU [GBIF](https://api.gbif.org/v1/occurrence/search?year=2018&decimalLongitude=8.284757,8.375235&decimalLatitude=6.034714,6.125283&hasCoordinate=true&limit=10) and [iNaturalist](https://api.inaturalist.org/v1/observations?nelat=6.125283&nelng=8.375235&swlat=6.034714&swlng=8.284757&year=2018&geo=true&photos=true&per_page=1) searches returned zero qualifying occurrences and zero georeferenced photographs respectively. GBIF's 24 all-date still-image records were older preserved specimens (1959–1981). NASA CMR returned no matching 2018 ATL08 vegetation or ATL13 inland-water granules. [GEDI](https://gedi.umd.edu/mission/mission-overview/) observations began in 2019. No inference about absence of the ecosystems, no personal field records published.

## 2. How the images were aligned and screened

All **150 × 42** Task 37 values, including original identifiers, `x`, `y`, row, column, provenance, target and provisional split, match the first 42 columns of the **150 × 101** Task 38 input. All 101 survive in order in [legacy_150_assessment.csv](../../outputs/reference/PILOT-OBU-2018-TASK39/legacy_150_assessment.csv). No point was relocated to improve agreement. Original coordinates are EPSG:6933 on the 437 × 575, 20 m lattice; review panels and their centre positions use WGS 84 / UTM zone 32N. The viewer projects all four actual footprint corners, not a nominal UTM square.

### Alignment evidence

INPE L2 uses system geometry. No orthorectified L4 scene was returned here. Unadjusted marks missed visible land features by several 20 m cells. Each March product was aligned separately to the 25 January Landsat 8 pan using texture correlation, without Sentinel data or reference classes. Red was the PAN10M registration channel. The procedure uses 60 × 60 chips at 15 m (900 m width), skips chip centres within 850 grid m of the historical river polygon, and alternates disjoint chip positions between January estimation and December checks. Normalised local peaks ≥0.25 are retained. A single median translation per product is applied only to the display transform. See [the chip log](../../outputs/reference/PILOT-OBU-2018-TASK39/registration_chips.csv).

| March product | Fit / separate check chips | East shift | North shift | Median / largest relative check residual |
|---|---:|---:|---:|---:|
| 5 m pan | 25 / 7 | −54.18 m | −27.39 m | 4.68 / 6.84 m |
| 10 m multispectral | 33 / 25 | −75.47 m | +12.99 m | 3.39 / 15.34 m |

These are **relative registration diagnostics**, not absolute control-point accuracy or class accuracy. The Landsat anchor itself has finite geolocation error. A global translation cannot correct local topography, line distortions, clouds or bar migration. The source windows and original coordinates retain their original transforms. Sites near a boundary still need footprint-level verification.

### Optical and radar support

The QA pass ignores the Landsat water flag. It rejects fill, dilation, cirrus where applicable, cloud, shadow, snow and medium/high confidence cloud or OLI cirrus. The display additionally requires unsaturated data, nonzero DNs in all five channels and blue surface reflectance in `[0, 0.18)`. This conservative visibility veto is a local display rule, not a water test. For example, 20 July passed initial QA at 126 centres but only 28 passed the display screen. Both July images remain Tier 2. Tier 1 dates only are considered for paired coverage. For each season the view with the greatest passing count in the native 5 × 5 neighbourhood is shown, conditional on a passing centre and breaking ties chronologically. Missing centres stay blank. Users may select any of the other dates.

Landsat surface reflectance uses `DN × 0.0000275 − 0.2` and the displayed combination SWIR1 / NIR / red. CBERS-4 false colour is NIR / red / green. PALSAR-2 uses the product XML conversion `20 log10(DN) − 83 dB`, with the mask for unusable pixels, and HH / HV / their difference for visualisation. PALSAR-2 never supplies a class. The [native observation table](../../outputs/reference/PILOT-OBU-2018-TASK39/legacy_native_observations.csv) has **2,400 records**, 15 optical dates and one L-band record per original centre. Of the 2,250 optical records, 1,501 fail the display screen, 229 are the selected seasonal panels, 252 are alternate in-window Tier 1 observations, 76 are Tier 2 and 192 are outside the windows. Screened values are blank. The Landsat and radar pixels are larger than a candidate cell; these are not 2,400 independent labels.

| Initial 150 sites | Count |
|---|---:|
| At least one passing dry Tier 1 date | 129 |
| At least one passing wet Tier 1 date | 100 |
| Both / dry only / wet only / neither | **87 / 42 / 13 / 8** |
| Both windows have a full passing 5 × 5 neighbourhood | 52 |
| March pan bright-neighbourhood alerts | 17 |
| PALSAR-2 mask permits a centre observation | 150 |

The March brightness alert (>10% of the 31 × 31 neighbourhood at DN ≥155) can also flag bright sand. Lack of the alert does not guarantee visibility. The site-by-site inspection found more problems than this simple flag.

## 3. What the 150 locations show

The [image readings](../datasets/task39_obu_2018_image_readings.csv) contain **150 distinct visual observations and open checks**, keyed by the original neutral Task 38 ID. The [plates](../../outputs/reference/PILOT-OBU-2018-TASK39/panels/) display 1.08 km per panel, including the registered March pan, March false colour, January pan, best passing dry and wet Tier 1 context, and August radar. The [900-row six-class matrix](../../outputs/reference/PILOT-OBU-2018-TASK39/six_class_review.csv) pairs each site's issue with the missing check for each class; it is a review checklist, not 900 independent interpretations. Neither a screen nor an automatically generated prediction supplies a proposal or acceptance.

| Main issue in the visual inspection | Sites | Why the positive class remains open |
|---|---:|---|
| Visibility | 45 | Cloud, cast shadow, haze or missing neighbourhood support can mimic water or hide cover. |
| Vegetation cover | 22 | Woody versus herbaceous structure and hydric soil are not both established. |
| Small feature | 19 | Narrow drainage, linear vegetation, shadow or an enclosed feature cannot be distinguished securely. |
| Seasonal contrast | 18 | Confirm actual connection, bank height and inundation rather than field use or a shaded hollow. |
| Land use | 14 | Separate crops, settlement or paths from wetland or water-control structures. |
| Edge | 14 | Position error and mixed support at banks, cover boundaries or side features. |
| Continuity | 9 | A broad or narrow thread is visible. Verify confinement and its footprint in the evidence window. |
| Exposed bar | 9 | Separate in-channel sediment from overbank land before interpreting any apparent seasonal transition. |
| **Total unresolved** | **150** | **0 formal site rejections; 0 accepted.** Each site appears in one primary issue group; concerns can overlap. |

### Concrete differences from Task 38

The five earlier river-stratum matches have different evidence when viewed at the centre. The last two illustrate why it would be unsafe either to trust a line blindly or to discard a river when a line is offset.

| Neutral ID / original ID | What the imagery adds |
|---|---|
| [OBU-043](../../outputs/reference/PILOT-OBU-2018-TASK39/panels/plate_05.jpg) · `T37-B01-T1` | 6.31 grid m from RiverATLAS but March ground is obscured. The historical main-river footprint is distant. No smaller tributary determination. |
| [OBU-036](../../outputs/reference/PILOT-OBU-2018-TASK39/panels/plate_04.jpg) · `T37-B10-T1` | In a bend between bright bar surfaces in January and March. The September view is blue; actual bar position at 20 m remains uncertain. |
| [OBU-143](../../outputs/reference/PILOT-OBU-2018-TASK39/panels/plate_15.jpg) · `T37-B12-T1` | March shows a sharp bank beside a broad bright bar. The point lies 36.38 grid m inside the old outline but lacks a passing September centre. |
| [OBU-031](../../outputs/reference/PILOT-OBU-2018-TASK39/panels/plate_04.jpg) · `T37-B13-T1` | A continuous transverse strip is visible in March and August. Neither seasonal Tier 1 surface-reflectance centre passes. |
| [OBU-138](../../outputs/reference/PILOT-OBU-2018-TASK39/panels/plate_14.jpg) · `T37-B20-T1` | A dark thread at the mark runs east of exposed January material. September and August also show the bend. OBU-083 lies only 63.25 grid m away on the same apparent reach; do not count the pair as independent features. |

**Other strata also carry useful leads.** [OBU-097](../../outputs/reference/PILOT-OBU-2018-TASK39/panels/plate_10.jpg), a natural-lake search point, is on an exposed inside-bend feature. Native SWIR1 reflectance falls from **0.383495 on 1 January** to **0.023410 on 14 September**. That does not distinguish an active bar from inundation outside the river. [OBU-119](../../outputs/reference/PILOT-OBU-2018-TASK39/panels/plate_12.jpg) has an inland September tongue; SWIR1 changes from **0.229165 on 25 January** to **0.029790 on 14 September**. [OBU-133](../../outputs/reference/PILOT-OBU-2018-TASK39/panels/plate_14.jpg) is an impoundment search point with a curved pocket behind a green rim (0.289583 to 0.045437 on those dates). Determining connection or engineered origin needs a finer independent record. [OBU-148](../../outputs/reference/PILOT-OBU-2018-TASK39/panels/plate_15.jpg) shows a curved dark thread and loop inland of the main channel. A cut-off and a connected side channel remain plausible. None of these observations proves a class or annual hydroperiod.

## 4. Sampling expansion and independence

[Candidate frame](../../outputs/reference/PILOT-OBU-2018-TASK39/candidate_frame.csv) · [support by arm](../../outputs/reference/PILOT-OBU-2018-TASK39/support_by_arm.csv) · [enrichment yield](../../outputs/reference/PILOT-OBU-2018-TASK39/enrichment_yield.csv)

| Arm | Sites | Blocks occupied | Dry Tier 1 | Wet Tier 1 | Both | Both full 5 × 5 |
|---|---:|---:|---:|---:|---:|---:|
| Frozen Task 37 | 150 | 130 | 129 | 100 | 87 | 52 |
| New probability | 1,276 | 638 | 1,094 | 866 | 754 | 433 |
| New targeted enrichment | 384 | 287 | 384 | 384 | 384 | 170 |
| **Total** | **1,810** | **638 distinct** | **1,607** | **1,350** | **1,225** | **655** |

**Probability design.** Two cells drawn uniformly without replacement per non-overlapping 20 × 20 pixel block, including 17-column and 15-row partial edges. Python `random.Random(20180339)` is an integer seed, not a date. Draw order is block-row major. The only exclusion before probability selection is the 150 frozen centres. All other 251,125 centres are eligible, including clouds, ordinary upland and likely non-target locations. No class quotas, optical filter, Sentinel response or predicted class. Each new inclusion probability is `2 / remaining block population`, with inverse weights summing to 251,125. That is a conditional frame, **not** a self-weighting sample of all Nigeria, and response bias remains to be assessed. Do not pool the unequal original selection probabilities or targeted points with these validation weights.

**Targeted search.** Seed `20180340`, block cycling, at least six pixels (120 grid metres) from every earlier site and every other addition in this arm. Restrict this arm, not the probability sample, to the 147,434 centres having a passing Tier 1 view in both windows. Keep rare-setting searches distinct from labels. Search settings and realised additions:

| Setting | Search rule, in selection order | Added |
|---|---|---:|
| Possible works | Gentle terrain outside mapped banks, within 15 pixels of historical road context and 300 grid m of a reach | 72 |
| Off-channel basin | >15 pixels beyond mapped banks, gentle upper-quartile local depression, >150 grid m from a reach | 96 |
| Tributary corridor | >10 pixels outside mapped main river and ≤40 grid m from a reach | 48 |
| Overbank margin | 1–18 pixels beyond the bank, low and gentle | 80 |
| Low, flat vegetated-setting search | >5 pixels beyond the bank, low, upper-quartile depression and slope ≤3° | 88 |

Gentle means ≤5° slope; low means elevation at or below the 40th percentile. Depression uses the frozen Task 37 smoothed-minus-local terrain calculation. The last setting seeks places to examine herbaceous and woody cover without assuming either is present. The dated road snapshot is an access cue, not proof of a dam. [Copernicus DEM GLO-30](https://doi.org/10.5270/ESA-c5d3d65) is a surface model, not a measure of water-table depth. Enrichment settings need not occur equally and are **training-only** after acceptance. A missing class, particularly natural ponds versus impoundments, may require another independently evidenced pilot area rather than denser local draws.

**Clustering.** No repeated pixels or IDs. Six original pairs are less than 120 grid m apart, including OBU-062/118 (82.46 m) and OBU-083/138 (63.25 m). Across the expanded set 557 sites have another centre within 120 grid m (326 pairs). These nearby probability and legacy positions remain in their original design. Counts are not counts of independent observations. The `nearest_other_site_grid_m`, `spatial_block`, mandatory feature `cluster_id` and parent `lineage_id` are complementary safeguards. No actual train/validation leakage rate is computable without accepted records.

**Attrition and replenishment.** Thirty accepted train and fifteen validation units per class require 270 usable units after losses. Under an explicit **planning scenario**, 40% usable yield and 90% retention after buffer/exclusions, the larger of `30 / 0.70` and `15 / 0.30`, divided by `0.40 × 0.90` and rounded up, gives **139 review opportunities per class** (834 across six in the idealised case). These are workload assumptions, not measured class frequencies or forced allocations. The frame was increased to 1,810. With actual submissions, the QC table recalculates gaps from retained blocks and clusters, caps planning yield at the lower of 40% and observed accepted/two-read rate and caps retention at the lower of 90% and observed retained fraction. A zero-yield review requests a source change rather than inventing a finite sample target. For shortfalls, draw a separately seeded additional probability wave from remaining cells with documented probabilities for validation; expand only training searches selectively for unusual settings. No finite point count alone guarantees representation.

## 5. Operational interpretation and QC

**Hand-off.** Provide each human reader a separate copy of [desk/](../../outputs/reference/PILOT-OBU-2018-TASK39/desk/), [blind/](../../outputs/reference/PILOT-OBU-2018-TASK39/blind/), [templates/](../../outputs/reference/PILOT-OBU-2018-TASK39/templates/) and [the reader guide](task39_reader_guide.md). Do not include prior registers, this report, the assisted observations, the full GIS or original IDs during blind reading. The viewer works offline, shows four linked panels, changes dates and view width, draws the original footprint, and saves/restores private sessions or exports CSV. `Next unread in first 150` traverses the original queue without showing ordinal targets. The [neutral worksheet](../../outputs/reference/PILOT-OBU-2018-TASK39/blind/interpretation_worksheet.csv) lists coordinates, dates, resolution, scale guidance, credits and fields for supporting evidence, alternative, uncertainty, interpreter, decision and reason. The full citation, source licence, original reference dates and support checks attach via `evidence_ids` to the [evidence ledger](../../outputs/reference/PILOT-OBU-2018-TASK39/templates/evidence.csv).

**GIS.** [Blind GeoPackage](../../outputs/reference/PILOT-OBU-2018-TASK39/blind/OBU_2018_blind.gpkg): 1,810 neutral centres and 1,810 footprints. [Coordinator GeoPackage](../../outputs/reference/PILOT-OBU-2018-TASK39/OBU_2018_review.gpkg): `candidate_frame`, `legacy_assessment`, `sampling_blocks`, `osm_bank`, `osm_centreline`, `osm_roads`. Both use EPSG:6933; 22 research JPEGs with `.jgw` and `.prj` companions use EPSG:32632. `blind/view_key.csv` links the codes to acquisition identity and caveats. Rendered colour is not an input to modelling or a substitute for the original measurements.

**Release rules.** Both readers work independently and cite specific supporting observations. For positive use, each must indicate high confidence, none/low uncertainty, a distinct named human identity, actual interpretation date, documented scale, alternative, evidence, counterevidence, inclusion reason and all required class criteria. An eligible survey or field/photo record needs known effective support ≤10 m, positional uncertainty ≤10 m, verified footprint, actual in-window 2018 capture date, publication or observer, source locator, licence and checked rights. Imagery in the VHR route must be finer than 3 m. Classes 4–6 require both seasonal windows. The supplied Landsat, CBERS, PALSAR, mapped context and Sentinel layers cannot qualify by being renamed as field records. Evidence authenticity, consent and ecological judgment require human verification beyond the program's structural checks.

**Conflicts and exclusion.** Conflicting class or inclusion decisions require a third distinct adjudicator. Two high-confidence readings must support the adjudicated outcome. A separate release reviewer checks the documents, assigns the underlying hydrologic feature cluster and records a dated rationale. Two documented exclusions plus release rejection are required for a rejected site. Unknown, mixed, obscured, low-confidence or incomplete records remain unresolved. Duplicate physical observation IDs across accepted sites withhold all affected rows. An unresolved or queued point is not a negative reference sample.

**Private ingestion.** Merge ledgers without redefining IDs. Place the five files named `primary.csv`, `secondary.csv`, `adjudication.csv`, `evidence.csv`, `release.csv` under `data/private/task39/submissions/`, with a header only where no rows exist. Keep original submissions separately. Then run:

```powershell
python -X utf8 -m pilot.classification.task39_review
```

The command checks the master against the published hash, uses the canonical geometry and domain, validates included rows through `reference_register_v1` and writes **only to `data/private/task39/checked/`**. An observation ID identifies the actual point observation, not its copy. Cluster IDs group sites on the same connected feature or survey unit. Lineage IDs group records sharing a parent capture or survey. The coordinator must harmonise these IDs before intake; string matching cannot discover disguised duplicates.

**Spatial partition.** Defer until each class has at least 45 eligible records. Run the existing `partition_register` on accepted sites only: 20-pixel blocks, 30% contiguous hold-out, seed `20180331`, one full block of buffer. Reject the proposed split if blocks violate separation, a feature cluster crosses sides or a parent evidence lineage crosses sides. Do not change the seed to obtain a favourable result. Validation admits only independent probability draws; legacy and enrichment sites landing there are excluded rather than moved to training. Require ≥30 training and ≥15 validation records, blocks **and** clusters per class. Only then release train/validation rows to the model table. An incompatible split, missing class or inadequate retained count leaves that table empty. This conservatism can require multiple reaches, catchments or independent campaigns for a class.

## 6. Accepted records and remaining blockers

| Ecosystem | Original search sites | Original sites with paired Tier 1 context | Accepted | Train | Validation | Remaining train / validation |
|---|---:|---:|---:|---:|---:|---:|
| River and stream | 25 | 14 | 0 | 0 | 0 | 30 / 15 |
| Natural lake and pond | 25 | 14 | 0 | 0 | 0 | 30 / 15 |
| Reservoir and artificial impoundment | 25 | 16 | 0 | 0 | 0 | 30 / 15 |
| Freshwater marsh | 25 | 11 | 0 | 0 | 0 | 30 / 15 |
| Swamp and vegetated wetland | 25 | 17 | 0 | 0 | 0 | 30 / 15 |
| Seasonally inundated floodplain | 25 | 15 | 0 | 0 | 0 | 30 / 15 |
| **Total** | **150** | **87** | **0** | **0** | **0** | **180 / 90** |

The first two numeric columns describe original search strata, not the eventual distribution of true classes. The [initial decisions](../../outputs/reference/PILOT-OBU-2018-TASK39/release/review_decisions.csv), [class-count table](../../outputs/reference/PILOT-OBU-2018-TASK39/release/class_counts.csv) and [quality summary](../../outputs/reference/PILOT-OBU-2018-TASK39/release/quality_summary.json) record 150 unresolved, 1,660 queued, zero eligible and zero rejected sites. The [accepted register](../../outputs/reference/PILOT-OBU-2018-TASK39/release/accepted_reference.csv) and [model table](../../outputs/reference/PILOT-OBU-2018-TASK39/release/model_development_validation.csv) have headers and no data rows. There is no final partition. The earlier 98/45/7 planned split has no standing as accepted data.

**What blocks fitting:**

1. No independently documented positive samples. The supplied 5 m/10 m images resolve some shape but miss the sub-3 m criterion. Wet optical gaps, registration uncertainty and ambiguous vegetation or origin require additional independent dates or ground/survey evidence.
2. Class 1 needs demonstrably confined, connected banks at the marked support. Classes 2–3 require reliable natural versus constructed origin, including an identified controlling structure for class 3. Classes 4–5 need vegetation structure and hydric soil/saturation evidence, with managed rice excluded. Class 6 needs a dated dry–wet connection outside the active channel. No class is currently verified.
3. No independent reader pair or release review, accepted spatial split, adequate class counts or leakage-free hold-out. Begin with the first 150 neutral IDs; commission no imagery through this workflow. If authoritative material cannot be secured for a rare local setting, seek an independent evidence partner or a separately approved wider pilot instead of manufacturing an OBU label.
4. Reference images must stay outside the feature stack used to evaluate the corresponding observations. The wet Sentinel-2 support limitation (22.22% joint-valid in the existing wet pilot) and differing radar terrain-correction chains still require an approved seasonal feature design and training-only adequacy checks. A fit requires separate approval even after the reference gates pass.

## 7. National reuse

The schema separates `domain`, `scope`, `country_iso3`, `cell_id`, `year`, `arm`, canonical projected coordinates and WGS 84 coordinates. `blind_id` is a neutral within-frame key, **not** a national identifier. Use `(domain, cell_id, sample_id)` plus the source and observation IDs for provenance. Keep a stable cross-year feature cluster even when the domain or year changes. Evidence-ledger joins require the domain as well as the neutral ID. The current intake explicitly rejects a different domain or year.

For a national programme, generate an independent frame per approved domain. Derive global block indices from the common snapped equal-area origin, handle tile boundaries once, keep connected features, survey lineages and cross-year repeated locations together, and check buffers across neighbouring tiles before any release. Derive local date windows, distances, image registration and access terms afresh. Maintain a representative probability component and distinct training-only rare-setting searches. Never extrapolate OBU selection weights, UTM zone, registration translations or observed eligibility rates nationwide. No national reference set was built here.

## 8. Reproduction, integrity and verification

From the repository root in the environment with GIS dependencies, the separate acquisition passes are `python -X utf8 -m pilot.acquisition.task39_evidence --quality` and `python -X utf8 -m pilot.acquisition.task39_evidence --images`. These are **not needed** with the completed cache. The first freezes the QA audit; dates for the second are explicit in the source module. Use the default command to verify cached files offline. Rebuilding from the complete local data uses:

```powershell
python -X utf8 -m pilot.acquisition.task39_evidence
python -X utf8 -m pilot.processing.task39_products --write
python -X utf8 -m unittest tests.test_task39 tests.test_task38 tests.test_task37 tests.test_reference_register
python -X utf8 -m unittest discover -s tests
```

The builder reuses the reviewed, versioned reading notes and does not create interpretations by rule. `--reuse-panels` keeps the 15 already-inspected sheets when the image transforms and centre order have not changed. Byte hashes describe this release; generated timestamps, GeoPackage metadata and font rendering may vary across builds. Runtime: Windows Python 3.12.10, TIFF window access via tifffile 2026.12.12, Rasterio 1.5.2, NumPy 2.5.5, SciPy 1.18.1, pyproj 3.8.0, Shapely 2.2.0, Pillow 13.0.0, GeoPandas 1.2.1 and pyogrio 0.13.0. The last two were loaded from the existing temporary GIS dependency directory for construction and targeted checks. The viewer requires only a modern browser and the local `desk/` folder.

| Asset | SHA-256 |
|---|---|
| [Native acquisition manifest](../datasets/task39_acquisition_manifest.json) | `fe50929312c71b05cc531aa3c9badfcde733f69d5e8b5a87cafb1895b19b01bf` |
| [150 image readings](../datasets/task39_obu_2018_image_readings.csv) | `6bc600171dd1d219ea4321c420a7ac31b699391bb69dbf44a049786ec0453fdd` |
| [Candidate frame](../../outputs/reference/PILOT-OBU-2018-TASK39/candidate_frame.csv) | `d2197f107bcbad63d632fd614871450d17bfbcd082867a7c48981e461636ed4c` |
| [Blind worksheet](../../outputs/reference/PILOT-OBU-2018-TASK39/blind/interpretation_worksheet.csv) | `196460e4c2c63df2ad0317dfc2a85614582c2265c05878b8465952e484c7f892` |
| [Blind GIS](../../outputs/reference/PILOT-OBU-2018-TASK39/blind/OBU_2018_blind.gpkg) | `ad964013c660141f1fc682be842c24e06ccb0a64c64c137b8aba63f76c608841` |
| [Coordinator GIS](../../outputs/reference/PILOT-OBU-2018-TASK39/OBU_2018_review.gpkg) | `29bb2e59103d0dc0286cb738d034c50decf1095d7c21b9024bc8726c57eda055` |
| [Reference audit](../datasets/task39_obu_2018_reference_audit.json) | `2e7540961c9c3128aacb4e08edd80953fea671b335d31fb480b9eb6253ca504c` |

The audit inventories **110 assets / 24,714,113 bytes** excluding itself, documentation and code. It preserves before/after results for 28 watched files, dry 12/12, wet 38/38 and Task 38 40/40 product checks. The first 150 sites match the frozen Task 37 SHA-256 `fdbfab5b867e97c68401a7d4680519c3cbb6a79012bc1af279454fad387b17df` and Task 38 enrichment SHA-256 `e8965b9e60910335c8a4ec824875ebe97f705077b175bf386a91968b4374098e`. The Task 38 product manifest still hashes to `34f9168d64436986b3bc3d8037b38751ba7bf155ab1e22a0f01158f735c14bff`.

The targeted suite passed **89/89** (22 Task 39 tests), covering cache integrity, capture dates, preservation, sampling design and spacing, centre evidence, masking, neutral hand-off, GIS validity, release gates and negative QC cases. Synthetic reader tests are in-memory contract fixtures with no real candidate IDs. A local Chrome check exercised the original-batch queue, direct site addressing, panel loading, criterion selection, draft navigation, session save and CSV export.

Full discovery in the standard Python 3.12 environment: **563 tests in 531.098 s, OK (555 passed, 8 skipped, 0 failures or errors)**. The optional GeoPandas/pyogrio geometry checks ran in the targeted environment. All **110/110 staged asset blobs** matched their recorded sizes and SHA-256 digests. The historical dry helper checked 143 files / 678,848,152 bytes: 142 matched, none missing, and the single expected pre-existing `data/aggregate_ledger.json` difference from the pre-wet baseline. No original product was overwritten. The native data, local caches and private field submissions are excluded from Git.

### Source acknowledgements

INPE CBERS-4 via Brazil Data Cube, CC BY 4.0: cropped, locally translated and contrast-stretched derivatives. Landsat imagery courtesy of the U.S. Geological Survey, delivered through the public Planetary Computer and Google Cloud archives. PALSAR-2 © JAXA/EORC, rendered and measured for this research; acknowledge JAXA ownership. Historical mapping and OSM-derived database content © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/), clipped and projected locally. This product incorporates data from the GDW database © Global Dam Watch (2024). The retained [Task 38 columns](task38_reference_data_acquisition_and_obu_mapping.md#1-acquisition-and-provenance) include HydroATLAS, GLWD and ESA WorldCover context. © ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium. These inherited comparison columns were not used as independent observations.
