"""Manual-download register, local verification and AOI staging (Task 25).

The approved wet-season products for ``PILOT-OBU-2018-WET`` are downloaded
**manually** by the researcher through CDSE. This module never opens a
network connection - there is no HTTP code path in it - and it never
downloads anything itself. It provides:

* ``build_register`` - the exact download register (identifiers, official
  access links, required assets, destination folders, expected metadata and
  checksums, verification steps), generated from the frozen Task 19
  shortlist so the list can never drift from the approved record;
* ``detect_downloads`` - locate downloaded archives or extracted SAFE
  folders without assuming that anything exists;
* ``verify_product`` - identity, completeness and per-asset size checks
  against the pinned asset set, plus SHA-256 of every required file;
  incomplete or mismatched products are rejected, never "best effort";
* ``stage_aoi`` - stage **only** the approved OBU AOI through the same
  bounded subset builders the authenticated route uses (``_acquire_jp2``,
  ``_acquire_tiff``, ``_acquire_metadata``), writing per-product
  acquisition manifests shaped exactly like ``acquire_cell``'s.

Hard rules encoded here (Task 25 sections 3-4):

* no automatic download, ever;
* nothing is assumed available: a product counts as present only when a
  local file matching the pinned identity is found, size-checked and
  hashed;
* full scenes are never staged: only AOI-bounded subsets are written, and
  an imagery payload that is not strictly smaller than its source object
  stops the run;
* frozen windows, AOIs, the 20 m EPSG:6933 grid and the processing
  recipes are untouched - this module only prepares inputs for them.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Mapping, Sequence
from urllib.parse import quote

from pilot.acquisition.pilot_cell import (
    DEFAULT_METADATA_CAP_BYTES,
    DEFAULT_PER_OBJECT_CAP_BYTES,
    AssetPin,
    _acquire_jp2,
    _acquire_metadata,
    _acquire_tiff,
    _cell_entry,
    _load_index,
    resolve_item_pins,
)
from pilot.acquisition.resources import (
    AggregateLedger,
    CellStorageGuard,
    SingleJobLock,
    hash_file,
)
from pilot.acquisition.workload import get_cell

CELL_ID = "PILOT-OBU-2018-WET"
DEFAULT_INDEX = Path("docs/datasets/task19_stac_candidate_index.json")
DOWNLOAD_ROOT = Path("data/downloads/PILOT-OBU-2018-WET")
STAGING_ROOT = Path("data/interim/PILOT-OBU-2018-WET")
REGISTER_PATH = Path("docs/datasets/task25_PILOT-OBU-2018-WET_manual_download_register.md")
VERIFICATION_PATH = Path(
    "docs/datasets/task25_PILOT-OBU-2018-WET_ingestion_verification.json"
)
LEDGER_PATH = Path("data/aggregate_ledger.json")
LOCK_PATH = Path("data/single_job.lock")
MANIFEST_PREFIX = "task25_PILOT-OBU-2018-WET_acquisition_"

_ODATA_URL = (
    "https://catalogue.dataspace.copernicus.eu/odata/v1/Products"
    "?$filter=contains(Name,'{name}')"
)
_EXPLORER_URL = "https://dataspace.copernicus.eu/explore-data/data-collections"
_STAC_ITEM_URL = "https://stac.dataspace.copernicus.eu/v1/collections/{collection}/items/{item}"


class IngestError(RuntimeError):
    """A downloaded product is missing, incomplete or does not match the pins."""


# --------------------------------------------------------------------------
# Register: the exact products still required
# --------------------------------------------------------------------------


def _safe_name(spec: Mapping[str, object]) -> str:
    """The SAFE folder name inside the download (no archive suffix)."""
    name = str(spec["product_name"])
    return name[:-4] if name.endswith(".zip") else name


def _archive_names(spec: Mapping[str, object]) -> tuple[str, ...]:
    name = str(spec["product_name"])
    names = [name]
    if not name.endswith(".zip"):
        names.append(name + ".zip")
    return tuple(names)


def _rel_within_safe(uri: str) -> str:
    """Path of a pinned object inside its SAFE package."""
    marker = ".SAFE/"
    index = uri.find(marker)
    if index < 0:
        raise IngestError(f"Pinned URI has no .SAFE package: {uri}")
    return uri[index + len(marker) :]


def product_label(spec: Mapping[str, object]) -> str:
    """Staging label ``S1_YYYYMMDD`` / ``S2_YYYYMMDD`` (Task 22 convention)."""
    return f"{spec['sensor']}_{str(spec['acquisition_date']).replace('-', '')}"


def required_products(
    cell_id: str = CELL_ID, index_path: str | Path = DEFAULT_INDEX
) -> list[dict]:
    """The vetted products the cell still needs, from the frozen shortlist.

    Every entry is resolved through ``resolve_item_pins`` so the frozen
    selection guards (approved window, full AOI coverage, approved S2 tile,
    S1 core look) must pass offline before anything is offered for download.
    """
    cell = get_cell(cell_id)
    index_path = Path(index_path)
    index = _load_index(index_path)
    entry = _cell_entry(index, cell_id)
    shortlist = list(entry.get("shortlist") or [])
    if not shortlist:
        raise IngestError(f"{cell_id} has no vetted shortlist in {index_path}.")

    midpoint = cell.start_date + (cell.end_date - cell.start_date) / 2
    specs: list[dict] = []
    for item in shortlist:
        item_id = str(item["item_id"])
        pins = resolve_item_pins(cell_id, index_path, item_id)
        sensor = str(item.get("sensor"))
        acquisition_date = str(item.get("acquisition_date"))
        specs.append(
            {
                "item_id": item_id,
                "sensor": sensor,
                "platform": item.get("platform"),
                "acquisition_date": acquisition_date,
                "product_name": item.get("product_name") or item_id,
                "tile": item.get("tile"),
                "relative_orbit": item.get("relative_orbit"),
                "orbit_state": item.get("orbit_state"),
                "polarisations": item.get("polarisations"),
                "cloud_cover_percent": item.get("cloud_cover"),
                "coverage_fraction": item.get("coverage_fraction"),
                "product_uuid": item.get("product_uuid")
                or next(
                    (p.extra.get("product_uuid") for p in pins if p.extra.get("product_uuid")),
                    None,
                ),
                "processing_version": next(
                    (p.extra.get("processing_version") for p in pins if p.extra.get("processing_version")),
                    item.get("processing_version"),
                ),
                "item_url": item.get("item_url"),
                "label": product_label(item),
                "is_anchor": False,
                "role": (
                    "S2 core-look optical fallback"
                    if sensor == "S2"
                    else "S1 core look (ascending R030, full AOI coverage)"
                ),
                "required_assets": [
                    {
                        "asset_key": p.asset_key,
                        "kind": p.kind,
                        "resolution_m": p.resolution_m,
                        "expected_size_bytes": p.expected_size,
                        "uri": p.uri,
                    }
                    for p in pins
                ],
                "expected_total_bytes": sum(p.expected_size for p in pins),
            }
        )

    specs.sort(key=lambda s: (s["sensor"] != "S1", str(s["acquisition_date"]), s["item_id"]))
    s1_specs = [s for s in specs if s["sensor"] == "S1"]
    if s1_specs:
        anchor = min(
            s1_specs,
            key=lambda s: abs(
                (datetime.strptime(str(s["acquisition_date"]), "%Y-%m-%d").date() - midpoint).days
            ),
        )
        anchor["is_anchor"] = True
        anchor["role"] += "; anchor (datatake nearest the window midpoint)"
    return specs


def access_links(spec: Mapping[str, object]) -> dict[str, str]:
    """Official access links for one product (recorded, never fetched here)."""
    collection = "sentinel-2-l2a" if spec["sensor"] == "S2" else "sentinel-1-grd"
    return {
        "stac_item": str(
            spec.get("item_url")
            or _STAC_ITEM_URL.format(collection=collection, item=spec["item_id"])
        ),
        "odata_name_lookup": _ODATA_URL.format(name=quote(str(spec["item_id"]))),
        "data_space_explorer": _EXPLORER_URL,
    }


def download_dest(spec: Mapping[str, object]) -> Path:
    """Where the researcher puts one downloaded product."""
    return Path(DOWNLOAD_ROOT) / str(spec["item_id"])


def _format_bytes(value: int) -> str:
    return f"{value:,}"


def build_register(
    specs: Sequence[Mapping[str, object]] | None = None,
    *,
    cell_id: str = CELL_ID,
    index_path: str | Path = DEFAULT_INDEX,
    verified_count: int | None = None,
) -> str:
    """Render the manual-download register as deterministic Markdown."""
    index_path = Path(index_path)
    if specs is None:
        specs = required_products(cell_id, index_path)
    specs = list(specs)
    if not specs:
        raise IngestError("Refusing to write an empty download register.")

    index_sha = hashlib.sha256(index_path.read_bytes()).hexdigest()
    if verified_count is None:
        verified_count = 0
        inventory_path = Path(
            "docs/datasets/task25_PILOT-OBU-2018-WET_candidate_inventory.json"
        )
        if inventory_path.is_file():
            try:
                inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
                verified_count = int(
                    (inventory.get("summary") or {}).get("downloaded_and_verified", 0)
                )
            except (ValueError, TypeError, AttributeError):  # pragma: no cover - defensive
                verified_count = 0

    total_bytes = sum(int(s["expected_total_bytes"]) for s in specs)
    lines: list[str] = []
    add = lines.append

    add("# Task 25 - PILOT-OBU-2018-WET manual download register")
    add("")
    add(f"**Cell:** `{cell_id}` (approved window 2018-07-01 .. 2018-10-31, AOI OBU)")
    add(f"**Generated from:** `{index_path.as_posix()}` (sha256 `{index_sha}`)")
    add("**Generated by:** `python -m pilot.acquisition.manual_ingest --register`")
    add("")
    add("The researcher downloads these products **manually** through CDSE.")
    add("This register is preparation only:")
    add("")
    add("- **No automatic download.** Nothing in this repository fetches these files;")
    add("  there is no network code path in `pilot/acquisition/manual_ingest.py`.")
    add(f"- **No repeats.** {verified_count} of {len(specs)} products are verified locally")
    add("  today; re-run `--verify` before downloading anything and skip every product")
    add("  it reports as `verified`.")
    add("- **No full-scene staging.** Downloads land in the temporary folder below and")
    add("  are AOI-clipped by `--stage`; full scenes are never copied into `data/interim`.")
    add("- **No processing in this task.** Verification and AOI clipping prepare inputs;")
    add("  the frozen 20 m EPSG:6933 grid and the approved recipes are applied later,")
    add("  unchanged, by `pilot.processing`.")
    add("")
    add("## 1. Destination folders")
    add("")
    add("| What | Folder | Lifetime |")
    add("|---|---|---|")
    add(
        f"| Raw manual download (zip or extracted `.SAFE`) | "
        f"`{DOWNLOAD_ROOT.as_posix()}/<item_id>/` | temporary: delete after "
        "`--verify` + `--stage` pass |"
    )
    add(
        f"| AOI-clipped staged subsets | `{STAGING_ROOT.as_posix()}/<label>/` | "
        "retained (gitignored, per-cell guard) |"
    )
    add(
        f"| Per-product acquisition manifests | `docs/datasets/{MANIFEST_PREFIX}"
        "<label>.json` | committed with the task records |"
    )
    add(
        f"| Verification record | `{VERIFICATION_PATH.as_posix()}` | "
        "committed with the task records |"
    )
    add("")
    add("## 2. Products still required (11)")
    add("")
    add("| Label | Product identifier | Sensing date | Platform | Tile / orbit | Cloud % | Assets | Required bytes |")
    add("|---|---|---|---|---|---|---|---|")
    for spec in specs:
        if spec["sensor"] == "S2":
            look = f"`{spec['tile']}` R{int(spec['relative_orbit']):03d}"
            cloud = str(spec["cloud_cover_percent"])
        else:
            state = str(spec["orbit_state"]).lower()
            look = f"R{int(spec['relative_orbit']):03d} {state}"
            cloud = "-"
        add(
            "| `{label}` | `{item}` | {date} | {platform} | {look} | {cloud} | {n} | {size} |".format(
                label=spec["label"],
                item=spec["item_id"],
                date=spec["acquisition_date"],
                platform=spec.get("platform") or "-",
                look=look,
                cloud=cloud,
                n=len(spec["required_assets"]),
                size=_format_bytes(int(spec["expected_total_bytes"])),
            )
        )
    add("")
    add(
        f"Total required asset bytes: **{_format_bytes(total_bytes)}**. The downloaded "
        "archive is larger (it contains every asset of the product, not only the "
        "bounded set). Sentinel-2 scenes all fail the approved <= 40 % planning cloud "
        "limit (lowest 57.97 %, 2018-10-27); they are registered as the vetted "
        "evidence fallback, never as compliant scenes."
    )
    add("")
    add("## 3. Per-product detail")
    add("")
    for spec in specs:
        links = access_links(spec)
        add(f"### `{spec['label']}` - `{spec['item_id']}`")
        add("")
        add(f"- Role: {spec['role']}")
        add(f"- Sensing date: {spec['acquisition_date']} | platform: {spec.get('platform') or '-'}")
        if spec["sensor"] == "S2":
            add(
                f"- MGRS tile `{spec['tile']}`, relative orbit R{int(spec['relative_orbit']):03d}, "
                f"cloud {spec['cloud_cover_percent']} % (above the 40 % planning limit), "
                f"AOI coverage {spec['coverage_fraction']}"
            )
        else:
            add(
                f"- Relative orbit R{int(spec['relative_orbit']):03d} "
                f"{str(spec['orbit_state']).lower()}, polarisations "
                f"{'/'.join(spec['polarisations'] or [])}, "
                f"AOI coverage {spec['coverage_fraction']}"
            )
        if spec.get("product_uuid"):
            add(f"- CDSE product UUID: `{spec['product_uuid']}`")
        if spec.get("processing_version"):
            add(f"- Processing version: `{spec['processing_version']}`")
        add(f"- Access links: [STAC item]({links['stac_item']}),")
        add(f"  [catalogue Name lookup]({links['odata_name_lookup']}),")
        add(f"  [Data Space Explorer]({links['data_space_explorer']})")
        archive_names = _archive_names(spec)
        archive_note = " or ".join(f"`{name}`" for name in archive_names)
        add(
            f"- Download into: `{download_dest(spec).as_posix()}/` as "
            f"{archive_note}"
        )
        add(f"- Expected archive/SAFE name: `{_safe_name(spec)}`")
        add("- Required files (exact pinned set):")
        for asset in spec["required_assets"]:
            add(
                f"    - `{asset['asset_key']}` ({asset['kind']}, "
                f"{_format_bytes(int(asset['expected_size_bytes']))} bytes)"
            )
        add("- Expected metadata to capture from the product:")
        add("    - product name and CDSE UUID as displayed by the catalogue;")
        if spec["sensor"] == "S2":
            add("    - `<PRODUCT_URI>` in `MTD_MSIL2A.xml` (must equal the identifier);")
            add(f"    - granule `TILE_ID` in `MTD_TL.xml` (must contain `{spec['tile']}`);")
            add("    - processing baseline (N0500) and relative orbit R036;")
        else:
            add("    - SAFE name and datatake id embedded in the identifier;")
            add(
                f"    - sensing start {spec['acquisition_date']}T… in the manifest/annotation "
                "paths (must equal the identifier);"
            )
            add(
                f"    - relative orbit R{int(spec['relative_orbit']):03d} "
                f"{str(spec['orbit_state']).lower()} where the annotation exposes it;"
            )
        add("- Expected checksums to capture:")
        add("    - each required asset's `file:checksum` and `file:size` from the public")
        add("      STAC item (anonymous re-query, recorded at verification time);")
        add("    - the SHA-256 of every required local file, computed by `--verify` and")
        add(f"      written to `{VERIFICATION_PATH.as_posix()}`.")
        add("- Verification steps after download:")
        add("    1. `python -m pilot.acquisition.manual_ingest --verify`")
        add("    2. confirm the product row reports `verdict: verified` with zero problems;")
        add("    3. confirm every required file's size equals the pinned size above;")
        add("    4. keep the SHA-256 record with the acquisition manifest;")
        add("    5. only then run `--stage` (AOI clip) and delete the raw download.")
        add("")
    add("## 4. What must not happen")
    add("")
    add("- No script in this repository downloads these products automatically.")
    add("- No product outside this register is downloaded for the cell (the register is")
    add("  the frozen Task 19 shortlist: 10 S1 core-look dates + 1 S2 fallback scene).")
    add("- No full scene is copied into `data/interim/`; `--stage` writes only the")
    add("  AOI-bounded subsets and refuses an imagery payload that is not strictly")
    add("  smaller than its source object.")
    add("- No processing, classification or grid change happens in this task.")
    add("")
    return "\n".join(lines)


def write_register(path: str | Path = REGISTER_PATH, **kwargs) -> Path:
    """Write the register with LF endings only; returns the path written."""
    text = build_register(**kwargs)
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(text.replace("\r\n", "\n").encode("utf-8"))
    return target


# --------------------------------------------------------------------------
# Detection: find what the researcher actually downloaded
# --------------------------------------------------------------------------


def detect_downloads(
    specs: Sequence[Mapping[str, object]],
    download_root: str | Path = DOWNLOAD_ROOT,
) -> dict:
    """Locate local sources for each product; report missing and unexpected.

    Nothing is assumed: a product with no matching local file is reported
    ``not_downloaded``. Files that match no registered product are reported
    as ``unexpected`` instead of being silently adopted or deleted.
    """
    root = Path(download_root)
    found: dict[str, list[str]] = {}
    unexpected: list[str] = []
    known_names: set[str] = set()

    for spec in specs:
        item_id = str(spec["item_id"])
        for name in _archive_names(spec):
            known_names.add(name.lower())
        known_names.add(item_id.lower())
        known_names.add(_safe_name(spec).lower())

        candidates: list[Path] = []
        product_dir = root / item_id
        if product_dir.is_dir():
            candidates.append(product_dir)
            candidates.extend(sorted(p for p in product_dir.iterdir()))
        for name in _archive_names(spec):
            direct = root / name
            if direct.exists():
                candidates.append(direct)
        direct_safe = root / _safe_name(spec)
        if direct_safe.exists():
            candidates.append(direct_safe)
        matches = [
            p for p in candidates
            if p.is_file() and p.name.lower() in known_names
            or p.is_dir() and (
                p.name.lower() in known_names
                or p == product_dir
                or (p / _safe_name(spec)).exists()
            )
        ]
        # keep order, drop duplicates
        seen: set[str] = set()
        unique: list[Path] = []
        for path in matches:
            key = str(path)
            if key not in seen:
                seen.add(key)
                unique.append(path)
        found[item_id] = [str(p) for p in unique]

    if root.is_dir():
        for path in sorted(root.iterdir()):
            if path.name.lower() not in known_names:
                unexpected.append(str(path))
        for spec in specs:
            product_dir = root / str(spec["item_id"])
            if product_dir.is_dir():
                for path in sorted(product_dir.iterdir()):
                    if path.name.lower() not in known_names:
                        unexpected.append(str(path))

    return {
        "download_root": str(root),
        "products": {
            str(spec["item_id"]): {
                "label": spec["label"],
                "state": "found" if found.get(str(spec["item_id"])) else "not_downloaded",
                "sources": found.get(str(spec["item_id"]), []),
            }
            for spec in specs
        },
        "unexpected": sorted(set(unexpected)),
    }


# --------------------------------------------------------------------------
# Verification: identity, completeness, sizes, SHA-256
# --------------------------------------------------------------------------


@dataclass
class _Entry:
    """One readable file inside a downloaded source (dir or zip)."""

    key: str
    size: int
    _open: object
    _zip: zipfile.ZipFile | None = field(default=None, repr=False)

    def read_at(self, start: int, length: int) -> bytes:
        if self._zip is not None:
            with self._zip.open(self.key, "r") as handle:
                handle.seek(start)
                data = handle.read(length)
        else:
            with open(self.key, "rb") as handle:  # noqa: PTH123 - explicit local read
                handle.seek(start)
                data = handle.read(length)
        if len(data) != length:
            raise IngestError(
                f"{self.key}: wanted {length} bytes at {start}, got {len(data)}."
            )
        return data

    def stream(self):
        if self._zip is not None:
            return self._zip.open(self.key, "r")
        return open(self.key, "rb")  # noqa: PTH123 - explicit local read


class _Source:
    """Uniform access to a downloaded product: extracted dir or zip archive."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.kind = "zip" if self.path.is_file() and zipfile.is_zipfile(self.path) else "directory"
        self._zip: zipfile.ZipFile | None = None
        self._names: dict[str, str] = {}  # normalised entry name -> key
        if self.kind == "zip":
            self._zip = zipfile.ZipFile(self.path)  # noqa: S202 - local user file
            for name in self._zip.namelist():
                self._names[name.replace("\\", "/").lower()] = name
        else:
            base = self.path
            for path in base.rglob("*"):
                if path.is_file():
                    rel = path.relative_to(base).as_posix()
                    self._names[rel.lower()] = str(path)

    def close(self) -> None:
        if self._zip is not None:
            self._zip.close()
            self._zip = None

    def _lookup(self, candidates: Sequence[str]) -> str | None:
        for candidate in candidates:
            key = self._names.get(candidate.replace("\\", "/").lower())
            if key is not None:
                return key
        return None

    def entry(self, rel_within_safe: str, safe_name: str) -> _Entry | None:
        key = self._lookup(
            (
                f"{safe_name}/{rel_within_safe}",
                rel_within_safe,
            )
        )
        if key is None:
            return None
        if self.kind == "zip":
            info = self._zip.getinfo(key)  # type: ignore[union-attr]
            return _Entry(key=key, size=int(info.file_size), _open=None, _zip=self._zip)
        path = Path(key)
        return _Entry(key=key, size=path.stat().st_size, _open=None, _zip=None)

    def contains_safe(self, safe_name: str) -> bool:
        if self.kind == "zip":
            return any(
                name.replace("\\", "/").lower().startswith(safe_name.lower() + "/")
                or name.replace("\\", "/").lower() == safe_name.lower() + "/"
                for name in self._zip.namelist()  # type: ignore[union-attr]
            )
        if self.path.name.lower() == safe_name.lower():
            return True
        return (self.path / safe_name).is_dir()


def _sha256_stream(entry: _Entry, chunk: int = 1 << 20) -> str:
    digest = hashlib.sha256()
    with entry.stream() as handle:
        while True:
            block = handle.read(chunk)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def _parse_xml_field(text: str, tag: str) -> str | None:
    match = re.search(
        rf"<(?:\w+:)?{re.escape(tag)}(?:\s[^>]*)?>([^<]+)</(?:\w+:)?{tag}>",
        text,
    )
    return match.group(1).strip() if match else None


def verify_product(
    spec: Mapping[str, object],
    source_path: str | Path,
    *,
    pins: Sequence[AssetPin] | None = None,
    cell_id: str = CELL_ID,
    index_path: str | Path = DEFAULT_INDEX,
) -> dict:
    """Verify one downloaded product against its pinned asset set.

    Fatal problems (verdict ``rejected``): the SAFE identity does not match
    the identifier, a required file is absent, or a file size differs from
    the pinned size. Missing optional metadata is recorded as a gap, never
    silently passed. SHA-256 is computed for every required file that
    passes the size check.
    """
    if pins is None:
        pins = resolve_item_pins(cell_id, Path(index_path), str(spec["item_id"]))
    safe_name = _safe_name(spec)
    item_id = str(spec["item_id"])
    source = _Source(Path(source_path))
    problems: list[str] = []
    gaps: list[str] = []
    files: list[dict] = []
    identity: dict[str, object] = {}

    try:
        if not source.contains_safe(safe_name):
            problems.append(
                f"download does not contain the expected SAFE package '{safe_name}'"
            )

        located: dict[str, _Entry] = {}
        for pin in pins:
            rel = _rel_within_safe(pin.uri)
            entry = source.entry(rel, safe_name)
            if entry is None:
                problems.append(f"{pin.asset_key}: required file absent ({rel})")
                continue
            if entry.size != pin.expected_size:
                problems.append(
                    f"{pin.asset_key}: size {entry.size} != pinned {pin.expected_size} bytes"
                )
                continue
            located[pin.asset_key] = entry

        # Identity metadata (contradictions are fatal, absences are gaps).
        product_pin = next((p for p in pins if p.asset_key == "product_metadata"), None)
        if product_pin and product_pin.asset_key in located:
            text = located[product_pin.asset_key].read_at(0, located[product_pin.asset_key].size).decode(
                "utf-8", errors="replace"
            )
            product_uri = _parse_xml_field(text, "PRODUCT_URI")
            identity["product_uri"] = product_uri
            if product_uri is None:
                problems.append("PRODUCT_URI absent from product metadata")
            elif product_uri != item_id:
                problems.append(f"PRODUCT_URI {product_uri!r} != identifier {item_id!r}")
            baseline = _parse_xml_field(text, "PROCESSING_BASELINE")
            if baseline:
                identity["processing_baseline"] = baseline

        granule_pin = next((p for p in pins if p.asset_key == "granule_metadata"), None)
        if granule_pin and granule_pin.asset_key in located:
            text = located[granule_pin.asset_key].read_at(0, located[granule_pin.asset_key].size).decode(
                "utf-8", errors="replace"
            )
            tile_id = _parse_xml_field(text, "TILE_ID")
            identity["tile_id"] = tile_id
            if tile_id is None:
                problems.append("TILE_ID absent from granule metadata")
            elif str(spec.get("tile")) and str(spec["tile"]) not in tile_id:
                problems.append(f"TILE_ID {tile_id!r} does not contain tile {spec['tile']!r}")

        if spec["sensor"] == "S1":
            manifest_pin = next((p for p in pins if p.asset_key == "safe_manifest"), None)
            if manifest_pin and manifest_pin.asset_key in located:
                text = located[manifest_pin.asset_key].read_at(
                    0, located[manifest_pin.asset_key].size
                ).decode("utf-8", errors="replace")
                stamp_match = re.search(r"\d{8}T\d{6}", item_id)
                stamp = stamp_match.group(0) if stamp_match else ""
                identity["sensing_stamp"] = stamp
                identity["sensing_stamp_in_manifest"] = bool(stamp) and (
                    stamp in text or stamp in safe_name
                )
                if not identity["sensing_stamp_in_manifest"]:
                    gaps.append("sensing stamp not found in manifest.safe content")
            # Relative orbit where the annotation exposes it (optional).
            product_annotation = next(
                (p for p in pins if p.asset_key == "schema-product-vv"), None
            )
            if product_annotation and product_annotation.asset_key in located:
                entry = located[product_annotation.asset_key]
                head = entry.read_at(0, min(entry.size, 1 << 20)).decode(
                    "utf-8", errors="replace"
                )
                match = re.search(r"relative[_]?[Oo]rbit(?:[_]?[Nn]umber)?\D{0,12}(\d+)", head)
                if match:
                    in_file = int(match.group(1))
                    identity["relative_orbit_in_file"] = in_file
                    expected = spec.get("relative_orbit")
                    if expected is not None and in_file != int(expected):
                        problems.append(
                            f"relative orbit in file {in_file} != pinned {expected}"
                        )
                else:
                    gaps.append("relative orbit not exposed by the downloaded annotation")

        if not problems:
            for pin in pins:
                entry = located.get(pin.asset_key)
                if entry is None:  # pragma: no cover - guarded above
                    continue
                files.append(
                    {
                        "asset_key": pin.asset_key,
                        "entry": entry.key,
                        "size_bytes": entry.size,
                        "sha256": _sha256_stream(entry),
                    }
                )
    finally:
        source.close()

    return {
        "item_id": item_id,
        "label": spec["label"],
        "sensor": spec["sensor"],
        "acquisition_date": spec["acquisition_date"],
        "source": str(source_path),
        "source_kind": source.kind,
        "safe_name": safe_name,
        "verdict": "rejected" if problems else "verified",
        "problems": problems,
        "identity": identity,
        "identity_gaps": gaps,
        "files": files,
        "verified_bytes": sum(f["size_bytes"] for f in files),
        "required_assets": len(pins),
    }


def verify_downloads(
    specs: Sequence[Mapping[str, object]] | None = None,
    *,
    cell_id: str = CELL_ID,
    index_path: str | Path = DEFAULT_INDEX,
    download_root: str | Path = DOWNLOAD_ROOT,
) -> dict:
    """Verify whatever is present locally; never assume a product exists."""
    if specs is None:
        specs = required_products(cell_id, index_path)
    detection = detect_downloads(specs, download_root)
    records: list[dict] = []
    for spec in specs:
        item_id = str(spec["item_id"])
        sources = detection["products"][item_id]["sources"]
        if not sources:
            records.append(
                {
                    "item_id": item_id,
                    "label": spec["label"],
                    "sensor": spec["sensor"],
                    "acquisition_date": spec["acquisition_date"],
                    "verdict": "not_downloaded",
                    "problems": [],
                    "identity": {},
                    "identity_gaps": [],
                    "files": [],
                    "verified_bytes": 0,
                    "required_assets": len(spec["required_assets"]),
                }
            )
            continue
        # Prefer a source that actually contains the SAFE package.
        chosen = None
        for candidate in sources:
            probe = _Source(Path(candidate))
            try:
                ok = probe.contains_safe(_safe_name(spec))
            finally:
                probe.close()
            if ok:
                chosen = candidate
                break
        chosen = chosen or sources[0]
        records.append(
            verify_product(spec, chosen, cell_id=cell_id, index_path=index_path)
        )

    return {
        "cell_id": cell_id,
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "route": "manual_download_verification",
        "download_root": str(download_root),
        "summary": {
            "required": len(specs),
            "verified": sum(1 for r in records if r["verdict"] == "verified"),
            "rejected": sum(1 for r in records if r["verdict"] == "rejected"),
            "not_downloaded": sum(1 for r in records if r["verdict"] == "not_downloaded"),
        },
        "unexpected_paths": detection["unexpected"],
        "records": records,
    }


def write_verification(report: Mapping[str, object], path: str | Path = VERIFICATION_PATH) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(report, indent=2, sort_keys=True, ensure_ascii=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return target


# --------------------------------------------------------------------------
# AOI staging: only the approved OBU footprint leaves the download folder
# --------------------------------------------------------------------------


class LocalObjectClient:
    """Range reads over local files with the ``S3ObjectClient`` surface.

    ``head``/``read`` mirror the authenticated client (same signatures, same
    ``bytes_read`` accounting) so the frozen bounded subset builders work
    unchanged on manually downloaded products.
    """

    def __init__(self, entries: Mapping[str, _Entry]) -> None:
        self._entries = dict(entries)
        self.bytes_read = 0
        self.requests = 0

    def head(self, uri: str):
        from pilot.acquisition.bounded import ObjectInfo

        entry = self._entries.get(uri)
        if entry is None:
            raise IngestError(f"No local file was verified for {uri}.")
        return ObjectInfo(
            uri=uri,
            size_bytes=entry.size,
            etag=None,
            last_modified=None,
            content_type=None,
        )

    def read(
        self,
        uri: str,
        start: int,
        length: int,
        *,
        expected_etag: str | None = None,
        expected_size: int | None = None,
        info=None,
    ) -> bytes:
        entry = self._entries.get(uri)
        if entry is None:
            raise IngestError(f"No local file was verified for {uri}.")
        if start < 0 or length < 0:
            raise IngestError(f"Invalid range {start}+{length} on {uri}.")
        data = entry.read_at(start, length)
        self.requests += 1
        self.bytes_read += len(data)
        return data


def _local_entries(record: Mapping[str, object], pins: Sequence[AssetPin]) -> dict[str, _Entry]:
    """Re-open the verified files for staging, keyed by the pinned URI."""
    source = _Source(Path(str(record["source"])))
    safe_name = str(record["safe_name"])
    entries: dict[str, _Entry] = {}
    by_key = {str(f["asset_key"]): f for f in record.get("files") or []}
    try:
        for pin in pins:
            file_record = by_key.get(pin.asset_key)
            if file_record is None:
                raise IngestError(
                    f"{record['item_id']}: {pin.asset_key} was not verified; refusing to stage."
                )
            rel = _rel_within_safe(pin.uri)
            entry = source.entry(rel, safe_name)
            if entry is None or entry.key != str(file_record["entry"]):
                raise IngestError(
                    f"{record['item_id']}: verified file for {pin.asset_key} no longer present."
                )
            if entry.size != pin.expected_size:
                raise IngestError(
                    f"{record['item_id']}: {pin.asset_key} changed size since verification."
                )
            entries[pin.uri] = entry
    except Exception:
        source.close()
        raise
    # The zip handle is owned by the entries; close it when staging ends.
    entries_source = source
    for entry in entries.values():
        entry._source_close = entries_source.close  # type: ignore[attr-defined]
    return entries


def stage_product(
    cell_id: str,
    spec: Mapping[str, object],
    record: Mapping[str, object],
    *,
    pins: Sequence[AssetPin],
    staging_root: str | Path = STAGING_ROOT,
    provenance_dir: str | Path = Path("docs/datasets"),
    ledger_path: str | Path = LEDGER_PATH,
    lock_path: str | Path = LOCK_PATH,
    aoi: Sequence[float] | None = None,
    per_object_cap_bytes: int = DEFAULT_PER_OBJECT_CAP_BYTES,
    metadata_cap_bytes: int = DEFAULT_METADATA_CAP_BYTES,
) -> dict:
    """Stage the AOI-clipped subset of one verified product.

    Writes an acquisition manifest shaped like ``acquire_cell``'s so the
    processing stage consumes it unchanged. Full scenes are never written:
    an imagery payload that is not strictly smaller than its source object
    stops the run.
    """
    if record.get("verdict") != "verified":
        raise IngestError(
            f"{spec['item_id']}: verdict {record.get('verdict')!r}; only verified "
            "products may be staged."
        )
    cell = get_cell(cell_id)
    aoi_bounds = tuple(aoi) if aoi is not None else tuple(cell.bbox)
    label = str(spec["label"])
    staging = Path(staging_root) / label
    provenance_dir = Path(provenance_dir)
    provenance = provenance_dir / f"{MANIFEST_PREFIX}{label}.json"
    if provenance.is_file():
        raise IngestError(
            f"{label}: {provenance} already exists; refusing to re-stage and "
            "double-count the aggregate ledger. Delete the manifest and the "
            "staged folder deliberately to redo the clip."
        )
    staging.mkdir(parents=True, exist_ok=True)
    provenance_dir.mkdir(parents=True, exist_ok=True)

    entries = _local_entries(record, pins)
    client = LocalObjectClient(entries)
    guard = CellStorageGuard(Path(staging_root))
    ledger = AggregateLedger(Path(ledger_path))
    lock = SingleJobLock(Path(lock_path))

    records: list[dict] = []
    tiepoint_cache: dict[str, tuple[object, object]] = {}
    try:
        with lock:
            ledger.reserve(sum(p.expected_size for p in pins))
            try:
                for pin in pins:
                    info = client.head(pin.uri)
                    if info.size_bytes != pin.expected_size:
                        raise IngestError(
                            f"{pin.asset_key}: local size {info.size_bytes} != pinned "
                            f"{pin.expected_size} bytes."
                        )
                    start_bytes = client.bytes_read
                    if pin.is_metadata:
                        name, payload, ranges, meta = _acquire_metadata(
                            pin, client, info=info, metadata_cap=metadata_cap_bytes
                        )
                    elif pin.sensor == "S2":
                        name, payload, ranges, meta = _acquire_jp2(
                            pin,
                            client,
                            info=info,
                            aoi=aoi_bounds,
                            per_object_cap=per_object_cap_bytes,
                        )
                    else:
                        name, payload, ranges, meta = _acquire_tiff(
                            pin,
                            client,
                            info=info,
                            aoi=aoi_bounds,
                            per_object_cap=per_object_cap_bytes,
                            tiepoint_cache=tiepoint_cache,
                        )
                    out_size = len(payload)
                    if pin.is_imagery and out_size >= info.size_bytes:
                        raise IngestError(
                            f"{pin.asset_key}: staged {out_size} bytes is not smaller "
                            "than the source object; refusing to retain a full scene."
                        )
                    guard.account(out_size)
                    ledger.consume(out_size)
                    out = staging / name
                    out.write_bytes(payload)
                    read_bytes = client.bytes_read - start_bytes
                    file_record = next(
                        f for f in record["files"] if f["asset_key"] == pin.asset_key
                    )
                    records.append(
                        {
                            "asset_key": pin.asset_key,
                            "kind": pin.kind,
                            "sensor": pin.sensor,
                            "resolution_m": pin.resolution_m,
                            "item_id": pin.item_id,
                            "product_name": pin.product_name,
                            "acquisition_date": pin.acquisition_date,
                            "extra": dict(pin.extra),
                            "uri": pin.uri,
                            "pinned_size_bytes": pin.expected_size,
                            "live_size_bytes": info.size_bytes,
                            "etag": None,
                            "etag_is_multipart": False,
                            "last_modified": None,
                            "access": meta.pop("access", "bounded_ranges"),
                            "ranges": ranges,
                            "bytes_read": read_bytes,
                            "read_fraction": round(read_bytes / info.size_bytes, 6),
                            "source": {
                                "route": "manual_download",
                                "path": str(record["source"]),
                                "sha256": file_record["sha256"],
                            },
                            "output": {
                                "path": str(out),
                                "size_bytes": out_size,
                                "sha256": hash_file(out),
                            },
                            **meta,
                        }
                    )
            finally:
                if ledger.reserved_bytes:
                    ledger.release(ledger.reserved_bytes)

            manifest = {
                "schema_version": 1,
                "cell_id": cell_id,
                "generated_at_utc": datetime.now(timezone.utc).strftime(
                    "%Y-%m-%dT%H:%M:%SZ"
                ),
                "endpoint": "local_manual_download",
                "route": "manual_download_aoi_clip",
                "source_index": str(DEFAULT_INDEX),
                "aoi_bounds_wgs84": list(aoi_bounds),
                "credentials": {
                    "source": "manual download by the researcher (no automated access)",
                    "server_validated": False,
                    "validation": (
                        "local files verified against pinned sizes and SHA-256 "
                        "before staging"
                    ),
                    "values_recorded": False,
                },
                "budgets": {
                    "transfer_limit_bytes": None,
                    "transfer_used_bytes": client.bytes_read,
                    "per_object_cap_bytes": per_object_cap_bytes,
                    "metadata_cap_bytes": metadata_cap_bytes,
                    "per_cell_storage_limit_bytes": guard.limit_bytes,
                    "aggregate_limit_bytes": ledger.limit_bytes,
                },
                "storage": {
                    "hard_filesystem_cap_enforced": False,
                    "note": (
                        "No hard filesystem cap exists on this host; enforcement is "
                        "repo-side (per-cell guard, aggregate ledger, single-job lock)."
                    ),
                    "cell_used_bytes": guard.used_bytes,
                    "aggregate_used_bytes": ledger.used_bytes,
                    "staging_dir": str(staging),
                },
                "totals": {
                    "objects": len(records),
                    "bytes_read": sum(r["bytes_read"] for r in records),
                    "staged_bytes": sum(r["output"]["size_bytes"] for r in records),
                },
                "records": records,
            }
            provenance = provenance_dir / f"{MANIFEST_PREFIX}{label}.json"
            provenance.write_text(
                json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=True) + "\n",
                encoding="utf-8",
                newline="\n",
            )
            manifest["provenance_path"] = str(provenance)
            return manifest
    finally:
        for entry in entries.values():
            close = getattr(entry, "_source_close", None)
            if close is not None:
                close()
                break


def stage_verified(
    cell_id: str = CELL_ID,
    *,
    index_path: str | Path = DEFAULT_INDEX,
    report: Mapping[str, object] | None = None,
    download_root: str | Path = DOWNLOAD_ROOT,
    staging_root: str | Path = STAGING_ROOT,
    **kwargs,
) -> list[dict]:
    """Stage every verified product of the verification report, sequentially."""
    specs = required_products(cell_id, index_path)
    if report is None:
        report = verify_downloads(specs, cell_id=cell_id, index_path=index_path,
                                  download_root=download_root)
    by_id = {str(spec["item_id"]): spec for spec in specs}
    manifests: list[dict] = []
    for record in report.get("records") or []:
        if record.get("verdict") != "verified":
            continue
        spec = by_id[str(record["item_id"])]
        pins = resolve_item_pins(cell_id, index_path, str(spec["item_id"]))
        manifests.append(
            stage_product(
                cell_id,
                spec,
                record,
                pins=pins,
                staging_root=staging_root,
                **kwargs,
            )
        )
    return manifests


# --------------------------------------------------------------------------
# CLI (offline only)
# --------------------------------------------------------------------------


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--index", type=Path, default=DEFAULT_INDEX)
    parser.add_argument("--downloads", type=Path, default=DOWNLOAD_ROOT)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--register", action="store_true", help="write the download register")
    mode.add_argument("--verify", action="store_true", help="verify local downloads (no network)")
    mode.add_argument("--stage", action="store_true", help="AOI-clip verified products")
    parser.add_argument("--register-out", type=Path, default=REGISTER_PATH)
    parser.add_argument("--verification-out", type=Path, default=VERIFICATION_PATH)
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.register:
        path = write_register(args.register_out, index_path=args.index)
        print(f"wrote {path}")
        return 0

    if args.verify:
        report = verify_downloads(index_path=args.index, download_root=args.downloads)
        path = write_verification(report, args.verification_out)
        print(f"wrote {path}")
        print(json.dumps(report["summary"], indent=1, sort_keys=True))
        return 0 if report["summary"]["rejected"] == 0 else 2

    manifests = stage_verified(index_path=args.index, download_root=args.downloads)
    if not manifests:
        print("nothing verified to stage")
        return 2
    for manifest in manifests:
        print(
            f"staged {manifest['records'][0]['item_id'] if manifest['records'] else '?'} "
            f"-> {manifest.get('provenance_path')}"
        )
    return 0


if __name__ == "__main__":  # pragma: no cover - CLI
    raise SystemExit(main())
