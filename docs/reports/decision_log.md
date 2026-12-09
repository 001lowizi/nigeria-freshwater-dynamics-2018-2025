# Readiness Decision Log

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of
Inland Freshwater Ecosystems in Nigeria (2018–2025)  
**Review date:** 2026-12-09. **Status:** Initial readiness audit accepted; this
follow-up authorises documentation corrections only.

## Decisions already approved

| Decision | Agreed position |
|---|---|
| Readiness audit | The researcher accepted the initial readiness audit. Acquisition and processing require separate authorisation. |
| Scientific extent and period | **All Nigeria, 2018–2025 inclusive.** Regional areas may be used for technical pilots. They do not redefine the study area or support national inference on their own. |
| Primary and reference series | Apply one consistent Sentinel-based methodology to all eight years. Use JRC Global Surface Water v1.5 for a separate open-water comparison through 2024; do not splice or use it to fill the primary series. |
| Interpretation and validation | Report environmental pressure relationships as associations. Keep comparison products, including Dynamic World, separate from independent validation. |
| Data and work limits | Keep the national Sentinel archive out of any download plan. This correction stage stops at documentation. |

## Corrections made

| Item | Change and record |
|---|---|
| JRC epochs | The [dataset catalogue](../datasets/dataset_availability_catalogue.md) separates v1.4 historical annual coverage (1984–2021), revised historical layers in v1.5, and the Landsat Collection 2 extension (2022–2024). It records calibration/geolocation and interpretation limits at the collection boundary, and that 2025 has no JRC counterpart. |
| Study area and processing | The [readiness report](research_readiness_report.md) and [API note](../api/copernicus_api_readiness.md) retain all Nigeria as the scientific extent, treat catalogue counts as spot checks, and propose the same limited workload for a controlled local versus openEO/cloud pilot. No national architecture has been selected. |
| Literature quality | The [literature matrix](../literature/literature_matrix.md) records bibliographic sources, first-online and issue dates, and content-access status. The [gap assessment](../literature/gap_assessment.md) uses supported evidence and limits its conclusions to the reviewed corpus. |
| Local reuse | The [provenance checklist](../datasets/local_dataset_provenance_checklist.md) distinguishes the files actually present from the sibling manifest. It records national suitability by role and identifies Benue/Makurdi extracts, time gaps, and metadata conflicts. These constraints carry into the [risk register](methodological_risk_register.md). |

## Outstanding acquisition-stage decisions

| Pending decision | Evidence needed before a decision |
|---|---|
| Pilot and access | Approve limited test areas, dates, workloads, acceptance thresholds, storage and spending caps. Confirm CDSE asset access and openEO account entitlements, and CDS/EWDS access only if those routes/products are selected. |
| National processing architecture | Compare both pilot routes using the same input vintages and processing rules. Use output agreement, usable coverage, reproducibility, job reliability, capacity and total cost to choose the route. |
| National inputs and primary method | Verify the national geometry and actual tile/year/season availability. Finalise Sentinel product versions, grid, seasonal windows, observation thresholds, and the Sentinel-1 role and missing-data rules consistently across 2018–2025. |
| Reference and local assets | Confirm JRC asset identifiers and the comparison protocol. Resolve outstanding provenance issues, approve each local file only for its verified coverage and role, and select consistent national ancillary releases where needed. |
| Validation and literature | Approve independent reference sampling and uncertainty reporting. Check unresolved full-text items and publication-date discrepancies before citing their unverified content or metadata as definitive. |
