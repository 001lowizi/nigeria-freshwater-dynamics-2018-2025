# Task 25 - classification readiness assessment (PILOT-OBU-2018-WET)

**Cell:** `PILOT-OBU-2018-WET` | **Fit permitted:** `false`

Assessment only: no classifier was fitted and no classification raster was produced.

## Observation state

- Dry window 2018-01-01..2018-03-31: **complete** - 12/12 frozen stack outputs verified (Task 24)
- Wet window 2018-07-01..2018-10-31: **missing** - 0/11 products verified locally
- More seasonal observations needed: `true`
  - wet-season products: 0 of 11 verified locally; the approved wet window (2018-07-01..2018-10-31) has no observations yet, so permanence can never exceed INSUFFICIENT (2 distinct seasons required) and class 6 stays unobservable
  - optical cloud shortfall: no vetted wet-season Sentinel-2 scene is at or below the 40 % planning limit (lowest 57.97 %, 2018-10-27), so the registered S2 scene is evidence-only; additional low-cloud wet-season optical scenes would reduce reliance on one cloudy scene

## Per-class readiness

| Class | Name | Wet observations | Reference | 20 m reliability | Claimable |
|---|---|---|---|---|---|
| 1 | River and stream ecosystems | missing | none (0 rows) | limited: channels narrower than the 20 m pixel mix with banks and vegetation, and the network-context evidence the class definition requires is absent from the feature stack | `false` |
| 2 | Natural lakes and ponds | missing | none (0 rows) | surface state is observable for water wider than a pixel, but the natural-versus-reservoir origin split is not evidenced by any 20 m feature in the approved stack | `false` |
| 3 | Reservoirs and artificial freshwater impoundments | missing | none (0 rows) | surface state is observable, but the engineered structure that defines the class is not present as a feature layer and cannot be inferred per pixel at 20 m | `false` |
| 4 | Freshwater marshes | missing | none (0 rows) | low: mixed water-vegetation pixels at 20 m carry the same dry-window index response as floodplain vegetation, and the class needs vegetation-structure plus wet-season evidence that is missing | `false` |
| 5 | Freshwater swamps and vegetated wetlands | missing | none (0 rows) | low: C-band cannot reliably detect water beneath dense vegetation (risk R9) and no land-cover layer evidences woody canopy at 20 m | `false` |
| 6 | Seasonally inundated freshwater floodplains | missing | none (0 rows) | not observable without wet-season observation: seasonality is the class definition and adjacency to the drainage network is decisive, neither of which a single dry window observes | `false` |

## Reference minimums

- Status: **none** (0 register rows)
- No class has any reference row; the frozen minimums (30 train / 15 validation per claimed class) are unmet for all six classes.

## Scientific gaps

- no independent reference samples exist for any of the six classes (register empty; minimums unmet everywhere)
- the single approved dry window supports no class at pixel level (frozen DRY_WINDOW_PIXEL_LEVEL_SUPPORTED is empty)
- the origin split (class 2 versus class 3) needs structure evidence that no layer in the approved feature stack carries
- sub-canopy water (class 5 context) is outside C-band capability (risk R9) and cannot be confirmed or denied by these sensors
- permanence versus ecosystem type must stay separate claims: persistence alone never establishes type (frozen exclusion rule 3)

## Frozen adequacy gate (Task 24)

- Fit permitted: `false`
- Independent reference samples: none exist. The repository contains no labelled reference set for the six-class legend (validation_reference_assessment.md); the only external point and polygon assets are approved comparison layers that may never serve as reference. A spatially balanced, independently interpreted sample set matching schema reference_samples_v1 is required before any supervised fit.
- Per-class dry-window evidence: no legend class is supported at pixel level from the single approved dry-season window (A single dry-season window observes standing water and dry-phase surface only; it cannot evidence seasonality, origin, network context or canopy structure, none of which the six legend classes can be defined without.). Unsupported classes: ['1', '2', '3', '4', '5', '6'].
