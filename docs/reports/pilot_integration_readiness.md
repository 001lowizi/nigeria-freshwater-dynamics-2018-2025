# Controlled Pilot Integration Readiness — Task 13

**Date:** 2026-12-12. **Recommendation: NOT READY.** A bounded preflight, resource ledger and
offline scoring/encoding interface are prepared. Neither route, the resource controls nor a
scientific scorer is qualified for execution. This task does not grant access or authorise the
preflight, controlled pilot or national work.

## 1. Integration order and status

| Step | Contract and hand-off | Readiness |
|---|---|---|
| 1. Approved workload | Use the [12 + 1 manifest](../datasets/pilot_workload_manifest_proposal.md) as source of exact AOIs, years/windows and both LOK tiles. Freeze a scoped inventory of immutable IDs, tile/datatake keys and grid/recipe digests shared by both routes. | Manifest approved and unchanged; runtime inventory and recipe still to freeze. |
| 2. Local CDSE | Resolve individual COG/JP2 assets and necessary annotations against the inventory; use range-bounded input/DEM windows and a confined scratch path. | Specification prepared. Local RTC runtime, authenticated bounded reads and clipping/QA not verified. |
| 3. CDSE openEO | Resolve the same assets and masks in a bounded graph; export only aligned AOI fields and documented provenance for common offline scoring. | Specification prepared. Exact asset pinning, DEM/RTC, seam, grid, outputs and backend guard unverified. |
| 4. Feature contract | Align both outputs to the candidate EPSG:6933 grid and half-month reductions, with ordered dense optical/SAR features, explicit nulls, counts, geometry and source masks. | Schema implemented for scoring. Production of matching cubes and the paired [preflight](clip_safe_route_implementation_specification.md#4-small-paired-preflight--specification-only) remain untested. |
| 5. Frozen scorer | Pass both cubes to the same pinned scorer and compare checksums. Use the fitted/calibrated adapter only with authorised artifacts. The proposed engineering diagnostic is explicit and separate. | Offline interface and synthetic tests ready. No admissible training data, fitted model or calibration; the diagnostic requires explicit approval for engineering QC. |
| 6. Water/non-water | Map labels to water/non-water and carry indeterminate pixels as null. Test G7 `≥98%` on shared scorable support; independently report inventory parity, mask agreement and NDWI. | Mapping implemented; integration and measurements pending authorisation. |
| 7. Categorical change | Pair 2018 and 2025 by AOI and season on aligned common valid support; compare four-state results at `≥95%`. A missing or incomparable observation is never stable. | Encoding implemented; assembly and measurements pending. |
| 8. Determinism | Replay **#13 from #7** using exact ID revisions, output window, geometry, graph/runtime, masks, scorer, and configuration. Compare each route against itself within existing rules. | Replay defined; no route replay executed. |
| 9. Resource ledger | Before any access that stages or charges, use the [13-row ledger and control rules](pilot_resource_enforcement_plan.md). Preserve serial staging/job lock, all-in reservations, cancellation/settlement record, 20 GB and 500 credits. | Template prepared. No enforceable backend guard, signed G4 or bounded scratch path verified. Do not submit. |
| 10. QC/provenance | Record pinned IDs and checksums, tile/look sources, eligible and valid denominators, no-estimate/stop reasons, all G7 results, disk peak and settled charges for every attempted entry. | Reporting contract prepared; no results claimed. |

Resource and access guards precede both routes even though the ledger also follows each
stage's outputs. Reject a different manifest, mismatched IDs, checksums, missing scope or
budget proof before launch. Submit one authorised job at most and preserve unknown job states
in the ledger across restart. Stop on a failed guard, missing required AOI coverage,
unexpected support gap, access/QC failure or exposure. Preserve the reason and the pinned inputs;
resume only under the appropriate approval. Compare G7 with the unchanged
[gate checklist](pre_pilot_gate_checklist.md), including valid mask ≥99%, median NDWI difference
≤0.02 and ≥95% within ±0.05, exact inventory keys and 100% provenance. Missing common support is
recorded as not estimable, not agreement. The `<3` usable-observation flag remains report-only.

## 2. Decisions remaining

1. **Enforcement first:** obtain evidence of an enforceable all-in spending bound for the actual
   backend/account; configure and verify the single-dispatcher/ledger and quota-confined
   staging paths. Recheck and sign G4. The published CDSE allowance and `budget` field do not
   close the 500-credit blocker.
2. **Clipping and alignment:** get separate permission for scoped CDSE asset/entitlement checks
   and any bounded paid preflight **after** enforceable guards are in place. Verify local RTC
   and byte bounds, exact source revisions, common DEM/units/grid, and LOK fallback on both
   paths. A documentation capability, installed driver or limit forecast is not a route pass.
3. **Select the scoring scope:** explicitly accept the frozen engineering-only diagnostic for
   class/change parity, or separately authorise acquiring admissible training labels, fitting
   and freezing a real V3 scorer. Scientific accuracy, independent V4 evaluation and national
   work remain separate decisions. The engineering baseline does not replace the unified model.

Only after closing the applicable gates can the researcher issue separate explicit execution
authorisation. **No imagery was downloaded, no research processing was performed, no
CDSE/openEO authentication was attempted, no jobs were submitted and zero credits were
consumed.** Test results apply to the offline code only.
