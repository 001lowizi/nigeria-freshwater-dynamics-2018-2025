"""Evidence-first freshwater ecosystem classification for the pilot (Task 24).

Sub-modules, in the order the stage executes:

* ``legend``      - the frozen six-class hierarchical legend plus the
                    separate water-permanence attribute, per-class evidence
                    dimensions and the dry-window support statement;
* ``features``    - the feature frame built only from hash-verified outputs
                    of the frozen 20 m EPSG:6933 observation stack, with
                    missing features recorded explicitly;
* ``samples``     - the reference-sample schema, independence rules and the
                    spatially separated (blocked, buffered) partition;
* ``adequacy``    - the pre-fit decision: no fit without independent
                    reference evidence and per-class window support;
* ``model``       - the single documented Random Forest configuration;
* ``evaluation``  - confusion matrix and per-class accuracy on held-out
                    validation only;
* ``runner``      - ``run_pilot_classification``, the one entry point;
* ``maps``        - publication rendering, reachable only from a real
                    classified raster.

No module in this package acquires data, calls a provider, or relaxes the
frozen protocol, the frozen scoring configuration or the 20 m lattice.
"""
