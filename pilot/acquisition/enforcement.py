"""Storage-control taxonomy: hard filesystem limits versus application checks.

The repository's guards are application-level accounting. They fail closed only
when the cooperating code path is used. A hard limit must be enforced by the
operating system or a filesystem quota so that an uncooperative or crashing
process still cannot exceed the bound. Nothing here provisions a quota, volume
or job object; it records what each control can and cannot prove.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Iterable

APPLICATION = "application_accounting"
FILESYSTEM_QUOTA = "filesystem_quota"
FIXED_SIZE_VOLUME = "fixed_size_volume"
PROCESS_ISOLATION = "process_isolation"
PROVIDER_QUOTA = "provider_quota"

HARD_DISK_KINDS = frozenset({FILESYSTEM_QUOTA, FIXED_SIZE_VOLUME})


@dataclass(frozen=True)
class StorageControl:
    name: str
    kind: str
    hard_limit: bool
    bounds_disk_spill: bool
    provisioned: bool
    evidence: str


CONTROLS: tuple[StorageControl, ...] = (
    StorageControl(
        name="CellStorageGuard",
        kind=APPLICATION,
        hard_limit=False,
        bounds_disk_spill=False,
        provisioned=True,
        evidence=(
            "Implemented and synthetic-tested; accounts bytes in the cooperating "
            "process and can be bypassed by another process or a library temporary."
        ),
    ),
    StorageControl(
        name="AggregateLedger",
        kind=APPLICATION,
        hard_limit=False,
        bounds_disk_spill=False,
        provisioned=True,
        evidence=(
            "Persists acquired bytes and reservations, but it is an application "
            "ledger, not a filesystem limit."
        ),
    ),
    StorageControl(
        name="ScratchMonitor",
        kind=APPLICATION,
        hard_limit=False,
        bounds_disk_spill=False,
        provisioned=True,
        evidence=(
            "Read-only directory measurement; detects growth after the fact and "
            "does not stop an uncooperative writer."
        ),
    ),
    StorageControl(
        name="SingleJobLock",
        kind=APPLICATION,
        hard_limit=False,
        bounds_disk_spill=False,
        provisioned=True,
        evidence=(
            "Exclusive-create lock proven against a second cooperating process; "
            "it does not confine memory, handles or disk writes."
        ),
    ),
    StorageControl(
        name="NTFS per-user disk quota",
        kind=FILESYSTEM_QUOTA,
        hard_limit=True,
        bounds_disk_spill=True,
        provisioned=False,
        evidence=(
            "Windows can enforce a per-volume, per-user quota; writes fail when the "
            "limit is reached. It requires administrator provisioning, applies to "
            "the whole user rather than one cell, and is not configured here."
        ),
    ),
    StorageControl(
        name="Fixed-size VHDX scratch volume",
        kind=FIXED_SIZE_VOLUME,
        hard_limit=True,
        bounds_disk_spill=True,
        provisioned=False,
        evidence=(
            "A fixed-size virtual disk gives a capacity bound independent of the "
            "application. It requires administrator provisioning, a mount point "
            "and a formatting decision; none was performed."
        ),
    ),
    StorageControl(
        name="Windows Job Object memory/process limits",
        kind=PROCESS_ISOLATION,
        hard_limit=True,
        bounds_disk_spill=False,
        provisioned=False,
        evidence=(
            "Job objects can cap process memory, job memory and active process "
            "count. They do not cap bytes written to disk or a volume."
        ),
    ),
    StorageControl(
        name="CDSE monthly transfer quota/throttle",
        kind=PROVIDER_QUOTA,
        hard_limit=False,
        bounds_disk_spill=False,
        provisioned=False,
        evidence=(
            "A provider quota or 1 MB/s throttle limits transfer rate or monthly "
            "volume; it does not bound local scratch and is not an all-in cap."
        ),
    ),
)


def get_control(name: str, controls: Iterable[StorageControl] = CONTROLS) -> StorageControl:
    for control in controls:
        if control.name == name:
            return control
    raise KeyError(f"Unknown storage control: {name}")


def hard_disk_controls(
    controls: Iterable[StorageControl] = CONTROLS,
) -> tuple[StorageControl, ...]:
    return tuple(
        control
        for control in controls
        if control.kind in HARD_DISK_KINDS
        and control.hard_limit
        and control.bounds_disk_spill
    )


def enforcement_ready(controls: Iterable[StorageControl] = CONTROLS) -> bool:
    """True only when a hard disk control is actually provisioned."""
    return any(control.provisioned for control in hard_disk_controls(controls))


def provisioned(
    name: str, controls: Iterable[StorageControl] = CONTROLS
) -> tuple[StorageControl, ...]:
    """Return a copy with one control marked provisioned (for readiness tests)."""
    updated = tuple(
        replace(control, provisioned=True) if control.name == name else control
        for control in controls
    )
    if updated == tuple(controls):
        raise KeyError(f"Unknown storage control: {name}")
    return updated


def readiness_report(
    controls: Iterable[StorageControl] = CONTROLS,
) -> dict[str, object]:
    controls = tuple(controls)
    hard = hard_disk_controls(controls)
    return {
        "application_only": not enforcement_ready(controls),
        "hard_disk_control_names": tuple(control.name for control in hard),
        "provisioned_hard_disk_control_names": tuple(
            control.name for control in hard if control.provisioned
        ),
        "job_object_provisioned": any(
            control.kind == PROCESS_ISOLATION and control.provisioned
            for control in controls
        ),
        "blockers": (
            ()
            if enforcement_ready(controls)
            else (
                "No provisioned filesystem quota or fixed-size scratch volume.",
                "Application guards cannot confine library temporaries or other "
                "processes.",
                "No runtime peak-byte or cleanup evidence.",
            )
        ),
    }
