# Task 14 — Engineering Diagnostic and Pre-Pilot Readiness

**Date:** 2026-12-12. **Recommendation: NO-GO for requesting a paired runtime preflight.**
Blocker C is resolved for offline engineering agreement. Blockers A and B still require the
evidence listed in the [blocker register](pre_pilot_blocker_register.md). The researcher
approved the engineering diagnostic for G7 class/change route agreement only. That approval
grants neither runtime preflight nor research pilot execution.

## Route and resource review

- **A — Clip-safe routes:** The [specification](clip_safe_route_implementation_specification.md)
  describes individual bounded COG/JP2 and auxiliary reads for local CDSE, and pinned AOI/halo
  graph inputs and outputs for openEO. It defines common candidate S1 terrain correction and
  DEM, optical cloud/SCL and radar/invalid masks, `T32NKP` and `T31NHJ`, a 20 m EPSG:6933 alignment,
  and source/revision provenance. The tracked code contains no live reader or route runner.
  GDAL's public guide explicitly conditions JPEG2000 network efficiency on file layout.
  Registered local drivers and the API graph contract do not establish bounded reads, native
  mask equivalence, DEM identity or runtime agreement on either path.
- **B — Hard controls:** [CDSE quotas](https://documentation.dataspace.copernicus.eu/Quotas.html)
  and [credit guidance](https://documentation.dataspace.copernicus.eu/APIs/openEO/credit_usage.html)
  describe monthly entitlements and billing. [Organisation administration](https://documentation.dataspace.copernicus.eu/Applications/PlazaDetails/ManageOrg.html)
  describes distribution of shared credits; [federation accounting](https://documentation.dataspace.copernicus.eu/APIs/openEO/federation/backends/contract.html)
  describes usage reporting. Neither establishes a non-overrunning 500-credit project allowance.
  The [openEO API](https://api.openeo.org/1.2.0/) describes `budget` per request; this is not
  evidence of all-in aggregate enforcement for the actual backend/account. Client checks,
  serial admission, a ledger, alerts and cancellation are supplementary. The updated
  [resource plan](pilot_resource_enforcement_plan.md) leaves submission blocked. The repository
  has the storage design and 13-row ledger template; a quota-confined staging path, tested
  write bound and current headroom/peak measurements are still outstanding. No quota or
  scratch volume was provisioned or tested with imagery.

Public documentation reviewed on **2026-12-12**; no authenticated provider pages or jobs used.

## Implemented engineering agreement

[`pilot/agreement.py`](../../pilot/agreement.py) compares decoded local and openEO class arrays
only after verifying a separately pinned window contract and each recorded payload SHA-256.
The contract checks allowed cell identity, CRS, extent, affine, exact 20 m dimensions, AOI mask,
canonical null nodata, asset IDs/revisions, manifest, recipe and scorer/configuration identities.
It rejects both routes agreeing on the same wrong grid or narrowed mask. Hashes detect changes
to recorded payloads; they do not prove what a remote provider actually read or ran.

`compare_classes` compares water/non-water codes. `compare_changes` reuses the existing
`categorical_change` to derive `gain`, `loss`, `stable_water`, and `stable_non_water` on primary
2018/2025 windows of the same AOI and season. Both measure agreement only on common valid pixels
and return explicit `engineering_agreement` results. Missing pixels, one-route-only output and excluded
temporal pairs are counted separately; empty comparisons do not pass. The fixed diagnostic,
scoring safeguards, ≥98% class and ≥95% change thresholds remain unchanged. No scientific
classifier was fitted and no accuracy, independent validation or ecological result is claimed.

## Verification and next gate

**30 unit tests passed**: 15 new [synthetic agreement tests](../../tests/test_pilot_agreement.py)
and 15 existing [scoring tests](../../tests/test_pilot_scoring.py). Fixtures cover disagreement,
threshold boundaries, all four change codes, missing/nodata, affine/extent/pixel size mismatch,
deterministic results and digests, and integrity failures for tampered output or incomplete
source revisions. Repeat replay on actual route outputs is still unmeasured.

The [gate checklist](pre_pilot_gate_checklist.md), [approval register](researcher_approval_register.md)
and [decision log](decision_log.md) record the engineering approval. Before requesting paired
runtime preflight, obtain evidence of the actual provider guard, provision the bounded staging
controls, and prepare the frozen route package and G4 check. Any subsequent authorised preflight
must collect A's runtime evidence before the full execution decision.

**No real imagery was downloaded, staged or processed. No CDSE/openEO authentication or provider
jobs were initiated, and zero credits were consumed. No national work was begun.**
