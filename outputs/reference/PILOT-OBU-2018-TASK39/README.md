# Obubra · 2018 reference review package

**For the coordinator:** give each interpreter a separate local copy of `desk/`, `blind/` and `templates/` plus [the field guide](../../../docs/reports/task39_reader_guide.md). Keep the rest with the coordinator until independent readings have closed. The original identifiers encode sampling targets. The comparison tables, prior diagnostic columns and assisted reading notes could bias readers.

**Start with `desk/index.html` in a browser** after downloading the folder, preserving the relative paths. GitHub's code preview does not run the viewer. No server, subscription or network connection is needed. Choose the correct reader role, then **Next unread in first 150**. Enter an `R` number from `blind/first_batch.csv` to return to a particular point. Four synchronised views can show any of 22 dated displays. Change the width to inspect landforms and connections beyond the original pixel. The 20 m footprint is a rectangle in the UTM display because the original grid is equal-area.

- **Save session** downloads a private JSON draft. **Resume** restores one matching this precise frame. **Export readings CSV** saves the reader's submission. The browser keeps an unsaved session only in memory. A filled form does not approve a label.
- For QGIS, open `blind/OBU_2018_blind.gpkg` and the JPEGs under `desk/images/` with their `.jgw` and `.prj` files. Assign **EPSG:32632** to the JPEG layers if the application does not detect it. Point and footprint layers are EPSG:6933; use on-the-fly reprojection. `blind/view_key.csv` identifies the source and limitations of each image.
- The [neutral worksheet](blind/interpretation_worksheet.csv) supplies date lists and coordinate information as an alternative to the viewer. Record independent external evidence in a private copy of `templates/evidence.csv`. The six positive ecosystem classes are not exhaustive of all land; use unresolved or documented exclusion when appropriate.

## Coordinator only

| File | Use |
|---|---|
| [candidate_frame.csv](candidate_frame.csv) | All sites, original/neutral IDs, coordinates, support dates, conditional probability weights, selection provenance and proximity. No target assignment for new sites. |
| [legacy_150_assessment.csv](legacy_150_assessment.csv) | All 101 original Task 38 fields plus site-specific observations and questions for the 150 legacy sites. Includes old Sentinel comparison columns; **never** give this to a blind reader. |
| [six_class_review.csv](six_class_review.csv) | Six unresolved evidence checks per original site. |
| [legacy_native_observations.csv](legacy_native_observations.csv) | Native-pixel Landsat observations with screened values blank, plus August PALSAR-2 measurements. |
| [15 image plates](panels/) | Six panels per original location, ordered by Task 38 neutral ID; the individual column dates are recorded on each row. |
| [OBU_2018_review.gpkg](OBU_2018_review.gpkg) | Management points and blocks with historical bank, centreline and road geometry. |
| [scene_inventory.csv](scene_inventory.csv) · [landsat_2018_qa.csv](landsat_2018_qa.csv) | Captures, reception dates, scene screening, source terms, quality counts and exclusions. |
| [support_by_arm.csv](support_by_arm.csv) · [enrichment_yield.csv](enrichment_yield.csv) | Coverage and spatially constrained candidate counts. |
| [release/](release/) | Public **empty** accepted and model tables, initial decisions, gaps and QC summary. Never edit these files to introduce labels. |

The [Task 39 report](../../../docs/reports/task39_reference_acquisition_and_interpretation.md) describes acquisition, interpretation and limitations. [Product checksums](../../../docs/datasets/task39_obu_2018_reference_audit.json) cover the generated assets, excluding this guide and the checksum file itself.

**Attribution:** INPE CBERS-4, CC BY 4.0, cropped and locally translated for review. Landsat data courtesy of USGS. PALSAR-2 © JAXA/EORC; rendered research views only. Historical OSM features and OSM-derived database content © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), available under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). This product incorporates data from the GDW database © Global Dam Watch (2024). Other inherited components retain their [Task 38 attributions](../../../docs/reports/task38_reference_data_acquisition_and_obu_mapping.md#1-acquisition-and-provenance).
