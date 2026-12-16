"""Enforceable local storage, concurrency, retry and integrity controls.

These controls bound the local route only. A provider quota or throttle is not a
substitute for them, and they do not bound a cloud backend's charges.
"""

from __future__ import annotations

from contextlib import AbstractContextManager
from dataclasses import dataclass
from hashlib import md5, sha256
import json
import os
from pathlib import Path
import shutil
from typing import Callable, Iterable

PER_CELL_LIMIT_BYTES = 20_000_000_000
WORKLOAD_CELLS = 13
AGGREGATE_LIMIT_BYTES = WORKLOAD_CELLS * PER_CELL_LIMIT_BYTES


class StorageLimitExceeded(RuntimeError):
    """A write would exceed the approved per-cell storage ceiling."""


class AggregateLimitExceeded(StorageLimitExceeded):
    """A reservation would exceed the approved aggregate acquisition volume."""


class InsufficientDiskSpace(RuntimeError):
    """The destination drive does not have enough free space."""


class ConcurrentJobError(RuntimeError):
    """Another acquisition job already holds the single-job lock."""


class RetryLimitExceeded(RuntimeError):
    """A transient failure exhausted the configured attempt budget."""


class IntegrityError(RuntimeError):
    """A downloaded file failed its size or checksum contract."""


def directory_bytes(path: str | Path) -> int:
    root = Path(path)
    if not root.exists():
        return 0
    return sum(
        item.stat().st_size for item in root.rglob("*") if item.is_file()
    )


@dataclass
class CellStorageGuard:
    """Track writes against the 20 GB per-cell ceiling.

    The guard accounts bytes before they are written and never consults a provider
    quota. Call ``recompute`` after deleting files or changing the cell directory.
    """

    cell_dir: Path
    limit_bytes: int = PER_CELL_LIMIT_BYTES

    def __post_init__(self) -> None:
        self.cell_dir = Path(self.cell_dir)
        if self.limit_bytes <= 0:
            raise ValueError("The per-cell limit must be positive.")
        self.cell_dir.mkdir(parents=True, exist_ok=True)
        self._bytes = directory_bytes(self.cell_dir)

    def recompute(self) -> int:
        self._bytes = directory_bytes(self.cell_dir)
        return self._bytes

    @property
    def used_bytes(self) -> int:
        return self._bytes

    @property
    def available_bytes(self) -> int:
        return max(self.limit_bytes - self._bytes, 0)

    def account(self, nbytes: int) -> None:
        if type(nbytes) is not int or nbytes < 0:
            raise ValueError("Byte accounting requires a non-negative integer.")
        if self._bytes + nbytes > self.limit_bytes:
            raise StorageLimitExceeded(
                f"Writing {nbytes} bytes would exceed the {self.limit_bytes}-byte "
                f"per-cell limit at {self.cell_dir}."
            )
        self._bytes += nbytes


class AggregateLedger:
    """Persist the pilot-wide acquired/committed byte total and live reservation."""

    def __init__(self, path: str | Path, limit_bytes: int = AGGREGATE_LIMIT_BYTES) -> None:
        self.path = Path(path)
        if limit_bytes <= 0:
            raise ValueError("The aggregate limit must be positive.")
        self.limit_bytes = limit_bytes
        self._reserved = 0
        self._used = 0
        if self.path.is_file():
            payload = json.loads(self.path.read_text(encoding="utf-8"))
            self._used = int(payload.get("used_bytes", 0))

    @property
    def used_bytes(self) -> int:
        return self._used

    @property
    def reserved_bytes(self) -> int:
        return self._reserved

    @property
    def available_bytes(self) -> int:
        return max(self.limit_bytes - self._used - self._reserved, 0)

    def reserve(self, nbytes: int) -> None:
        if type(nbytes) is not int or nbytes < 0:
            raise ValueError("Reservations require a non-negative integer.")
        if self._used + self._reserved + nbytes > self.limit_bytes:
            raise AggregateLimitExceeded(
                f"Reserving {nbytes} bytes would exceed the "
                f"{self.limit_bytes}-byte aggregate acquisition limit."
            )
        self._reserved += nbytes

    def consume(self, nbytes: int) -> None:
        if nbytes > self._reserved:
            raise AggregateLimitExceeded("Consumed bytes exceed the held reservation.")
        self._reserved -= nbytes
        self._used += nbytes
        self._persist()

    def add(self, nbytes: int) -> None:
        """Account bytes that were not reserved (unknown-size streaming)."""
        if type(nbytes) is not int or nbytes < 0:
            raise ValueError("Byte accounting requires a non-negative integer.")
        if self._used + nbytes > self.limit_bytes:
            raise AggregateLimitExceeded(
                f"Writing {nbytes} bytes would exceed the "
                f"{self.limit_bytes}-byte aggregate acquisition limit."
            )
        self._used += nbytes
        self._persist()

    def subtract(self, nbytes: int) -> None:
        """Return previously charged bytes when a retained file is replaced.

        Re-running a processing stage overwrites its own outputs; without
        this the ledger would count the same retained bytes once per run.
        Usage is a *current-state* measure, so the replacement's old size is
        given back immediately before the new size is charged.
        """
        if type(nbytes) is not int or nbytes < 0:
            raise ValueError("Byte accounting requires a non-negative integer.")
        if nbytes > self._used:
            raise ValueError(
                f"Subtracting {nbytes} bytes would take recorded usage "
                f"({self._used} bytes) negative."
            )
        self._used -= nbytes
        self._persist()

    def account(self, nbytes: int) -> None:
        """Consume a hold first, then account any unreserved remainder."""
        consumed = min(nbytes, self._reserved)
        if consumed:
            self.consume(consumed)
        if nbytes - consumed:
            self.add(nbytes - consumed)

    def release(self, nbytes: int) -> None:
        if nbytes > self._reserved:
            raise AggregateLimitExceeded("Released bytes exceed the held reservation.")
        self._reserved -= nbytes

    def _persist(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_name(self.path.name + ".tmp")
        temporary.write_text(
            json.dumps({"used_bytes": self._used}, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        temporary.replace(self.path)


def check_disk_space(
    path: str | Path,
    required_bytes: int,
    headroom_bytes: int = 0,
    disk_usage: Callable[[str | Path], object] = shutil.disk_usage,
) -> None:
    """Fail before a download if the drive lacks the required space plus headroom."""
    if required_bytes < 0 or headroom_bytes < 0:
        raise ValueError("Disk requirements cannot be negative.")
    probe = Path(path)
    probe.mkdir(parents=True, exist_ok=True)
    free = disk_usage(probe).free
    if required_bytes + headroom_bytes > free:
        raise InsufficientDiskSpace(
            f"Need {required_bytes + headroom_bytes} bytes but only {free} are free "
            f"at {probe}."
        )


@dataclass
class ScratchMonitor:
    """Read-only scratch usage check for the bounded cell workspace."""

    path: Path
    limit_bytes: int = PER_CELL_LIMIT_BYTES

    def usage_bytes(self) -> int:
        return directory_bytes(self.path)

    def assert_within_limit(self) -> None:
        used = self.usage_bytes()
        if used > self.limit_bytes:
            raise StorageLimitExceeded(
                f"Scratch usage {used} exceeds the {self.limit_bytes}-byte limit."
            )


class SingleJobLock(AbstractContextManager["SingleJobLock"]):
    """Exclusive, crash-visible lock: at most one active local job."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._fd: int | None = None

    def acquire(self) -> "SingleJobLock":
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            self._fd = os.open(
                self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600
            )
        except FileExistsError as exc:
            raise ConcurrentJobError(
                f"Another acquisition job holds {self.path}; one active job is allowed."
            ) from exc
        os.write(self._fd, f"pid={os.getpid()}\n".encode("ascii"))
        return self

    def release(self) -> None:
        if self._fd is not None:
            os.close(self._fd)
            self._fd = None
        try:
            self.path.unlink()
        except FileNotFoundError:
            pass

    def __enter__(self) -> "SingleJobLock":
        return self.acquire()

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.release()


@dataclass(frozen=True)
class RetryPolicy:
    """Bounded retries; callers decide which exceptions are retryable."""

    max_attempts: int = 2

    def __post_init__(self) -> None:
        if type(self.max_attempts) is not int or self.max_attempts < 1:
            raise ValueError("Retry attempts must be a positive integer.")

    def run(
        self,
        operation: Callable[[], object],
        retry_on: tuple[type[BaseException], ...] = (Exception,),
    ) -> object:
        attempts = 0
        while True:
            attempts += 1
            try:
                return operation()
            except retry_on as exc:
                if attempts >= self.max_attempts:
                    raise RetryLimitExceeded(
                        f"Giving up after {attempts} attempt(s); last error: {exc}"
                    ) from exc


def parse_integrity(integrity: str) -> tuple[str, str]:
    algorithm, _, value = integrity.partition(":")
    if algorithm not in ("sha256", "md5") or not value:
        raise ValueError("Integrity must be sha256:<hex> or md5:<hex>.")
    return algorithm, value.lower()


def hash_file(path: str | Path, algorithm: str = "sha256") -> str:
    digest = sha256() if algorithm == "sha256" else md5()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_file(path: str | Path, integrity: str) -> str:
    algorithm, expected = parse_integrity(integrity)
    actual = hash_file(path, algorithm)
    if actual != expected:
        raise IntegrityError(
            f"{algorithm} mismatch for {Path(path).name}: expected {expected}, got {actual}."
        )
    return actual


def cleanup_partial(path: str | Path) -> bool:
    target = Path(path)
    if target.exists():
        target.unlink()
        return True
    return False


def total_size(paths: Iterable[str | Path]) -> int:
    return sum(Path(item).stat().st_size for item in paths if Path(item).is_file())
