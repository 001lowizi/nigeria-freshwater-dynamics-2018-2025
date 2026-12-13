"""Offline, resource-controlled CDSE acquisition components.

The package covers the four stages of the local acquisition route:

* ``workload`` - the approved 12 + 1 cell manifest;
* ``catalog`` - STAC/OData request builders and response parsers;
* ``manifest`` - versioned product identity, revision pinning and verification;
* ``resources`` / ``download`` - storage, concurrency, retry and streaming controls.

Nothing here performs an authenticated request, a download or a provider job unless
a caller explicitly supplies a transport and authorised inputs. Authentication
helpers only report variable *names* and redact values.
"""

from pilot.acquisition.auth import Redactor, presence_report
from pilot.acquisition.catalog import (
    CatalogueError,
    ProductRecord,
    ProductRevisionConflict,
    deduplicate,
    detect_duplicates,
    detect_overlaps,
    missing_s2_tiles,
    odata_products_url,
    parse_odata_entry,
    parse_stac_item,
    records_for_cell,
    stac_search_body,
)
from pilot.acquisition.manifest import (
    AcquisitionEntry,
    Manifest,
    ManifestError,
    ManifestMismatchError,
    assert_manifest_unchanged,
    build_manifest,
    entry_from_record,
    read_manifest,
    replay_entries_consistent,
    verify_manifest,
    write_manifest,
)
from pilot.acquisition.resources import (
    AggregateLedger,
    CellStorageGuard,
    SingleJobLock,
    StorageLimitExceeded,
)
from pilot.acquisition.workload import CELLS, WORKLOAD, WorkloadCell, get_cell

__all__ = [
    "AcquisitionEntry",
    "AggregateLedger",
    "CELLS",
    "CatalogueError",
    "CellStorageGuard",
    "Manifest",
    "ManifestError",
    "ManifestMismatchError",
    "ProductRecord",
    "ProductRevisionConflict",
    "Redactor",
    "SingleJobLock",
    "StorageLimitExceeded",
    "WORKLOAD",
    "WorkloadCell",
    "assert_manifest_unchanged",
    "build_manifest",
    "deduplicate",
    "detect_duplicates",
    "detect_overlaps",
    "entry_from_record",
    "get_cell",
    "missing_s2_tiles",
    "odata_products_url",
    "parse_odata_entry",
    "parse_stac_item",
    "presence_report",
    "read_manifest",
    "records_for_cell",
    "replay_entries_consistent",
    "stac_search_body",
    "verify_manifest",
    "write_manifest",
]
