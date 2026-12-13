"""Offline CDSE S3 contract: SigV4, metadata, bounded ranges and provenance.

The module never opens a socket. It builds signed request headers and validates
or executes ranged reads against a caller-supplied transport. Every test uses a
synthetic object and a fake transport.

CDSE S3 is path-style: ``https://eodata.dataspace.copernicus.eu/eodata/<key>``
with region ``default``. Credentials are temporary access/secret keys generated
through the CDSE S3 keys manager. They are never logged, formatted or stored in
documents by this module.
"""

from __future__ import annotations

from base64 import b64decode
from dataclasses import dataclass, field
from datetime import datetime, timezone
from hashlib import sha256
import hmac
import json
import os
from pathlib import Path
import re
from typing import BinaryIO, Callable, Iterable, Mapping, Protocol
from urllib.parse import quote, unquote, urlsplit

from pilot.acquisition.resources import RetryPolicy

DEFAULT_S3_ENDPOINT = "https://eodata.dataspace.copernicus.eu"
DEFAULT_S3_REGION = "default"
DEFAULT_S3_SERVICE = "s3"
UNSIGNED_PAYLOAD = "UNSIGNED-PAYLOAD"
EMPTY_SHA256 = sha256(b"").hexdigest()

S3_ENV_NAMES = (
    "CDSE_S3_ACCESS_KEY",
    "CDSE_S3_SECRET_KEY",
    "CDSE_S3_SESSION_TOKEN",
    "CDSE_S3_EXPIRES_AT",
)

_BUCKET = re.compile(r"^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$")
_CONTENT_RANGE = re.compile(r"bytes\s+(\d+)-(\d+)/(\d+)")
_UNSIGNED_HEADERS = frozenset(
    {
        "authorization",
        "connection",
        "expect",
        "keep-alive",
        "proxy-authenticate",
        "proxy-authorization",
        "te",
        "trailer",
        "transfer-encoding",
        "upgrade",
        "user-agent",
    }
)


class S3Error(RuntimeError):
    """Base class for offline S3 contract failures."""


class S3CredentialError(S3Error):
    """Credentials are missing, malformed or expired."""


class S3MetadataError(S3Error):
    """A HEAD response does not expose the required object metadata."""


class S3RevisionError(S3Error):
    """The object no longer matches the pinned revision."""


class S3RequestError(S3Error):
    """The provider returned a status outside the request contract."""


class TransientS3Error(S3Error):
    """A retryable transport or server failure."""


class RangeContractError(S3Error):
    """A ranged response violates the requested byte contract."""


class RangeBudgetExceeded(S3Error):
    """A planned or streamed read would exceed its byte budget."""


class FullObjectReadRefused(RangeContractError):
    """A full-body response or full-object plan was refused by design."""


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


@dataclass(frozen=True, repr=False)
class S3Credentials:
    """Temporary CDSE S3 credentials. ``repr`` never reveals the secret."""

    access_key: str
    secret_key: str
    session_token: str | None = None
    expires_at: datetime | None = None

    def __post_init__(self) -> None:
        if not self.access_key.strip() or not self.secret_key.strip():
            raise S3CredentialError("S3 access and secret keys are required.")
        if "\n" in self.access_key or "\n" in self.secret_key:
            raise S3CredentialError("S3 keys must not contain line breaks.")
        if self.expires_at is not None:
            object.__setattr__(self, "expires_at", _as_utc(self.expires_at))

    def is_expired(self, now: datetime | None = None) -> bool:
        if self.expires_at is None:
            return False
        return _as_utc(now or _utcnow()) >= self.expires_at

    def assert_valid(self, now: datetime | None = None) -> None:
        if self.is_expired(now):
            raise S3CredentialError("The CDSE S3 credentials have expired.")

    def __repr__(self) -> str:
        expiry = self.expires_at.isoformat() if self.expires_at else None
        token = "present" if self.session_token else "none"
        return (
            "S3Credentials(access_key='[REDACTED]', secret_key='[REDACTED]', "
            f"session_token={token!r}, expires_at={expiry!r})"
        )


def credentials_from_env(
    environ: Mapping[str, str] | None = None,
    names: tuple[str, ...] = S3_ENV_NAMES,
) -> S3Credentials:
    """Read temporary S3 keys from an explicitly supplied environment.

    This is a runtime entry point. It is never called at import time and it never
    logs or formats the values. A missing key or a malformed expiry is an error,
    not an empty credential.
    """
    values = environ if environ is not None else os.environ
    access, secret, token, expires = (values.get(name, "").strip() for name in names)
    if not access or not secret:
        raise S3CredentialError(
            "CDSE S3 credentials are not set in the process environment."
        )
    expiry: datetime | None = None
    if expires:
        try:
            expiry = datetime.fromisoformat(expires.replace("Z", "+00:00"))
        except ValueError as exc:
            raise S3CredentialError("CDSE_S3_EXPIRES_AT is not ISO-8601.") from exc
    return S3Credentials(
        access_key=access,
        secret_key=secret,
        session_token=token or None,
        expires_at=expiry,
    )


@dataclass(frozen=True)
class S3Location:
    """A path-style S3 object location on the CDSE eodata endpoint."""

    bucket: str
    key: str
    endpoint: str = DEFAULT_S3_ENDPOINT
    region: str = DEFAULT_S3_REGION

    def __post_init__(self) -> None:
        if not _BUCKET.fullmatch(self.bucket or ""):
            raise ValueError("S3 bucket must be a lowercase DNS-style name.")
        key = (self.key or "").strip().lstrip("/")
        if not key:
            raise ValueError("An S3 object key is required.")
        if ".." in key.split("/") or "\x00" in key or "\n" in key:
            raise ValueError("The S3 object key contains an unsafe path segment.")
        object.__setattr__(self, "key", key)
        parts = urlsplit(self.endpoint)
        if parts.scheme != "https" or not parts.netloc:
            raise ValueError("The S3 endpoint must be an https URL.")
        if parts.query or parts.fragment:
            raise ValueError("The S3 endpoint must not carry a query or fragment.")
        if not self.region.strip():
            raise ValueError("An S3 region is required.")
        object.__setattr__(self, "endpoint", self.endpoint.rstrip("/"))

    @classmethod
    def from_uri(
        cls,
        uri: str,
        *,
        endpoint: str = DEFAULT_S3_ENDPOINT,
        region: str = DEFAULT_S3_REGION,
    ) -> "S3Location":
        if not uri.startswith("s3://"):
            raise ValueError("Expected an s3://bucket/key URI.")
        parts = urlsplit(uri)
        if parts.query or parts.fragment or parts.username or parts.password:
            raise ValueError("An s3:// URI must not carry credentials or a query.")
        key = unquote(parts.path.lstrip("/"))
        return cls(bucket=parts.netloc, key=key, endpoint=endpoint, region=region)

    @property
    def canonical_uri(self) -> str:
        return "/" + quote(self.bucket, safe="-._~") + "/" + quote(
            self.key, safe="/-._~"
        )

    @property
    def url(self) -> str:
        return self.endpoint + self.canonical_uri

    @property
    def host(self) -> str:
        return urlsplit(self.endpoint).netloc.lower()


def _canonical_query(raw: str) -> str:
    if not raw:
        return ""
    pairs = []
    for part in raw.split("&"):
        name, _, value = part.partition("=")
        pairs.append(
            (
                quote(unquote(name), safe="-._~"),
                quote(unquote(value), safe="-._~"),
            )
        )
    return "&".join(f"{name}={value}" for name, value in sorted(pairs))


def _canonical_headers(headers: Mapping[str, object]) -> tuple[str, str]:
    rendered: dict[str, str] = {}
    for name, value in headers.items():
        lowered = str(name).strip().lower()
        if lowered in _UNSIGNED_HEADERS:
            continue
        rendered[lowered] = " ".join(str(value).strip().split())
    if "host" not in rendered:
        raise ValueError("SigV4 canonical headers require a host header.")
    lines = [f"{name}:{rendered[name]}" for name in sorted(rendered)]
    return "\n".join(lines) + "\n", ";".join(sorted(rendered))


def canonical_request(
    method: str,
    canonical_uri: str,
    canonical_query_string: str,
    headers: Mapping[str, object],
    payload_hash: str,
) -> tuple[str, str]:
    """Return ``(canonical_request, signed_headers)`` for SigV4."""
    canonical_headers, signed_headers = _canonical_headers(headers)
    request = (
        f"{method.upper()}\n{canonical_uri}\n{canonical_query_string}\n"
        f"{canonical_headers}\n{signed_headers}\n{payload_hash}"
    )
    return request, signed_headers


def _signing_key(secret_key: str, date_stamp: str, region: str, service: str) -> bytes:
    key = ("AWS4" + secret_key).encode("utf-8")
    key = hmac.new(key, date_stamp.encode("utf-8"), sha256).digest()
    key = hmac.new(key, region.encode("utf-8"), sha256).digest()
    key = hmac.new(key, service.encode("utf-8"), sha256).digest()
    return hmac.new(key, b"aws4_request", sha256).digest()


def sign_parts(
    *,
    method: str,
    canonical_uri: str,
    host: str,
    credentials: S3Credentials,
    region: str,
    service: str,
    now: datetime,
    canonical_query_string: str = "",
    headers: Mapping[str, object] | None = None,
    payload_hash: str = UNSIGNED_PAYLOAD,
    include_date: bool = True,
    include_content_sha256: bool = True,
) -> dict[str, str]:
    """Build the signed headers for one request without sending it."""
    credentials.assert_valid(now)
    amz_date = _as_utc(now).strftime("%Y%m%dT%H%M%SZ")
    date_stamp = amz_date[:8]
    merged: dict[str, object] = dict(headers or {})
    merged["host"] = host
    if include_date:
        merged["x-amz-date"] = amz_date
    if include_content_sha256:
        merged["x-amz-content-sha256"] = payload_hash
    if credentials.session_token:
        merged["x-amz-security-token"] = credentials.session_token

    request, signed_headers = canonical_request(
        method, canonical_uri, canonical_query_string, merged, payload_hash
    )
    scope = f"{date_stamp}/{region}/{service}/aws4_request"
    string_to_sign = (
        "AWS4-HMAC-SHA256\n"
        f"{amz_date}\n{scope}\n{sha256(request.encode('utf-8')).hexdigest()}"
    )
    signature = hmac.new(
        _signing_key(credentials.secret_key, date_stamp, region, service),
        string_to_sign.encode("utf-8"),
        sha256,
    ).hexdigest()

    signed = {str(name).lower(): str(value) for name, value in merged.items()}
    signed["authorization"] = (
        "AWS4-HMAC-SHA256 "
        f"Credential={credentials.access_key}/{scope}, "
        f"SignedHeaders={signed_headers}, Signature={signature}"
    )
    return signed


@dataclass(frozen=True)
class SigV4Signer:
    service: str = DEFAULT_S3_SERVICE

    def sign(
        self,
        method: str,
        location: S3Location,
        credentials: S3Credentials,
        *,
        headers: Mapping[str, object] | None = None,
        now: datetime | None = None,
        payload_hash: str = UNSIGNED_PAYLOAD,
    ) -> dict[str, str]:
        return sign_parts(
            method=method,
            canonical_uri=location.canonical_uri,
            host=location.host,
            credentials=credentials,
            region=location.region,
            service=self.service,
            now=now or _utcnow(),
            headers=headers,
            payload_hash=payload_hash,
        )


class S3HttpTransport(Protocol):
    def request(
        self, method: str, url: str, headers: Mapping[str, str]
    ) -> "S3Response": ...


class S3Response(Protocol):
    status: int
    headers: Mapping[str, str]

    def iter_bytes(self, chunk_size: int = 1024 * 1024): ...


class S3SigningTransport:
    """Adapt ``StreamingDownloader`` to signed GETs for ``s3://`` URLs.

    Plain HTTPS URLs pass through unchanged. The inner transport is any object
    with an ``open(url, headers)`` method, including the existing fake transports
    in the test suite.
    """

    def __init__(
        self,
        inner,
        credentials: S3Credentials,
        *,
        signer: SigV4Signer | None = None,
        endpoint: str = DEFAULT_S3_ENDPOINT,
        region: str = DEFAULT_S3_REGION,
        clock: Callable[[], datetime] = _utcnow,
    ) -> None:
        self.inner = inner
        self.credentials = credentials
        self.signer = signer or SigV4Signer()
        self.endpoint = endpoint
        self.region = region
        self.clock = clock

    def open(self, url: str, headers: Mapping[str, str] | None = None):
        if url.startswith("s3://"):
            location = S3Location.from_uri(
                url, endpoint=self.endpoint, region=self.region
            )
            self.credentials.assert_valid(self.clock())
            signed = self.signer.sign(
                "GET",
                location,
                self.credentials,
                headers=headers,
                now=self.clock(),
            )
            return self.inner.open(location.url, signed)
        if not url.startswith("https://"):
            raise ValueError("Only HTTPS or s3:// URLs can be signed.")
        return self.inner.open(url, headers)


def _get(headers: Mapping[str, object], name: str) -> str | None:
    wanted = name.lower()
    for key, value in headers.items():
        if str(key).lower() == wanted:
            return str(value)
    return None


def normalise_etag(value: str) -> str:
    text = value.strip()
    if text.startswith("W/"):
        text = text[2:]
    return text.strip('"')


def _sha256_from_b64(value: str) -> str:
    try:
        decoded = b64decode(value, validate=True)
    except Exception as exc:  # noqa: BLE001 - provider metadata is untrusted
        raise S3MetadataError("x-amz-checksum-sha256 is not valid base64.") from exc
    if len(decoded) != 32:
        raise S3MetadataError("x-amz-checksum-sha256 is not a SHA-256 digest.")
    return decoded.hex()


@dataclass(frozen=True)
class S3ObjectMetadata:
    location: S3Location
    size_bytes: int
    etag: str | None = None
    last_modified: str | None = None
    content_type: str | None = None
    checksum_sha256: str | None = None
    version_id: str | None = None
    storage_class: str | None = None
    metadata: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if type(self.size_bytes) is not int or self.size_bytes < 0:
            raise S3MetadataError("Object size must be a non-negative integer.")
        if self.etag is not None:
            object.__setattr__(self, "etag", normalise_etag(self.etag))
        if self.checksum_sha256 is not None:
            value = self.checksum_sha256.lower()
            if not re.fullmatch(r"[0-9a-f]{64}", value):
                raise S3MetadataError("checksum_sha256 must be 64 hex characters.")
            object.__setattr__(self, "checksum_sha256", value)
        object.__setattr__(self, "metadata", dict(self.metadata))

    def matches(
        self,
        *,
        expected_size: int | None = None,
        expected_etag: str | None = None,
        expected_sha256: str | None = None,
    ) -> bool:
        try:
            self.assert_matches(
                expected_size=expected_size,
                expected_etag=expected_etag,
                expected_sha256=expected_sha256,
            )
        except S3RevisionError:
            return False
        return True

    def assert_matches(
        self,
        *,
        expected_size: int | None = None,
        expected_etag: str | None = None,
        expected_sha256: str | None = None,
    ) -> None:
        if expected_size is not None and self.size_bytes != expected_size:
            raise S3RevisionError(
                f"Object size {self.size_bytes} does not match pinned {expected_size}."
            )
        if expected_etag is not None and (
            self.etag is None or self.etag != normalise_etag(expected_etag)
        ):
            raise S3RevisionError("The object ETag no longer matches the pinned revision.")
        if expected_sha256 is not None and (
            self.checksum_sha256 is None
            or self.checksum_sha256 != expected_sha256.lower()
        ):
            raise S3RevisionError(
                "The provider SHA-256 no longer matches the pinned checksum."
            )


def parse_head_headers(
    headers: Mapping[str, object], location: S3Location
) -> S3ObjectMetadata:
    raw_length = _get(headers, "content-length")
    if raw_length is None:
        raise S3MetadataError("A HEAD response must include Content-Length.")
    try:
        size = int(raw_length)
    except ValueError as exc:
        raise S3MetadataError("Content-Length is not an integer.") from exc
    checksum = _get(headers, "x-amz-checksum-sha256")
    metadata = {
        str(key).lower()[len("x-amz-meta-") :]: str(value)
        for key, value in headers.items()
        if str(key).lower().startswith("x-amz-meta-")
    }
    etag = _get(headers, "etag")
    return S3ObjectMetadata(
        location=location,
        size_bytes=size,
        etag=normalise_etag(etag) if etag else None,
        last_modified=_get(headers, "last-modified"),
        content_type=_get(headers, "content-type"),
        checksum_sha256=_sha256_from_b64(checksum) if checksum else None,
        version_id=_get(headers, "x-amz-version-id"),
        storage_class=_get(headers, "x-amz-storage-class"),
        metadata=metadata,
    )


def _status_error(status: int, operation: str) -> S3Error:
    if status in (401, 403):
        return S3CredentialError(
            f"{operation} was refused (HTTP {status}); check S3 entitlement."
        )
    if status == 404:
        return S3RequestError(f"{operation} target object was not found.")
    if status in (408, 425, 429, 500, 502, 503, 504):
        return TransientS3Error(f"{operation} returned transient HTTP {status}.")
    return S3RequestError(f"{operation} returned HTTP {status}.")


def head_object(
    transport: S3HttpTransport,
    location: S3Location,
    credentials: S3Credentials,
    *,
    signer: SigV4Signer | None = None,
    now: datetime | None = None,
) -> S3ObjectMetadata:
    """Inspect object metadata without downloading a body."""
    signer = signer or SigV4Signer()
    headers = signer.sign("HEAD", location, credentials, now=now)
    response = transport.request("HEAD", location.url, headers)
    if response.status != 200:
        raise _status_error(response.status, "HEAD")
    return parse_head_headers(response.headers, location)


@dataclass(frozen=True, order=True)
class ByteRange:
    start: int
    length: int

    def __post_init__(self) -> None:
        if type(self.start) is not int or self.start < 0:
            raise ValueError("Range start must be a non-negative integer.")
        if type(self.length) is not int or self.length <= 0:
            raise ValueError("Range length must be a positive integer.")

    @property
    def end(self) -> int:
        return self.start + self.length - 1

    @property
    def header_value(self) -> str:
        return f"bytes={self.start}-{self.end}"


@dataclass(frozen=True)
class RangePlan:
    object_size: int
    ranges: tuple[ByteRange, ...]
    total_bytes: int
    coverage_fraction: float

    @property
    def is_full_object(self) -> bool:
        return self.total_bytes >= self.object_size


def _merge(ranges: Iterable[ByteRange]) -> list[ByteRange]:
    ordered = sorted(ranges)
    merged: list[ByteRange] = []
    for item in ordered:
        if merged and item.start <= merged[-1].end + 1:
            last = merged[-1]
            end = max(last.end, item.end)
            merged[-1] = ByteRange(last.start, end - last.start + 1)
        else:
            merged.append(item)
    return merged


def plan_ranges(
    object_size: int,
    windows: Iterable[ByteRange],
    *,
    cap_bytes: int,
    max_chunk_bytes: int = 8 * 1024 * 1024,
    allow_full_object: bool = False,
) -> RangePlan:
    """Plan bounded ranges for selected object windows.

    The caller derives byte windows from the actual COG/JP2 block layout. This
    function coalesces and chunks them, refuses a plan above ``cap_bytes`` and,
    by default, refuses a plan that would read the complete object. That makes a
    full-product fallback an explicit decision rather than an accident.
    """
    if type(object_size) is not int or object_size <= 0:
        raise ValueError("Object size must be a positive integer.")
    if type(cap_bytes) is not int or cap_bytes <= 0:
        raise RangeBudgetExceeded("A positive per-object byte cap is required.")
    if type(max_chunk_bytes) is not int or max_chunk_bytes <= 0:
        raise ValueError("max_chunk_bytes must be a positive integer.")

    selected = list(windows)
    if not selected:
        raise RangeContractError("At least one byte window is required.")
    for item in selected:
        if item.end >= object_size:
            raise RangeContractError("A byte window lies outside the object.")
    merged = _merge(selected)
    chunks: list[ByteRange] = []
    for item in merged:
        offset = item.start
        remaining = item.length
        while remaining:
            length = min(remaining, max_chunk_bytes)
            chunks.append(ByteRange(offset, length))
            offset += length
            remaining -= length
    total = sum(item.length for item in chunks)
    if total > cap_bytes:
        raise RangeBudgetExceeded(
            f"Planned {total} bytes exceeds the {cap_bytes}-byte per-object cap."
        )
    if total >= object_size and not allow_full_object:
        raise FullObjectReadRefused(
            "The range plan covers the complete object; a bounded AOI read was required."
        )
    return RangePlan(
        object_size=object_size,
        ranges=tuple(chunks),
        total_bytes=total,
        coverage_fraction=total / object_size,
    )


@dataclass
class TransferBudget:
    limit_bytes: int
    _used: int = 0

    def __post_init__(self) -> None:
        if type(self.limit_bytes) is not int or self.limit_bytes <= 0:
            raise ValueError("A positive transfer budget is required.")

    @property
    def used_bytes(self) -> int:
        return self._used

    @property
    def remaining_bytes(self) -> int:
        return max(self.limit_bytes - self._used, 0)

    def consume(self, nbytes: int) -> None:
        if type(nbytes) is not int or nbytes < 0:
            raise ValueError("Byte accounting requires a non-negative integer.")
        if self._used + nbytes > self.limit_bytes:
            raise RangeBudgetExceeded(
                f"Reading {nbytes} bytes would exceed the {self.limit_bytes}-byte budget."
            )
        self._used += nbytes


@dataclass(frozen=True)
class RangeReadResult:
    start: int
    length: int
    sha256: str
    attempts: int
    bytes_read: int


@dataclass(frozen=True)
class S3ReadTrace:
    location: S3Location
    object_size: int
    etag: str | None
    checksum_sha256: str | None
    ranges: tuple[RangeReadResult, ...]
    bytes_read: int
    data: bytes | None = None

    def provenance(self) -> dict[str, object]:
        return {
            "bucket": self.location.bucket,
            "key": self.location.key,
            "endpoint": self.location.endpoint,
            "object_size": self.object_size,
            "etag": self.etag,
            "checksum_sha256": self.checksum_sha256,
            "bytes_read": self.bytes_read,
            "ranges": [
                {
                    "start": item.start,
                    "length": item.length,
                    "sha256": item.sha256,
                    "attempts": item.attempts,
                    "bytes_read": item.bytes_read,
                }
                for item in self.ranges
            ],
        }


def _parse_content_range(value: str) -> tuple[int, int, int]:
    match = _CONTENT_RANGE.fullmatch(value.strip())
    if not match:
        raise RangeContractError("Malformed Content-Range header.")
    return int(match.group(1)), int(match.group(2)), int(match.group(3))


@dataclass
class S3RangeReader:
    transport: S3HttpTransport
    credentials: S3Credentials
    signer: SigV4Signer = field(default_factory=SigV4Signer)
    retry: RetryPolicy = field(default_factory=RetryPolicy)
    clock: Callable[[], datetime] = _utcnow
    max_memory_bytes: int = 16 * 1024 * 1024

    def head(self, location: S3Location) -> S3ObjectMetadata:
        return head_object(
            self.transport,
            location,
            self.credentials,
            signer=self.signer,
            now=self.clock(),
        )

    def fetch(
        self,
        location: S3Location,
        plan: RangePlan,
        *,
        sink: BinaryIO | None = None,
        expected_etag: str | None = None,
        metadata: S3ObjectMetadata | None = None,
        budget: TransferBudget | None = None,
        collect: bool = True,
    ) -> S3ReadTrace:
        """Execute a bounded range plan and return a provenance trace.

        ``sink`` is a seekable binary file. When it is omitted the bytes are
        returned in memory, which is capped by ``max_memory_bytes``. Passing the
        HEAD ``metadata`` adds the verified size, ETag and provider checksum to
        the trace and refuses a plan built for a different object revision.
        """
        self.credentials.assert_valid(self.clock())
        if metadata is not None:
            if metadata.location != location:
                raise S3RevisionError("HEAD metadata belongs to a different object.")
            metadata.assert_matches(
                expected_size=plan.object_size,
                expected_etag=expected_etag,
            )
            if expected_etag is None and metadata.etag is not None:
                expected_etag = metadata.etag
        if sink is None and plan.total_bytes > self.max_memory_bytes:
            raise RangeContractError(
                "A range plan above max_memory_bytes requires a seekable sink."
            )
        buffer = bytearray()
        results: list[RangeReadResult] = []
        for item in plan.ranges:
            result = self._fetch_range(
                location,
                plan.object_size,
                item,
                sink=sink,
                expected_etag=expected_etag,
                budget=budget,
                collect=collect,
                buffer=buffer,
            )
            results.append(result)
        return S3ReadTrace(
            location=location,
            object_size=plan.object_size,
            etag=(
                metadata.etag
                if metadata is not None and metadata.etag is not None
                else (normalise_etag(expected_etag) if expected_etag else None)
            ),
            checksum_sha256=metadata.checksum_sha256 if metadata is not None else None,
            ranges=tuple(results),
            bytes_read=sum(item.bytes_read for item in results),
            data=bytes(buffer) if (collect and sink is None) else None,
        )

    def _fetch_range(
        self,
        location: S3Location,
        object_size: int,
        item: ByteRange,
        *,
        sink: BinaryIO | None,
        expected_etag: str | None,
        budget: TransferBudget | None,
        collect: bool,
        buffer: bytearray,
    ) -> RangeReadResult:
        start = item.start
        remaining = item.length
        attempts = 0
        bytes_read = 0
        digest = sha256()

        while remaining:
            attempts += 1
            headers = {"Range": f"bytes={start}-{start + remaining - 1}"}
            if expected_etag:
                headers["If-Match"] = normalise_etag(expected_etag)
            signed = self.signer.sign(
                "GET",
                location,
                self.credentials,
                headers=headers,
                now=self.clock(),
            )
            try:
                response = self.transport.request("GET", location.url, signed)
            except (TransientS3Error, OSError):
                if attempts >= self.retry.max_attempts:
                    raise
                continue
            if response.status == 412:
                raise S3RevisionError(
                    "The provider rejected If-Match; the object revision changed."
                )
            if response.status == 200:
                raise FullObjectReadRefused(
                    "The provider ignored the Range request and offered the full object."
                )
            if response.status != 206:
                error = _status_error(response.status, "Range GET")
                if isinstance(error, TransientS3Error) and attempts < self.retry.max_attempts:
                    continue
                raise error

            raw_range = _get(response.headers, "content-range")
            if raw_range is None:
                raise RangeContractError("A ranged response needs Content-Range.")
            response_start, response_end, total = _parse_content_range(raw_range)
            if total != object_size:
                raise S3RevisionError("Content-Range total disagrees with the HEAD size.")
            if response_start != start or response_end != start + remaining - 1:
                raise RangeContractError(
                    "Content-Range does not match the requested window."
                )

            received = 0
            for chunk in response.iter_bytes(1024 * 1024):
                if not chunk:
                    continue
                if received + len(chunk) > remaining:
                    raise RangeContractError("The provider sent more bytes than requested.")
                if budget is not None:
                    budget.consume(len(chunk))
                digest.update(chunk)
                if sink is not None:
                    sink.seek(start + received)
                    sink.write(chunk)
                elif collect:
                    buffer.extend(chunk)
                received += len(chunk)
                bytes_read += len(chunk)

            start += received
            remaining -= received
            if remaining and attempts >= self.retry.max_attempts:
                raise TransientS3Error(
                    "A short ranged response exhausted the retry budget."
                )

        return RangeReadResult(
            start=item.start,
            length=item.length,
            sha256=digest.hexdigest(),
            attempts=attempts,
            bytes_read=bytes_read,
        )


def write_read_trace(trace: S3ReadTrace, path: str | Path) -> Path:
    """Write a credential-free provenance record atomically."""
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".tmp")
    temporary.write_text(
        json.dumps(trace.provenance(), indent=2, sort_keys=True, ensure_ascii=True)
        + "\n",
        encoding="utf-8",
    )
    temporary.replace(destination)
    return destination
