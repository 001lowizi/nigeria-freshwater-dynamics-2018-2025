"""Streaming OData/S3 download with resume, integrity and local enforcement.

No network access occurs unless a caller supplies a transport (or constructs the
default ``UrllibTransport``) and invokes ``download`` with authorised inputs.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from hashlib import sha256
import logging
import os
from pathlib import Path
import re
from typing import Iterator, Mapping, Protocol
from urllib.parse import quote

from pilot.acquisition.auth import Redactor
from pilot.acquisition.resources import (
    AggregateLedger,
    CellStorageGuard,
    IntegrityError,
    RetryLimitExceeded,
    RetryPolicy,
    check_disk_space,
    cleanup_partial,
    hash_file,
    parse_integrity,
)

LOGGER = logging.getLogger("pilot.acquisition.download")


class DownloadError(RuntimeError):
    """Base class for download failures."""


class TransientDownloadError(DownloadError):
    """A retryable transport or server failure."""


class UnexpectedStatus(DownloadError):
    """The server returned a status outside the download contract."""


class Response(Protocol):
    status: int
    headers: Mapping[str, str]

    def iter_bytes(self, chunk_size: int = 1024 * 1024) -> Iterator[bytes]: ...


class Transport(Protocol):
    def open(self, url: str, headers: Mapping[str, str] | None = None) -> Response: ...


@dataclass(frozen=True)
class DownloadRequest:
    product_id: str
    url: str
    destination: Path
    expected_size: int | None = None
    integrity: str | None = None
    endpoint_kind: str = "odata"

    def __post_init__(self) -> None:
        if not self.product_id.strip():
            raise ValueError("A product identifier is required.")
        if self.endpoint_kind not in ("odata", "s3"):
            raise ValueError("Endpoint kind must be 'odata' or 's3'.")
        if self.endpoint_kind == "s3":
            if not re.match(r"^(https?|s3)://", self.url):
                raise ValueError(
                    "An s3 request needs an https asset, a presigned URL or an "
                    "s3://bucket/key URI handled by a signing transport."
                )
        elif not re.match(r"^https?://", self.url):
            raise ValueError(
                "The OData downloader streams HTTPS URLs. Use endpoint_kind='s3' "
                "with a signing transport for an s3:// object."
            )
        if self.expected_size is not None and (
            type(self.expected_size) is not int or self.expected_size < 0
        ):
            raise ValueError("Expected size must be a non-negative integer or null.")
        if self.integrity is not None:
            parse_integrity(self.integrity)
        object.__setattr__(self, "destination", Path(self.destination))


@dataclass(frozen=True)
class DownloadResult:
    product_id: str
    path: Path
    bytes_written: int
    sha256: str
    attempts: int
    resumed: bool


def s3_https_url(bucket: str, key: str, region: str = "eu-central-1") -> str:
    """Map a bucket/key to a generic virtual-hosted HTTPS URL.

    This is not the CDSE layout. CDSE uses path-style
    ``https://eodata.dataspace.copernicus.eu/eodata/<key>`` and requires SigV4
    signing; use :class:`pilot.acquisition.s3.S3Location` and
    :class:`pilot.acquisition.s3.S3SigningTransport` for that route. This helper
    remains for the generic HTTPS-asset case and its existing tests.
    """
    if not bucket or not key:
        raise ValueError("Both bucket and key are required.")
    return f"https://{bucket}.s3.{region}.amazonaws.com/{quote(key.lstrip('/'))}"


def _header(headers: Mapping[str, str], name: str) -> str | None:
    wanted = name.lower()
    for key, value in headers.items():
        if key.lower() == wanted:
            return str(value)
    return None


def _content_range(value: str) -> tuple[int, int | None]:
    match = re.fullmatch(r"bytes\s+(\d+)-(\d+)/(\d+|\*)", value.strip())
    if not match:
        raise UnexpectedStatus("Malformed Content-Range header.")
    total = None if match.group(3) == "*" else int(match.group(3))
    return int(match.group(1)), total


class UrllibResponse:
    def __init__(self, raw) -> None:
        self._raw = raw
        self.status = int(getattr(raw, "status", 200))
        self.headers = {key: value for key, value in raw.headers.items()}

    def iter_bytes(self, chunk_size: int = 1024 * 1024) -> Iterator[bytes]:
        while True:
            chunk = self._raw.read(chunk_size)
            if not chunk:
                return
            yield chunk


class UrllibTransport:
    """Default live transport. Constructed only when a real download is intended."""

    def open(self, url: str, headers: Mapping[str, str] | None = None) -> Response:
        import urllib.error
        import urllib.request

        request = urllib.request.Request(url, headers=dict(headers or {}), method="GET")
        try:
            raw = urllib.request.urlopen(request, timeout=60)
        except urllib.error.HTTPError as exc:
            if exc.code in (408, 425, 429, 500, 502, 503, 504):
                raise TransientDownloadError(f"HTTP {exc.code} from provider.") from exc
            raise UnexpectedStatus(f"HTTP {exc.code} from provider.") from exc
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            raise TransientDownloadError("Provider connection failed.") from exc
        return UrllibResponse(raw)


@dataclass
class StreamingDownloader:
    transport: Transport
    retry: RetryPolicy = RetryPolicy()
    redactor: Redactor = Redactor()
    chunk_size: int = 1024 * 1024

    def download(
        self,
        request: DownloadRequest,
        *,
        cell_guard: CellStorageGuard,
        aggregate: AggregateLedger,
        headroom_bytes: int = 0,
    ) -> DownloadResult:
        destination = Path(request.destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        partial = Path(str(destination) + ".part")
        expected = request.expected_size
        existing = partial.stat().st_size if partial.is_file() else 0

        if expected is not None and existing > expected:
            cleanup_partial(partial)
            cell_guard.recompute()
            existing = 0

        remaining = expected - existing if expected is not None else 0
        check_disk_space(destination.parent, remaining, headroom_bytes)
        reserved = remaining
        if reserved:
            aggregate.reserve(reserved)

        attempts = 0
        result: DownloadResult | None = None
        LOGGER.debug(
            "requesting %s from %s",
            request.product_id,
            self.redactor.url(request.url),
        )
        try:
            while True:
                attempts += 1
                existing = partial.stat().st_size if partial.is_file() else 0
                if expected is not None and existing == expected and existing > 0:
                    digest = self._verify_partial(partial, request.integrity)
                    partial.replace(destination)
                    result = DownloadResult(
                        product_id=request.product_id,
                        path=destination,
                        bytes_written=expected,
                        sha256=digest,
                        attempts=attempts,
                        resumed=True,
                    )
                    break
                try:
                    result = replace(
                        self._stream_once(
                            request,
                            partial,
                            existing,
                            expected,
                            cell_guard,
                            aggregate,
                        ),
                        attempts=attempts,
                    )
                    break
                except TransientDownloadError as exc:
                    if attempts >= self.retry.max_attempts:
                        raise RetryLimitExceeded(
                            f"Giving up on {request.product_id} after {attempts} attempt(s)."
                        ) from exc
                    LOGGER.warning(
                        "transient failure for %s; resuming after attempt %s",
                        request.product_id,
                        attempts,
                    )
        except IntegrityError:
            cleanup_partial(partial)
            cell_guard.recompute()
            raise
        finally:
            if reserved:
                released = min(reserved, aggregate.reserved_bytes)
                if released:
                    aggregate.release(released)

        if result is None:
            raise DownloadError("The download ended without a result.")
        LOGGER.info(
            "downloaded %s (%s bytes, %s attempt(s))",
            request.product_id,
            result.bytes_written,
            result.attempts,
        )
        return result

    def _stream_once(
        self,
        request: DownloadRequest,
        partial: Path,
        existing: int,
        expected: int | None,
        cell_guard: CellStorageGuard,
        aggregate: AggregateLedger,
    ) -> DownloadResult:
        headers = {"Range": f"bytes={existing}-"} if existing else {}
        response = self.transport.open(request.url, headers)

        if existing:
            if response.status != 206:
                raise UnexpectedStatus(
                    "The provider did not honour the resume range; refusing to restart."
                )
            content_range = _header(response.headers, "Content-Range")
            if content_range is None:
                raise UnexpectedStatus("A resumed response needs Content-Range.")
            start, total = _content_range(content_range)
            if start != existing:
                raise UnexpectedStatus("Content-Range does not start at the partial size.")
            if expected is not None and total is not None and total != expected:
                raise IntegrityError("Content-Range total disagrees with the manifest size.")
        elif response.status not in (200, 206):
            raise UnexpectedStatus(f"Unexpected download status HTTP {response.status}.")

        digest = sha256()
        written = existing
        if existing:
            with partial.open("rb") as stream:
                for chunk in iter(lambda: stream.read(self.chunk_size), b""):
                    digest.update(chunk)

        mode = "ab" if existing else "wb"
        with partial.open(mode) as stream:
            for chunk in response.iter_bytes(self.chunk_size):
                if not chunk:
                    continue
                if expected is not None and written + len(chunk) > expected:
                    raise IntegrityError("The provider sent more bytes than expected.")
                cell_guard.account(len(chunk))
                aggregate.account(len(chunk))
                stream.write(chunk)
                digest.update(chunk)
                written += len(chunk)
            stream.flush()
            os.fsync(stream.fileno())

        if expected is not None and written != expected:
            if written > expected:
                raise IntegrityError("The provider wrote more bytes than expected.")
            raise TransientDownloadError(
                f"Expected {expected} bytes but received {written}; "
                "partial retained for resume."
            )

        sha_value = digest.hexdigest()
        if request.integrity:
            algorithm, expected_digest = parse_integrity(request.integrity)
            actual = sha_value if algorithm == "sha256" else hash_file(partial, algorithm)
            if actual != expected_digest:
                raise IntegrityError(
                    f"{algorithm} mismatch for {request.product_id}: "
                    f"expected {expected_digest}, got {actual}."
                )

        partial.replace(request.destination)
        return DownloadResult(
            product_id=request.product_id,
            path=Path(request.destination),
            bytes_written=written,
            sha256=sha_value,
            attempts=1,
            resumed=existing > 0,
        )

    @staticmethod
    def _verify_partial(partial: Path, integrity: str | None) -> str:
        if integrity:
            algorithm, expected = parse_integrity(integrity)
            actual = hash_file(partial, algorithm)
            if actual != expected:
                raise IntegrityError("Existing partial fails its integrity contract.")
        return hash_file(partial, "sha256")
