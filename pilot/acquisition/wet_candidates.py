"""Task 25 - OBU wet-season candidate inventory from existing discovery records.

This module reads the **existing** public CDSE STAC discovery records written by
Task 19 (``docs/datasets/task19_stac_candidate_index.json`` and its snapshots),
optionally re-confirms the live public catalogue for the approved wet-season
window, and records for every candidate the fields the preparation stage needs:

- product identifier, acquisition date, sensor and platform;
- MGRS tile (Sentinel-2) or relative orbit and pass (Sentinel-1);
- cloud information where the product exposes it (Sentinel-2 only);
- spatial coverage of the approved AOI;
- the required assets and metadata for the approved acquisition design;
- whether the product is already downloaded and verified locally.

Nothing here downloads, pins, stages or processes imagery, and no product is
assumed to exist: availability comes from the recorded catalogue response or a
fresh anonymous STAC query, never from expectation. The approved window
(``PILOT-OBU-2018-WET``, 2018-07-01..2018-10-31), AOI, tiles and the Sentinel-1
core look are read from the frozen workload, never redefined here.
"""

from __future__ import annotations

from glob import glob
from hashlib import sha256
import json
from pathlib import Path
from typing import Mapping, Sequence

SCHEMA_VERSION = 1
CELL_ID = "PILOT-OBU-2018-WET"
WINDOW = {
    "start_inclusive": "2018-07-01",
    "end_inclusive": "2018-10-31",
    "end_exclusive_query": "2018-11-01",
}
DEFAULT_INDEX = Path("docs/datasets/task19_stac_candidate_index.json")
INVENTORY_PATH = Path("docs/datasets/task25_PILOT-OBU-2018-WET_candidate_inventory.json")

#: Assets the approved acquisition design stages for every Sentinel-2 L2A scene
#: (the six spectral bands used by the frozen feature pipeline, the scene
#: classification layer used for masking, the cloud-probability layer and the
#: three metadata objects). Recorded from the Task 20/22 acquisition manifests.
REQUIRED_S2_ASSETS = (
    "B02_10m",
    "B03_10m",
    "B04_10m",
    "B08_10m",
    "B11_20m",
    "B12_20m",
    "SCL_20m",
    "CLD_20m",
    "product_metadata",
    "granule_metadata",
    "safe_manifest",
)

#: Assets the approved acquisition design stages for every Sentinel-1 IW GRD
#: product (both measurement layers, the six annotation schemas the RTC step
#: reads, and the product manifest).
REQUIRED_S1_ASSETS = (
    "vv",
    "vh",
    "schema-calibration-vv",
    "schema-calibration-vh",
    "schema-noise-vv",
    "schema-noise-vh",
    "schema-product-vv",
    "schema-product-vh",
    "safe_manifest",
)

REQUIRED_ASSETS_BY_COLLECTION = {
    "sentinel-2-l2a": REQUIRED_S2_ASSETS,
    "sentinel-1-grd": REQUIRED_S1_ASSETS,
}


class InventoryError(ValueError):
    """Raised when the discovery records cannot be used as recorded."""


def required_assets(collection: str) -> tuple[str, ...]:
    """Return the assets the approved design stages for ``collection``."""
    try:
        return REQUIRED_ASSETS_BY_COLLECTION[collection]
    except KeyError as exc:  # pragma: no cover - guarded by tests
        raise InventoryError(f"Unknown collection: {collection!r}.") from exc


def load_cell_record(index_path: Path = DEFAULT_INDEX) -> dict[str, object]:
    """Load the approved wet-season cell record from the Task 19 index."""
    try:
        index = json.loads(Path(index_path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:  # pragma: no cover - guarded by tests
        raise InventoryError(f"Cannot read discovery index {index_path}: {exc}") from exc
    cells = index.get("cells")
    if not isinstance(cells, list):  # pragma: no cover - guarded by tests
        raise InventoryError("Discovery index has no 'cells' list.")
    for cell in cells:
        if isinstance(cell, dict) and cell.get("cell_id") == CELL_ID:
            return cell
    raise InventoryError(f"Discovery index has no cell {CELL_ID}.")


def _verify_output(record: Mapping[str, object], root: Path) -> dict[str, object]:
    """Check one acquisition record's local output: present, sized, digested."""
    output = record.get("output")
    if not isinstance(output, dict) or "path" not in output:
        return {"state": "not_downloaded", "path": None}
    path = Path(str(output["path"]))
    if not path.is_absolute():
        path = root / path
    if not path.is_file():
        return {"state": "not_downloaded", "path": str(output["path"])}
    size = path.stat().st_size
    expected_size = output.get("size_bytes")
    if expected_size is not None and size != int(expected_size):
        return {
            "state": "size_mismatch",
            "path": str(output["path"]),
            "size_bytes": size,
            "expected_size_bytes": expected_size,
        }
    expected_digest = output.get("sha256")
    if expected_digest is None:
        return {"state": "downloaded_unhashed", "path": str(output["path"]), "size_bytes": size}
    actual = sha256(path.read_bytes()).hexdigest()
    if actual != expected_digest:
        return {
            "state": "digest_mismatch",
            "path": str(output["path"]),
            "sha256": actual,
            "expected_sha256": expected_digest,
        }
    return {"state": "downloaded_verified", "path": str(output["path"]), "sha256": actual}


def local_status(
    item_ids: Sequence[str],
    *,
    root: Path = Path("."),
    manifest_paths: Sequence[Path] | None = None,
) -> dict[str, dict[str, object]]:
    """Report, per product, whether it is already downloaded and verified.

    Evidence is the committed acquisition manifests (Task 20 and Task 22) plus
    the files they point at. A product with no manifest record is reported as
    ``not_downloaded`` - absence of evidence is never read as availability.
    """
    wanted = set(item_ids)
    status: dict[str, dict[str, object]] = {
        item_id: {"state": "not_downloaded", "path": None, "evidence": []} for item_id in wanted
    }
    if manifest_paths is None:
        manifest_paths = [
            Path(p) for p in sorted(glob("docs/datasets/*PILOT*acquisition*.json"))
        ]
    for manifest_path in manifest_paths:
        try:
            manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:  # pragma: no cover - guarded by tests
            raise InventoryError(f"Cannot read manifest {manifest_path}: {exc}") from exc
        for record in manifest.get("records", []):
            item_id = record.get("item_id")
            if item_id not in wanted:
                continue
            result = _verify_output(record, root)
            result["evidence"] = [str(manifest_path)]
            result["asset_key"] = record.get("asset_key")
            status[str(item_id)] = result
    return status


def _candidate_record(
    candidate: Mapping[str, object],
    status: Mapping[str, Mapping[str, object]],
) -> dict[str, object]:
    """Project one discovery candidate onto the fields the task requires."""
    collection = str(candidate.get("collection"))
    item_id = str(candidate.get("item_id"))
    asset_keys = tuple(candidate.get("asset_keys") or ())
    required = required_assets(collection)
    missing_assets = [key for key in required if key not in asset_keys]
    state = status.get(item_id, {"state": "not_downloaded"})
    cloud_cover = candidate.get("cloud_cover")
    return {
        "item_id": item_id,
        "product_name": candidate.get("product_name"),
        "collection": collection,
        "sensor": "S2" if collection == "sentinel-2-l2a" else "S1",
        "platform": candidate.get("platform"),
        "acquisition_date": candidate.get("acquisition_date"),
        "datetime": candidate.get("datetime"),
        "mgrs_tile": candidate.get("tile"),
        "relative_orbit": candidate.get("relative_orbit"),
        "orbit_state": candidate.get("orbit_state"),
        "polarisations": candidate.get("polarisations"),
        "cloud_cover_percent": cloud_cover,
        "cloud_statistics": candidate.get("cloud_statistics"),
        "cloud_planning_limit_met": (
            None
            if cloud_cover is None
            else float(cloud_cover) <= 40.0
        ),
        "coverage_fraction": candidate.get("coverage_fraction"),
        "footprint_bbox": candidate.get("footprint_bbox"),
        "full_aoi_coverage": bool(candidate.get("flags", {}).get("full_aoi_coverage")),
        "eligible": bool(candidate.get("eligible")),
        "exclusion_reasons": list(candidate.get("exclusion_reasons") or []),
        "required_assets": list(required),
        "assets_present_in_catalogue": sorted(asset_keys),
        "required_assets_missing_from_catalogue": missing_assets,
        "metadata_missing": list(candidate.get("missing_fields") or []),
        "metadata_ambiguous": list(candidate.get("ambiguous_fields") or []),
        "reported_total_asset_size_bytes": candidate.get("total_asset_size_bytes"),
        "item_url": candidate.get("item_url"),
        "downloaded": state["state"] == "downloaded_verified",
        "local_state": state["state"],
        "local_path": state.get("path"),
        "local_evidence": list(state.get("evidence") or []),
    }


def _index_label(index_path: Path, root: Path) -> str:
    """Repo-relative label for the source index, so the record is portable."""
    path = Path(index_path)
    try:
        return str(path.resolve().relative_to(Path(root).resolve()))
    except ValueError:
        return str(path)


def fetch_live_ids(
    cell_id: str = CELL_ID,
    *,
    collections: Sequence[str] = ("sentinel-2-l2a", "sentinel-1-grd"),
) -> dict[str, object]:
    """Query the public CDSE STAC catalogue for the approved wet window.

    Anonymous catalogue metadata only: no authentication, no S3 request, no
    download, no job and no credit. The request body comes from the frozen
    workload so the window and AOI can never drift from the approved record.
    """
    from pilot.acquisition.discovery import (
        COLLECTIONS,
        STAC_SEARCH_URL,
        fetch_search,
        search_body,
    )
    from pilot.acquisition.workload import get_cell

    cell = get_cell(cell_id)
    result: dict[str, object] = {
        "checked_at_utc": _utc_now(),
        "endpoint": STAC_SEARCH_URL,
        "method": "anonymous POST /v1/search (public catalogue metadata)",
        "authentication": "none",
        "credits": 0,
        "downloads": 0,
        "jobs": 0,
        "s3_requests": 0,
        "collections": {},
    }
    collections_out = result["collections"]
    for collection in collections:
        if collection not in COLLECTIONS:  # pragma: no cover - guarded by tests
            raise InventoryError(f"Unsupported collection: {collection!r}.")
        payload, _date_header = fetch_search(search_body(cell, collection))
        features = payload.get("features") or []
        ids = sorted(str(f.get("id")) for f in features if f.get("id"))
        collections_out[collection] = {  # type: ignore[index]
            "number_returned": payload.get("numberReturned"),
            "matched": payload.get("context", {}).get("matched")
            if isinstance(payload.get("context"), dict)
            else None,
            "item_count": len(ids),
            "item_ids": ids,
        }
    return result


def _utc_now() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_inventory(
    *,
    index_path: Path = DEFAULT_INDEX,
    root: Path = Path("."),
    manifest_paths: Sequence[Path] | None = None,
    live_recheck: Mapping[str, object] | None = None,
) -> dict[str, object]:
    """Build the wet-season candidate inventory from the discovery records."""
    cell = load_cell_record(index_path)
    window = cell.get("window") or {}
    if dict(window) != WINDOW:
        raise InventoryError(
            f"Window for {CELL_ID} is {window!r}, expected the approved {WINDOW!r}."
        )
    candidates = list(cell.get("candidates") or [])
    if not candidates:  # pragma: no cover - guarded by tests
        raise InventoryError(f"No candidates recorded for {CELL_ID}.")

    item_ids = [str(c.get("item_id")) for c in candidates]
    status = local_status(item_ids, root=root, manifest_paths=manifest_paths)

    records = [_candidate_record(c, status) for c in candidates]
    records.sort(key=lambda r: (r["collection"], r["acquisition_date"] or "", r["item_id"]))

    index_bytes = Path(index_path).read_bytes()
    s1 = [r for r in records if r["collection"] == "sentinel-1-grd"]
    s2 = [r for r in records if r["collection"] == "sentinel-2-l2a"]
    s1_core = [
        r
        for r in s1
        if r["orbit_state"] == "ascending"
        and r["relative_orbit"] == 30
        and r["full_aoi_coverage"]
    ]
    s1_groups = (cell.get("s1") or {}).get("recommendations", {}).get("groups", [])

    inventory: dict[str, object] = {
        "schema_version": SCHEMA_VERSION,
        "stage": "task25_wet_season_candidate_inventory",
        "cell_id": CELL_ID,
        "window": dict(window),
        "generated_from": {
            "discovery_index": _index_label(index_path, root),
            "discovery_index_sha256": sha256(index_bytes).hexdigest(),
            "discovery_index_generated_at_utc": _index_generated_at(index_path),
            "note": (
                "Candidate records are catalogue metadata from the Task 19 public "
                "CDSE STAC discovery. Nothing has been downloaded, pinned or "
                "verified against S3 by this inventory."
            ),
        },
        "required_assets": {
            "sentinel-2-l2a": list(REQUIRED_S2_ASSETS),
            "sentinel-1-grd": list(REQUIRED_S1_ASSETS),
            "source": (
                "asset keys actually staged for PILOT-OBU-2018-DRY in "
                "docs/datasets/task20_PILOT-OBU-2018-DRY_acquisition.json and "
                "docs/datasets/task22_PILOT-OBU-2018-DRY_acquisition_*.json"
            ),
        },
        "live_recheck": live_recheck,
        "summary": {
            "candidates_total": len(records),
            "sentinel_1_candidates": len(s1),
            "sentinel_2_candidates": len(s2),
            "sentinel_1_core_look_full_coverage": len(s1_core),
            "sentinel_1_core_look_dates": sorted(
                {str(r["acquisition_date"]) for r in s1_core}
            ),
            "sentinel_2_full_aoi_coverage": sum(1 for r in s2 if r["full_aoi_coverage"]),
            "sentinel_2_at_or_below_40_percent_cloud": sum(
                1 for r in s2 if r["cloud_planning_limit_met"] is True
            ),
            "sentinel_2_lowest_cloud_percent": min(
                (float(r["cloud_cover_percent"]) for r in s2 if r["cloud_cover_percent"] is not None),
                default=None,
            ),
            "downloaded_and_verified": sum(1 for r in records if r["downloaded"]),
            "required_assets_missing_anywhere": sorted(
                {
                    key
                    for r in records
                    for key in r["required_assets_missing_from_catalogue"]
                }
            ),
        },
        "recommendation_record": {
            "sentinel_1_anchor_item_ids": list(
                ((cell.get("s1") or {}).get("recommendations") or {}).get("anchor_item_ids", [])
            ),
            "sentinel_1_anchor_sensing_date": (
                (cell.get("s1") or {}).get("recommendations") or {}
            ).get("anchor_sensing_date"),
            "sentinel_1_core_look_full_coverage_dates": list(
                ((cell.get("s1") or {}).get("recommendations") or {}).get(
                    "core_look_full_coverage_dates", []
                )
            ),
            "sentinel_1_group_count": len(s1_groups),
            "sentinel_2_primary_item_id": (
                ((cell.get("s2") or {}).get("recommendations") or {}).get("T32NMM") or {}
            ).get("primary_item_id"),
            "sentinel_2_basis": (((cell.get("s2") or {}).get("recommendations") or {}).get("T32NMM") or {}).get("basis"),
            "shortlist_item_ids": list(cell.get("shortlist_item_ids") or []),
        },
        "candidates": records,
    }
    return inventory


def _index_generated_at(index_path: Path) -> str | None:
    try:
        index = json.loads(Path(index_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):  # pragma: no cover - guarded by tests
        return None
    value = index.get("generated_at_utc")
    return value if isinstance(value, str) else None


def check_against_live(
    inventory: Mapping[str, object], live_ids_by_collection: Mapping[str, Sequence[str]]
) -> dict[str, object]:
    """Compare an inventory's catalogue IDs with a fresh public STAC response."""
    result: dict[str, object] = {}
    for collection, live_ids in live_ids_by_collection.items():
        recorded = sorted(
            str(r["item_id"])
            for r in inventory["candidates"]  # type: ignore[index]
            if r["collection"] == collection
        )
        live = sorted(str(i) for i in live_ids)
        result[collection] = {
            "recorded_count": len(recorded),
            "live_count": len(live),
            "identical": recorded == live,
            "only_recorded": sorted(set(recorded) - set(live)),
            "only_live": sorted(set(live) - set(recorded)),
            "recorded_ids_sha256": sha256("\n".join(recorded).encode("utf-8")).hexdigest(),
            "live_ids_sha256": sha256("\n".join(live).encode("utf-8")).hexdigest(),
        }
    return result


def write_inventory(inventory: Mapping[str, object], path: Path = INVENTORY_PATH) -> Path:
    """Write the inventory JSON deterministically (sorted keys, LF endings)."""
    text = json.dumps(inventory, indent=1, sort_keys=True, ensure_ascii=True) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def main(argv: Sequence[str] | None = None) -> int:  # pragma: no cover - CLI
    import argparse

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--index", type=Path, default=DEFAULT_INDEX)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--out", type=Path, default=INVENTORY_PATH)
    parser.add_argument(
        "--live",
        action="store_true",
        help="re-confirm availability on the public CDSE STAC catalogue (anonymous, 0 credits)",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    inventory = build_inventory(index_path=args.index, root=args.root)
    if args.live:
        live = fetch_live_ids()
        ids = {
            collection: record["item_ids"]
            for collection, record in live["collections"].items()  # type: ignore[union-attr]
        }
        live["comparison"] = check_against_live(inventory, ids)
        inventory["live_recheck"] = live
    write_inventory(inventory, args.out)
    summary = inventory["summary"]
    print(f"wrote {args.out}")
    print(json.dumps(summary, indent=1, sort_keys=True))
    if args.live:
        print(json.dumps(inventory["live_recheck"]["comparison"], indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
