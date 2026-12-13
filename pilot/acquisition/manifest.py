"""Versioned acquisition manifest with strict identity and revision checks."""

from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import re
from typing import Iterable

from pilot.acquisition.catalog import ProductRecord
from pilot.acquisition.workload import CELLS, get_cell

SCHEMA_VERSION = 1
STATUSES = ("proposed", "reserved", "downloading", "downloaded", "verified", "failed", "cancelled")
_INTEGRITY = re.compile(r"^(sha256:[0-9a-f]{64}|md5:[0-9a-f]{32})$")
_TILE = re.compile(r"T\d{2}[A-Z]{3}")
_ORBIT = re.compile(r"R\d{3}")


class ManifestError(ValueError):
    """A manifest entry or file violates the approved contract."""


class DuplicateManifestEntry(ManifestError):
    """The same product appears twice in one cell."""


class ManifestMismatchError(ManifestError):
    """A pinned product set changed, disappeared or gained an unpinned revision."""


@dataclass(frozen=True)
class AcquisitionEntry:
    cell_id: str
    mission: str
    product_type: str
    acquisition_date: str
    product_id: str
    revision: str
    tile: str | None
    relative_orbit: str | None
    size_bytes: int | None
    endpoint: str
    integrity: str | None
    status: str = "proposed"

    def __post_init__(self) -> None:
        if self.cell_id not in CELLS:
            raise ManifestError(f"Cell is outside the approved manifest: {self.cell_id}")
        cell = get_cell(self.cell_id)
        if self.mission not in ("SENTINEL-1", "SENTINEL-2"):
            raise ManifestError("Mission must be SENTINEL-1 or SENTINEL-2.")
        expected_type = "GRD" if self.mission == "SENTINEL-1" else "L2A"
        if self.product_type != expected_type:
            raise ManifestError(f"{self.mission} requires product type {expected_type}.")
        try:
            acquired = date.fromisoformat(self.acquisition_date)
        except ValueError as exc:
            raise ManifestError("Acquisition date must be ISO YYYY-MM-DD.") from exc
        if not (cell.start_date <= acquired <= cell.end_date):
            raise ManifestError("Acquisition date is outside the approved cell window.")
        if not self.product_id.strip():
            raise ManifestError("Product identifier is required.")
        if not self.revision.strip() or self.revision.lower() == "unknown":
            raise ManifestError("An exact, known product revision is required.")
        if self.mission == "SENTINEL-2":
            if not self.tile or not _TILE.fullmatch(self.tile):
                raise ManifestError("Sentinel-2 entries require an MGRS tile.")
            if self.tile not in cell.s2_tiles:
                raise ManifestError(f"{self.tile} is not approved for {self.cell_id}.")
            if self.relative_orbit is not None and not _ORBIT.fullmatch(self.relative_orbit):
                raise ManifestError("Relative orbit must use the RNNN form.")
        else:
            if self.tile is not None:
                raise ManifestError("Sentinel-1 has no MGRS tile assignment.")
            if not self.relative_orbit or not _ORBIT.fullmatch(self.relative_orbit):
                raise ManifestError("Sentinel-1 entries require relative orbit information.")
        if self.size_bytes is not None and (
            type(self.size_bytes) is not int or self.size_bytes < 0
        ):
            raise ManifestError("Expected size must be a non-negative integer or null.")
        if not re.match(r"^(https?|s3)://", self.endpoint):
            raise ManifestError("Endpoint must be an http(s) or s3 URL.")
        if self.integrity is not None and not _INTEGRITY.fullmatch(self.integrity):
            raise ManifestError("Integrity must be sha256:<hex> or md5:<hex>.")
        if self.status not in STATUSES:
            raise ManifestError(f"Unknown acquisition status: {self.status}")

    def identity(self) -> dict[str, object]:
        """Fields that define the immutable product contract (status excluded)."""
        payload = asdict(self)
        payload.pop("status")
        return payload


def entry_from_record(
    record: ProductRecord,
    cell_id: str,
    *,
    endpoint: str | None = None,
    integrity: str | None = None,
) -> AcquisitionEntry:
    href = endpoint or (record.assets[0].href if record.assets else None)
    if not href:
        raise ManifestError("A download endpoint or product asset is required.")
    if integrity is None:
        for asset in record.assets:
            if asset.checksum and _INTEGRITY.fullmatch(asset.checksum):
                integrity = asset.checksum
                break
    return AcquisitionEntry(
        cell_id=cell_id,
        mission=record.mission,
        product_type=record.product_type,
        acquisition_date=record.acquisition_date,
        product_id=record.product_id,
        revision=record.revision,
        tile=record.tile,
        relative_orbit=record.relative_orbit,
        size_bytes=record.size_bytes,
        endpoint=href,
        integrity=integrity,
    )


def manifest_version(entries: Iterable[AcquisitionEntry]) -> str:
    payload = [entry.identity() for entry in sorted(entries, key=lambda item: (item.cell_id, item.product_id))]
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return sha256(canonical.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Manifest:
    entries: tuple[AcquisitionEntry, ...]

    def __post_init__(self) -> None:
        entries = tuple(sorted(self.entries, key=lambda item: (item.cell_id, item.product_id)))
        if not all(isinstance(entry, AcquisitionEntry) for entry in entries):
            raise ManifestError("Every manifest item must be an AcquisitionEntry.")
        keys = [(entry.cell_id, entry.product_id) for entry in entries]
        if len(keys) != len(set(keys)):
            raise DuplicateManifestEntry("A product appears twice in the same cell.")
        object.__setattr__(self, "entries", entries)

    @property
    def version(self) -> str:
        return manifest_version(self.entries)

    def for_cell(self, cell_id: str) -> tuple[AcquisitionEntry, ...]:
        return tuple(entry for entry in self.entries if entry.cell_id == cell_id)

    def with_status(self, cell_id: str, product_id: str, status: str) -> "Manifest":
        if status not in STATUSES:
            raise ManifestError(f"Unknown acquisition status: {status}")
        updated = [
            replace(entry, status=status)
            if entry.cell_id == cell_id and entry.product_id == product_id
            else entry
            for entry in self.entries
        ]
        if tuple(updated) == self.entries:
            raise ManifestError("No matching manifest entry was found.")
        return Manifest(tuple(updated))


def build_manifest(entries: Iterable[AcquisitionEntry]) -> Manifest:
    return Manifest(tuple(entries))


def write_manifest(manifest: Manifest, path: str | Path) -> Path:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": SCHEMA_VERSION,
        "manifest_version": manifest.version,
        "entries": [asdict(entry) for entry in manifest.entries],
    }
    temporary = destination.with_name(destination.name + ".tmp")
    temporary.write_text(
        json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(destination)
    return destination


def read_manifest(path: str | Path) -> Manifest:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if payload.get("schema_version") != SCHEMA_VERSION:
        raise ManifestError("Unsupported manifest schema version.")
    try:
        entries = tuple(AcquisitionEntry(**item) for item in payload["entries"])
    except (KeyError, TypeError) as exc:
        raise ManifestError("Manifest entries are incomplete.") from exc
    manifest = Manifest(entries)
    if payload.get("manifest_version") != manifest.version:
        raise ManifestError("Manifest version does not match its entries.")
    return manifest


@dataclass(frozen=True)
class VerificationReport:
    missing: tuple[tuple[str, str], ...]
    changed: tuple[tuple[str, str, str, str], ...]
    extra: tuple[tuple[str, str], ...]

    @property
    def ok(self) -> bool:
        return not (self.missing or self.changed or self.extra)


def verify_manifest(pinned: Manifest, current: Manifest) -> VerificationReport:
    """Compare a pinned manifest with the current catalogue response.

    A different revision is never accepted as a renamed product: it is reported as
    a change and the caller must stop or obtain a new approval.
    """
    pinned_by_key = {(entry.cell_id, entry.product_id): entry for entry in pinned.entries}
    current_by_key = {(entry.cell_id, entry.product_id): entry for entry in current.entries}
    missing = tuple(sorted(set(pinned_by_key) - set(current_by_key)))
    extra = tuple(sorted(set(current_by_key) - set(pinned_by_key)))
    changed = []
    for key in sorted(set(pinned_by_key) & set(current_by_key)):
        before, after = pinned_by_key[key], current_by_key[key]
        if before.revision != after.revision:
            changed.append((key[0], key[1], before.revision, after.revision))
    return VerificationReport(missing=missing, changed=tuple(changed), extra=extra)


def assert_manifest_unchanged(pinned: Manifest, current: Manifest) -> None:
    report = verify_manifest(pinned, current)
    if not report.ok:
        raise ManifestMismatchError(
            "The catalogue no longer matches the pinned manifest "
            f"(missing={len(report.missing)}, changed={len(report.changed)}, "
            f"extra={len(report.extra)})."
        )


def replay_entries_consistent(manifest: Manifest) -> bool:
    """Check that a determinism replay names the same products and revisions."""
    for cell_id, cell in CELLS.items():
        if not cell.replay_of:
            continue
        original = {
            (entry.mission, entry.product_id): entry.revision
            for entry in manifest.entries
            if entry.cell_id == cell.replay_of
        }
        replay = {
            (entry.mission, entry.product_id): entry.revision
            for entry in manifest.entries
            if entry.cell_id == cell_id
        }
        if original and replay and original != replay:
            return False
    return True
