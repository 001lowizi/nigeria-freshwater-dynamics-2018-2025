# Reference-sample collection workflow (schema `reference_register_v1`)

## Purpose

Collection register for one pilot cell: one row per proposed reference sample, with evidence provenance, review decision and spatial partition on the frozen 20 m EPSG:6933 lattice.

## Fields

- `sample_id`: stable string id, unique within the cell
- `cell_id`: pilot cell id, e.g. PILOT-OBU-2018-DRY
- `row`: int grid row of the sample pixel centre
- `col`: int grid column of the sample pixel centre
- `x`: float EPSG:6933 easting of the pixel centre
- `y`: float EPSG:6933 northing of the pixel centre
- `ecosystem_class`: int 1-6 from the frozen legend; 0 only when the interpreter withheld the class for insufficient evidence
- `water_permanence`: int 1-4 (permanent/seasonal/intermittent/insufficient) or 255 when the attribute does not apply
- `evidence_source`: one of ALLOWED_EVIDENCE_SOURCES; must be independent of this workflow's outputs
- `evidence_reference`: citation, image id/date or record id the interpretation used
- `interpretation_date_utc`: YYYY-MM-DD the interpretation was made
- `interpreter`: who or what produced the label (person/role, never a model)
- `confidence`: low|medium|high - interpreter confidence, not model confidence
- `notes`: free text
- `evidence_date`: YYYY-MM-DD of the evidence actually interpreted (image capture or record date); never the interpretation date
- `uncertainty`: none|low|medium|high - residual doubt about the assigned class after the evidence was weighed (interpreter uncertainty, not model confidence)
- `inclusion_decision`: include|exclude - review outcome; only include rows enter the spatial partition and any count
- `inclusion_reason`: why a row was excluded; mandatory when inclusion_decision is exclude, optional otherwise
- `partition`: train|validation|buffer|unassigned|excluded - written only by partition_register from the contiguous-block split

## Rules

- row/col must index a pixel whose centre lies inside the AOI
- sample_id must be unique; no two samples may share a pixel
- ecosystem_class must be a frozen legend code (0 or 1-6)
- evidence_source must be independent of the classification outputs
- train/validation assignment is made by spatial block, not per pixel
- evidence_date must be a real date on or before interpretation_date_utc
- ecosystem_class 0 (withheld) rows may never be included
- excluded rows must state an inclusion_reason
- partition values other than unassigned/excluded may only come from the buffered spatial partition
- interpreter and evidence_reference must not name a model, prediction or this workflow's outputs

## Independent evidence sources (licence and time limits)

### `higher_resolution_imagery_interpretation`

- what counts: Visual interpretation of sub-metre to sub-3 m imagery (e.g. commercial VHR archives, aerial photography) whose capture date is recorded per sample.
- licensing: The imagery itself is normally viewing-only and may not be redistributed; only the interpretation (coordinates, class, citation, capture date) may be recorded. Check the provider's terms for each capture used and cite the provider + capture id.
- temporal limitations: Capture dates are often unknown, uneven or far from the 2018 approved windows; a capture from another season cannot evidence 2018 hydroperiod and must not be used for permanence claims.
- supports: Ecosystem type (shoreline form, channel geometry, structure, vegetation structure) when the capture is dated to the season claimed.

### `published_reference_layer`

- what counts: A peer-reviewed or official published layer used as evidence for a sample (e.g. JRC Global Surface Water, national wetland inventories, published flood-extent maps).
- licensing: Record the exact product, version, citation and licence (typically CC BY / Copernicus free use with attribution); licence terms must be captured with the citation before the layer informs a label.
- temporal limitations: Most products are multi-year composites or reanalyses that blur the 2018 state; resolution is often coarser than the 20 m grid, so they support unit-level context, not a pixel-precise label.
- supports: Permanence corroboration and unit-level type context; never a sole pixel label at 20 m.

### `independent_hydrography_layer`

- what counts: An independently produced river/network layer (e.g. HydroSHEDS, OpenStreetMap waterways, national hydrography) used as network context for a sample.
- licensing: HydroSHEDS: CC BY 4.0 with attribution; OpenStreetMap: ODbL share-alike for derived databases - record which layer was used and under which licence.
- temporal limitations: Static layers carry revision dates that rarely match 2018, and positional accuracy is commonly coarser than 20 m; they evidence connectivity context, not the water state of a pixel in a date.
- supports: Network connectivity for the river/stream class; adjacency context for floodplains.

### `field_record`

- what counts: A dated, located observation made on the ground (survey point, stage/gauge record, wetland delineation note) with the observer named.
- licensing: Own or partner data: record owner, consent and any redistribution restriction with the record id.
- temporal limitations: Point-in-time evidence: it validly describes only its own date/season, and permanence claims need evidence spanning at least 2 distinct seasons.
- supports: Type and, when repeated across seasons, permanence.

### `expert_photo_record`

- what counts: Geotagged photographs with an exact timestamp taken by someone able to identify the freshwater setting.
- licensing: Photographer/rights holder must be recorded; publication and redistribution terms follow the rights holder.
- temporal limitations: Exact timestamp but ground truth at the camera point only; the visible extent may not cover the sample pixel or its season.
- supports: Type at the photo point; hydroperiod only if repeated across seasons.

## Permanence versus ecosystem type

- statement: water_permanence records how often water was observed at the pixel (1 permanent, 2 seasonal, 3 intermittent, 4 insufficient, 255 not applicable); ecosystem_class records what the freshwater ecosystem is (1 river/stream, 2 lake/pond, 3 reservoir, 4 marsh, 5 swamp, 6 seasonal floodplain). The two are separate fields, separate evidence and separate claims.

- permanence rules: Permanence other than 4 (insufficient) or 255 requires evidence dated across at least 2 distinct seasons - for this pilot, the 2018 dry window plus the 2018 wet window. A single season can only ever be recorded as insufficient (4) or 255. Permanent means water in every valid observation; seasonal means wet-season detections with none in the dry window; intermittent means detections in some observations of both.

- type rules: Type requires structural or contextual evidence independent of persistence: channel connectivity for class 1, basin geomorphology for class 2, an engineered structure for class 3, vegetation structure for classes 4 and 5, and adjacency to the network plus seasonal expansion for class 6. Persistence alone never establishes type (frozen exclusion rule 3).

- evidence date requirement: evidence_date makes both claims checkable: a permanence claim must be supported by rows whose evidence_date spans both seasons; a type claim must be supported by evidence whose date is compatible with the state described.

- seasonal vs intermittent: Seasonal (2) is a wet-season/dry-season pattern with a full dry phase; intermittent (3) is water present in only some observations without the clean two-season pattern. Recording either from one season is a schema violation, not an interpretation.

## Steps

1. Draw a spatially balanced proposal set over the AOI on the frozen
   20 m EPSG:6933 grid (row/col of the pixel centre); never sample
   from this workflow's own outputs.
2. Interpret each proposal against an independent source from the
   catalogue above, recording `evidence_date` of that source and the
   citation in `evidence_reference`.
3. Record `interpreter`, `interpretation_date_utc`, `confidence` and
   `uncertainty` for every row; withhold the class (0) rather than
   guess when the evidence is insufficient.
4. Review each row into `include`/`exclude` with a reason; excluded
   rows stay in the register for audit but never enter a count.
5. Run `partition_register` once per register freeze: it assigns
   train/validation/buffer by contiguous blocks with a buffer.
6. Check `register_summary`: a class may only be claimed when both
   minimums (30 train /
   15 validation) are met with spatially separated samples.

No row may be created by a model, a prediction or this workflow's
outputs; fixtures for tests live only inside the test module.
