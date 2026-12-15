"""Bounded AOI reads of individual CDSE S3 objects (COG tiles and JP2 tile-parts).

The module never opens a socket by itself: every network call goes through a
caller-supplied transport, so the whole path is testable offline. Reads are
planned from the object's own block layout - TIFF tile tables for the Sentinel-1
COGs and JPEG 2000 tile-parts for the Sentinel-2 bands - and executed as
validated ``206`` range requests under a transfer budget.

Design contract:

- Only the blocks that cover the approved AOI window are transferred. A plan
  that would read the complete object, and a ``200`` full-body fallback, are
  refused.
- Every response is checked for status, ``Content-Range``, exact byte length
  and (when pinned) the object ETag before the bytes are accepted.
- Assembled subset files are rebuilt as small, self-consistent rasters: the
  TIFF ``ImageWidth``/``ImageLength``/tiepoints and the JPEG 2000 ``SIZ``/
  ``ihdr``/tile indices are rewritten so a decoder never sees a hole.
- Byte counts are accumulated on the client so a run can report exactly how
  much was transferred per object.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import re
import struct
from typing import Callable, Mapping, Protocol

from pilot.acquisition.resources import RetryPolicy
from pilot.acquisition.s3 import (
    RangeBudgetExceeded,
    S3Credentials,
    S3Error,
    S3Location,
    S3RequestError,
    SigV4Signer,
    TransferBudget,
)

__all__ = [
    "ObjectInfo",
    "RangeTransport",
    "UrllibRangeTransport",
    "S3ObjectClient",
    "TiffLayout",
    "parse_tiff_layout",
    "read_tiff_layout",
    "read_tile_table",
    "TiffBlock",
    "build_tiff_subset",
    "Jp2Layout",
    "read_jp2_layout",
    "Jp2Block",
    "build_jp2_subset",
    "patch_ihdr",
    "BoundedReadError",
]


class BoundedReadError(S3Error):
    """A bounded read could not be planned, validated or assembled."""


class UnsupportedLayout(BoundedReadError):
    """The object uses a layout this module does not know how to bound."""


# --------------------------------------------------------------------------
# Transport
# --------------------------------------------------------------------------


class RangeResponse(Protocol):
    status: int
    headers: Mapping[str, str]
    body: bytes


class RangeTransport(Protocol):
    def request(
        self, method: str, url: str, headers: Mapping[str, str]
    ) -> RangeResponse: ...


@dataclass(frozen=True)
class SimpleResponse:
    status: int
    headers: dict[str, str]
    body: bytes


class UrllibRangeTransport:
    """Live transport. Constructed only when a real read is intended."""

    def __init__(self, timeout: float = 120.0) -> None:
        self.timeout = timeout

    def request(self, method: str, url: str, headers: Mapping[str, str]) -> SimpleResponse:
        import http.client
        import urllib.error
        import urllib.request

        request = urllib.request.Request(url, headers=dict(headers), method=method)
        try:
            raw = urllib.request.urlopen(request, timeout=self.timeout)
        except urllib.error.HTTPError as exc:
            body = b""
            try:
                body = exc.read()[:4096]
            except Exception:  # noqa: BLE001 - provider error body is best effort
                pass
            return SimpleResponse(
                int(exc.code), {k: v for k, v in exc.headers.items()}, body
            )
        if method == "HEAD":
            body = b""
        else:
            try:
                body = raw.read()
            except http.client.IncompleteRead as exc:
                # A truncated stream is surfaced as a short body; the client
                # retries it inside its attempt budget instead of raising here.
                body = exc.partial
        return SimpleResponse(
            int(raw.status), {k: v for k, v in raw.headers.items()}, body
        )


def _header(headers: Mapping[str, str], name: str) -> str | None:
    wanted = name.lower()
    for key, value in headers.items():
        if str(key).lower() == wanted:
            return str(value)
    return None


def _parse_content_range(value: str) -> tuple[int, int, int]:
    parts = value.strip().split()
    if len(parts) != 2 or parts[0] != "bytes":
        raise BoundedReadError("Malformed Content-Range header.")
    start_text, _, total_text = parts[1].partition("/")
    start_text, _, end_text = start_text.partition("-")
    if not (start_text.isdigit() and end_text.isdigit() and total_text.isdigit()):
        raise BoundedReadError("Malformed Content-Range byte positions.")
    return int(start_text), int(end_text), int(total_text)


# --------------------------------------------------------------------------
# Client
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class ObjectInfo:
    """Verified identity of one object at one moment in time."""

    uri: str
    size_bytes: int
    etag: str | None
    last_modified: str | None
    content_type: str | None


class S3ObjectClient:
    """Signed, budgeted, validated range reads against one object at a time."""

    def __init__(
        self,
        credentials: S3Credentials,
        transport: RangeTransport,
        *,
        signer: SigV4Signer | None = None,
        budget: TransferBudget | None = None,
        retry: RetryPolicy | None = None,
        chunk_bytes: int = 1 << 18,
    ) -> None:
        if type(chunk_bytes) is not int or chunk_bytes < 1:
            raise BoundedReadError("chunk_bytes must be a positive integer.")
        self.credentials = credentials
        self.transport = transport
        self.signer = signer or SigV4Signer()
        self.budget = budget
        self.retry = retry or RetryPolicy(max_attempts=3)
        # The provider truncates long single streams at random offsets, so no
        # request is ever allowed to grow past this size.
        self.chunk_bytes = chunk_bytes
        self.bytes_read = 0
        self.requests = 0

    # -- accounting -------------------------------------------------------
    @property
    def used_bytes(self) -> int:
        return self.bytes_read

    # -- operations -------------------------------------------------------
    def head(self, uri: str) -> ObjectInfo:
        location = S3Location.from_uri(uri)
        signed = self.signer.sign("HEAD", location, self.credentials)
        self.requests += 1
        response = self.transport.request("HEAD", location.url, signed)
        if response.status != 200:
            raise _status_error(response.status, "HEAD", uri)
        raw_length = _header(response.headers, "content-length")
        if raw_length is None or not raw_length.isdigit():
            raise BoundedReadError(f"HEAD of {uri} returned no usable Content-Length.")
        etag = _header(response.headers, "etag")
        return ObjectInfo(
            uri=uri,
            size_bytes=int(raw_length),
            etag=_normalise_etag(etag) if etag else None,
            last_modified=_header(response.headers, "last-modified"),
            content_type=_header(response.headers, "content-type"),
        )

    def read(
        self,
        uri: str,
        start: int,
        length: int,
        *,
        expected_etag: str | None = None,
        expected_size: int | None = None,
        info: ObjectInfo | None = None,
    ) -> bytes:
        """Fetch exactly ``length`` bytes at ``start`` as validated chunks.

        The provider truncates long single streams at random offsets, so the
        range is requested in ``chunk_bytes`` pieces.  Each piece is
        length-checked on its own and, after a truncated stream, resumes from
        the prefix it already received instead of starting over; only when
        the attempt budget is spent does the read contract break.
        """
        if type(start) is not int or start < 0:
            raise BoundedReadError("A range start must be a non-negative integer.")
        if type(length) is not int or length <= 0:
            raise BoundedReadError("A range length must be a positive integer.")
        location = S3Location.from_uri(uri)
        size = expected_size if expected_size is not None else (
            info.size_bytes if info is not None else None
        )
        if size is not None and start + length > size:
            raise BoundedReadError(
                f"Range {start}+{length} lies outside the {size}-byte object."
            )
        if self.budget is not None and self.budget.remaining_bytes < length:
            raise RangeBudgetExceeded(
                f"Planned {length} bytes exceed the remaining "
                f"{self.budget.remaining_bytes}-byte transfer budget."
            )
        etag = expected_etag or (info.etag if info is not None else None)
        pieces: list[bytes] = []
        offset = start
        remaining = length
        while remaining > 0:
            piece = min(remaining, self.chunk_bytes)
            pieces.append(self._read_chunk(location, uri, size, offset, piece, etag))
            offset += piece
            remaining -= piece
        return b"".join(pieces)

    def _read_chunk(
        self,
        location: S3Location,
        uri: str,
        size: int | None,
        start: int,
        length: int,
        etag: str | None,
    ) -> bytes:
        """Request one chunk, resuming after a truncated stream prefix."""
        first_start, first_length = start, length
        parts: list[bytes] = []
        attempt = 0
        while True:
            attempt += 1
            headers = {"Range": f"bytes={start}-{start + length - 1}"}
            if etag:
                headers["If-Match"] = etag
            signed = self.signer.sign("GET", location, self.credentials, headers=headers)
            self.requests += 1
            response = self.transport.request("GET", location.url, signed)

            if response.status == 412:
                raise S3RequestError(
                    f"The provider rejected If-Match for {uri}; the revision changed."
                )
            if response.status == 200:
                raise BoundedReadRefused(
                    f"The provider ignored the range for {uri} and offered the full body."
                )
            if response.status in (408, 425, 429, 500, 502, 503, 504) and (
                attempt < self.retry.max_attempts
            ):
                continue
            if response.status != 206:
                raise _status_error(response.status, "Range GET", uri)

            content_range = _header(response.headers, "content-range")
            if content_range is None:
                raise BoundedReadError(f"Ranged response for {uri} lacks Content-Range.")
            got_start, got_end, total = _parse_content_range(content_range)
            if size is not None and total != size:
                raise BoundedReadError(
                    f"Content-Range total {total} disagrees with the pinned size {size}."
                )
            if got_start != start or got_end != start + length - 1:
                raise BoundedReadError(
                    f"Provider returned bytes {got_start}-{got_end} for a "
                    f"{start}-{start + length - 1} request on {uri}."
                )
            body = response.body
            if len(body) > length:
                raise BoundedReadError(
                    f"Provider sent {len(body)} bytes for a {length}-byte range on {uri}."
                )
            # Every received byte is accounted for as it arrives, including
            # prefixes of attempts that later resume.
            if body:
                if self.budget is not None:
                    self.budget.consume(len(body))
                self.bytes_read += len(body)
                parts.append(body)
            if len(body) == length:
                return b"".join(parts)
            if attempt >= self.retry.max_attempts:
                raise BoundedReadError(
                    f"Provider sent {sum(len(p) for p in parts)} of {first_length} "
                    f"bytes for the {first_start}-{first_start + first_length - 1} "
                    f"range on {uri}."
                )
            if body:
                # A truncated stream keeps its prefix: ask only for the tail.
                start += len(body)
                length -= len(body)


class BoundedReadRefused(BoundedReadError):
    """A full-object read was refused by design."""


def _status_error(status: int, operation: str, uri: str) -> S3Error:
    if status in (401, 403):
        return S3RequestError(
            f"{operation} on {uri} was refused (HTTP {status}); check S3 entitlement."
        )
    if status == 404:
        return S3RequestError(f"{operation} target object was not found: {uri}")
    if status in (408, 425, 429, 500, 502, 503, 504):
        return S3RequestError(f"{operation} on {uri} returned transient HTTP {status}.")
    return S3RequestError(f"{operation} on {uri} returned HTTP {status}.")


def _normalise_etag(value: str) -> str:
    text = value.strip()
    if text.startswith("W/"):
        text = text[2:]
    return text.strip('"')


# --------------------------------------------------------------------------
# TIFF (Sentinel-1 COG)
# --------------------------------------------------------------------------

_TIFF_SIZES: dict[int, int] = {
    1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 6: 1, 7: 1, 8: 2,
    9: 4, 10: 8, 11: 4, 12: 8, 13: 4, 16: 8, 17: 8,
}

TAG_IMAGE_WIDTH = 256
TAG_IMAGE_LENGTH = 257
TAG_TILE_WIDTH = 322
TAG_TILE_LENGTH = 323
TAG_TILE_OFFSETS = 324
TAG_TILE_BYTECOUNTS = 325
TAG_MODEL_TIEPOINT = 33922
TAG_MODEL_PIXEL_SCALE = 33550
TAG_MODEL_TRANSFORMATION = 34264


@dataclass(frozen=True)
class TiffEntry:
    tag: int
    type: int
    count: int
    payload: bytes  # 4 raw bytes: inline value or a file offset

    @property
    def value_size(self) -> int:
        if self.type not in _TIFF_SIZES:
            raise UnsupportedLayout(f"Unsupported TIFF field type {self.type}.")
        return _TIFF_SIZES[self.type] * self.count

    @property
    def inline(self) -> bool:
        return self.value_size <= 4


@dataclass
class TiffLayout:
    byteorder: str  # '<' or '>'
    ifd_offset: int
    entries: dict[int, TiffEntry]

    @property
    def struct_prefix(self) -> str:
        return self.byteorder

    def entry(self, tag: int) -> TiffEntry:
        try:
            return self.entries[tag]
        except KeyError as exc:
            raise UnsupportedLayout(f"Required TIFF tag {tag} is missing.") from exc

    def unpack(self, fmt: str, data: bytes) -> tuple:
        return struct.unpack(self.byteorder + fmt, data)


def parse_tiff_layout(read: Callable[[int, int], bytes]) -> TiffLayout:
    """Parse the primary IFD from a ranged reader over a TIFF/COG object."""
    head = read(0, 8)
    if len(head) < 8:
        raise BoundedReadError("TIFF header is truncated.")
    byteorder = head[:2].decode("ascii", "replace")
    if byteorder not in ("<", ">") and head[:2] not in (b"II", b"MM"):
        raise UnsupportedLayout("Not a TIFF byte order marker.")
    order = "<" if head[:2] == b"II" else ">"
    magic, ifd_offset = struct.unpack(order + "HI", head[2:8])
    if magic != 42:
        raise UnsupportedLayout(f"Unexpected TIFF magic {magic}.")

    count_bytes = read(ifd_offset, 2)
    if len(count_bytes) != 2:
        raise BoundedReadError("TIFF IFD count is truncated.")
    count = struct.unpack(order + "H", count_bytes)[0]
    raw = read(ifd_offset + 2, count * 12)
    if len(raw) != count * 12:
        raise BoundedReadError("TIFF IFD entries are truncated.")
    entries: dict[int, TiffEntry] = {}
    for index in range(count):
        chunk = raw[index * 12 : (index + 1) * 12]
        tag, ftype, fcount = struct.unpack(order + "HHI", chunk[:8])
        entries[tag] = TiffEntry(tag=tag, type=ftype, count=fcount, payload=chunk[8:12])
    return TiffLayout(byteorder=order, ifd_offset=ifd_offset, entries=entries)


def read_tiff_layout(
    client: S3ObjectClient, uri: str, *, info: ObjectInfo | None = None
) -> TiffLayout:
    info = info or client.head(uri)
    cache: dict[tuple[int, int], bytes] = {}

    def read(start: int, length: int) -> bytes:
        key = (start, length)
        if key not in cache:
            cache[key] = client.read(
                uri, start, length, expected_etag=info.etag, info=info
            )
        return cache[key]

    return parse_tiff_layout(read)


def read_entry_value(
    read: Callable[[int, int], bytes], layout: TiffLayout, tag: int
) -> bytes:
    entry = layout.entry(tag)
    if entry.inline:
        return entry.payload[: entry.value_size]
    offset = int.from_bytes(entry.payload, "little" if layout.byteorder == "<" else "big")
    data = read(offset, entry.value_size)
    if len(data) != entry.value_size:
        raise BoundedReadError(f"Value of TIFF tag {tag} is truncated.")
    return data


def read_tile_table(
    read: Callable[[int, int], bytes], layout: TiffLayout
) -> tuple[tuple[int, ...], tuple[int, ...]]:
    offsets_raw = read_entry_value(read, layout, TAG_TILE_OFFSETS)
    counts_raw = read_entry_value(read, layout, TAG_TILE_BYTECOUNTS)
    order = layout.byteorder
    offsets = struct.unpack(order + f"{len(offsets_raw) // 4}I", offsets_raw)
    counts = struct.unpack(order + f"{len(counts_raw) // 4}I", counts_raw)
    if len(offsets) != len(counts):
        raise BoundedReadError("Tile offset and byte-count tables differ in length.")
    if not offsets:
        raise UnsupportedLayout("The object has no tiles.")
    return offsets, counts


@dataclass(frozen=True)
class TiffBlock:
    """A rectangle of tiles covering the AOI, in tile coordinates."""

    col0: int
    row0: int
    cols: int
    rows: int

    @property
    def tile_count(self) -> int:
        return self.cols * self.rows

    def local_index(self, col: int, row: int) -> int:
        if not (self.col0 <= col < self.col0 + self.cols):
            raise ValueError("Column outside the block.")
        if not (self.row0 <= row < self.row0 + self.rows):
            raise ValueError("Row outside the block.")
        return (row - self.row0) * self.cols + (col - self.col0)


def build_tiff_subset(
    layout: TiffLayout,
    *,
    block: TiffBlock,
    tile_w: int,
    tile_h: int,
    values: Mapping[int, bytes],
    tile_data: Mapping[int, bytes],
) -> bytes:
    """Rebuild a small, self-consistent tiled TIFF for one tile block.

    ``values`` supplies the raw bytes of every out-of-line tag (fetched by the
    caller); ``tile_data`` maps the block-local tile index to its bytes. The
    image dimensions are reduced to the block and the tiepoints are shifted so
    the georeferencing still describes the same ground area.
    """
    if len(tile_data) != block.tile_count:
        raise BoundedReadError(
            f"Expected {block.tile_count} tiles, got {len(tile_data)}."
        )
    order = layout.byteorder
    entries = dict(layout.entries)

    # Dimensions become the block size.
    entries[TAG_IMAGE_WIDTH] = TiffEntry(
        TAG_IMAGE_WIDTH, 3, 1, struct.pack(order + "I", block.cols * tile_w)
    )
    entries[TAG_IMAGE_LENGTH] = TiffEntry(
        TAG_IMAGE_LENGTH, 3, 1, struct.pack(order + "I", block.rows * tile_h)
    )

    # Shift tiepoints from full-image pixel space into block pixel space.
    if TAG_MODEL_TIEPOINT in entries:
        raw = values[TAG_MODEL_TIEPOINT]
        if len(raw) % 48:
            raise BoundedReadError("ModelTiepoint is not a multiple of 6 doubles.")
        points = list(struct.unpack(order + f"{len(raw) // 8}d", raw))
        for index in range(0, len(points), 6):
            points[index] -= block.col0 * tile_w
            points[index + 1] -= block.row0 * tile_h
        entries[TAG_MODEL_TIEPOINT] = TiffEntry(
            TAG_MODEL_TIEPOINT, 12, len(points), b"\x00" * 4
        )
        values = dict(values)
        values[TAG_MODEL_TIEPOINT] = struct.pack(order + f"{len(points)}d", *points)

    if TAG_MODEL_TRANSFORMATION in entries:
        raise UnsupportedLayout(
            "ModelTransformation georeferencing is not supported by the subset writer."
        )

    ordered_tags = sorted(entries)

    # Fetch and validate every out-of-line value the subset must carry.
    payloads: dict[int, bytes] = {}
    for tag in ordered_tags:
        entry = entries[tag]
        if tag in (TAG_TILE_OFFSETS, TAG_TILE_BYTECOUNTS) or entry.inline:
            continue
        blob = values.get(tag)
        if blob is None:
            raise BoundedReadError(f"Missing fetched value for TIFF tag {tag}.")
        if len(blob) != entry.value_size:
            raise BoundedReadError(
                f"TIFF tag {tag} value is {len(blob)} bytes, expected {entry.value_size}."
            )
        payloads[tag] = blob

    # Layout: header | IFD | out-of-line values | tile tables | tile data.
    ifd_size = 2 + 12 * len(ordered_tags) + 4
    table_bytes = 4 * block.tile_count

    # First pass: where each out-of-line value lands.
    value_cursor = 8 + ifd_size
    entry_payloads: dict[int, bytes] = {}
    for tag in ordered_tags:
        entry = entries[tag]
        if tag in (TAG_TILE_OFFSETS, TAG_TILE_BYTECOUNTS):
            continue
        if entry.inline:
            entry_payloads[tag] = entry.payload
            continue
        if value_cursor % 2:
            value_cursor += 1
        entry_payloads[tag] = struct.pack(order + "I", value_cursor)
        value_cursor += len(payloads[tag])
    if value_cursor % 2:
        value_cursor += 1
    offsets_array_at = value_cursor
    counts_array_at = offsets_array_at + table_bytes
    data_at = counts_array_at + table_bytes

    tile_blobs: list[bytes] = []
    offsets_out: list[int] = []
    counts_out: list[int] = []
    position = data_at
    for index in range(block.tile_count):
        blob = tile_data[index]
        offsets_out.append(position)
        counts_out.append(len(blob))
        tile_blobs.append(blob)
        position += len(blob)

    # Serialise the IFD.
    out = bytearray()
    out += struct.pack(order + "2sHI", b"II" if order == "<" else b"MM", 42, 8)
    out += struct.pack(order + "H", len(ordered_tags))
    for tag in ordered_tags:
        if tag in (TAG_TILE_OFFSETS, TAG_TILE_BYTECOUNTS):
            continue
        entry = entries[tag]
        payload = entry_payloads[tag]
        out += struct.pack(order + "HHI", tag, entry.type, entry.count) + payload
    out += struct.pack(
        order + "HHI", TAG_TILE_OFFSETS, 4, block.tile_count
    ) + struct.pack(order + "I", offsets_array_at)
    out += struct.pack(
        order + "HHI", TAG_TILE_BYTECOUNTS, 4, block.tile_count
    ) + struct.pack(order + "I", counts_array_at)
    out += struct.pack(order + "I", 0)  # next IFD

    # Out-of-line values.
    for tag in ordered_tags:
        if tag in (TAG_TILE_OFFSETS, TAG_TILE_BYTECOUNTS):
            continue
        entry = entries[tag]
        if entry.inline:
            continue
        blob = payloads[tag]
        if len(out) % 2:
            out += b"\x00"
        expected = int.from_bytes(
            entry_payloads[tag], "little" if order == "<" else "big"
        )
        if len(out) != expected:
            raise BoundedReadError(f"Internal offset mismatch for TIFF tag {tag}.")
        out += blob

    if len(out) % 2:
        out += b"\x00"
    if len(out) != offsets_array_at:
        raise BoundedReadError("Internal offset mismatch before the tile tables.")
    out += struct.pack(order + f"{block.tile_count}I", *offsets_out)
    out += struct.pack(order + f"{block.tile_count}I", *counts_out)
    if len(out) != data_at:
        raise BoundedReadError("Internal offset mismatch before the tile data.")
    for blob in tile_blobs:
        out += blob
    return bytes(out)


# --------------------------------------------------------------------------
# JPEG 2000 (Sentinel-2 bands)
# --------------------------------------------------------------------------

_JP2_SOC = b"\xff\x4f"
_JP2_SOT = b"\xff\x90"
_JP2_SOD = b"\xff\x93"
_JP2_EOC = b"\xff\xd9"


@dataclass(frozen=True)
class Jp2Box:
    box_type: str
    start: int
    length: int  # total box length including headers; 0 = streamed to EOF
    header_size: int


@dataclass(frozen=True)
class Jp2TilePart:
    isot: int
    start: int
    length: int  # Psot; 0 when the codestream does not declare it


@dataclass
class Jp2Layout:
    boxes: tuple[Jp2Box, ...]
    codestream_start: int
    main_header_end: int  # absolute offset of the first SOT marker
    tile_parts: tuple[Jp2TilePart, ...]
    siz: dict[str, int]

    @property
    def jp2c_box(self) -> Jp2Box:
        for box in self.boxes:
            if box.box_type == "jp2c":
                return box
        raise BoundedReadError("The JP2 has no codestream box.")


def _parse_boxes(head: bytes, limit: int | None = None) -> tuple[Jp2Box, ...]:
    boxes: list[Jp2Box] = []
    offset = 0
    while offset + 8 <= len(head):
        length = struct.unpack(">I", head[offset : offset + 4])[0]
        box_type = head[offset + 4 : offset + 8].decode("latin1")
        header_size = 8
        if length == 1:
            if offset + 16 > len(head):
                break
            length = struct.unpack(">Q", head[offset + 8 : offset + 16])[0]
            header_size = 16
        elif length == 0:
            length = 0  # extends to end of file
        if length and length < header_size:
            raise BoundedReadError(f"JP2 box {box_type!r} has an impossible length.")
        boxes.append(Jp2Box(box_type, offset, length, header_size))
        if length == 0:
            break
        offset += length
        if limit is not None and offset >= limit:
            break
    return tuple(boxes)


def read_jp2_layout(
    client: S3ObjectClient, uri: str, *, info: ObjectInfo | None = None, probe: int = 8192
) -> Jp2Layout:
    """Walk a JP2 box table and the codestream tile-part chain with small reads."""
    info = info or client.head(uri)

    def read(start: int, length: int) -> bytes:
        return client.read(uri, start, length, expected_etag=info.etag, info=info)

    head = read(0, min(probe, info.size_bytes))
    boxes = _parse_boxes(head)
    jp2c = next((box for box in boxes if box.box_type == "jp2c"), None)
    if jp2c is None:
        raise BoundedReadError("The object has no jp2c codestream box.")
    codestream_start = jp2c.start + jp2c.header_size

    # Main header: SOC + segments until the first SOT.
    window = read(codestream_start, min(4096, info.size_bytes - codestream_start))
    if window[:2] != _JP2_SOC:
        raise BoundedReadError("Codestream does not start with SOC.")
    position = 2
    siz: dict[str, int] | None = None
    first_sot: int | None = None
    while position + 4 <= len(window):
        if window[position] != 0xFF:
            raise BoundedReadError("Malformed codestream marker in the main header.")
        marker = window[position + 1]
        if marker == 0x90:  # SOT
            first_sot = codestream_start + position
            break
        length = struct.unpack(">H", window[position + 2 : position + 4])[0]
        if marker == 0x51:  # SIZ
            siz = _parse_siz(window[position : position + 2 + length])
        position += 2 + length
    if first_sot is None or siz is None:
        raise BoundedReadError("Main header is truncated before SOT/SIZ.")

    # Tile-part chain: each SOT declares Psot, the total length of the part.
    # The chain ends at EOC; no separate tail probe is needed because the next
    # iteration reads at most the remaining object bytes.
    parts: list[Jp2TilePart] = []
    cursor = first_sot
    while cursor < info.size_bytes and len(parts) < 8192:
        want = min(10, info.size_bytes - cursor)
        raw = read(cursor, want)
        if raw[:2] == _JP2_EOC:
            break
        if raw[:2] != _JP2_SOT:
            raise BoundedReadError(f"Expected SOT at offset {cursor}, got {raw[:2].hex()}.")
        if want < 10:
            raise BoundedReadError(f"Truncated SOT segment at offset {cursor}.")
        isot, psot = struct.unpack(">HI", raw[4:10])
        parts.append(Jp2TilePart(isot=isot, start=cursor, length=psot))
        if psot == 0:
            raise UnsupportedLayout(
                "Tile-parts without a declared Psot are not supported."
            )
        cursor += psot
    if not parts:
        raise BoundedReadError("No tile-parts found in the codestream.")
    return Jp2Layout(
        boxes=boxes,
        codestream_start=codestream_start,
        main_header_end=first_sot,
        tile_parts=tuple(parts),
        siz=siz,
    )


def _parse_siz(segment: bytes) -> dict[str, int]:
    if len(segment) < 38 or segment[:2] != b"\xff\x51":
        raise BoundedReadError("SIZ segment is truncated.")
    xsiz, ysiz, xosiz, yosiz, xtsiz, ytsiz, xtosiz, ytosiz = struct.unpack(
        ">8I", segment[6:38]
    )
    csiz = struct.unpack(">H", segment[38:40])[0] if len(segment) >= 40 else 0
    return {
        "xsiz": xsiz,
        "ysiz": ysiz,
        "xosiz": xosiz,
        "yosiz": yosiz,
        "xtsiz": xtsiz,
        "ytsiz": ytsiz,
        "xtosiz": xtosiz,
        "ytosiz": ytosiz,
        "csiz": csiz,
    }


@dataclass(frozen=True)
class Jp2Block:
    """A rectangle of JPEG 2000 tiles covering the AOI, in tile coordinates."""

    col0: int
    row0: int
    cols: int
    rows: int

    @property
    def tile_count(self) -> int:
        return self.cols * self.rows

    def isot_list(self, grid_cols: int) -> tuple[int, ...]:
        """Original tile indices (row-major over the full grid) in the block."""
        return tuple(
            (self.row0 + row) * grid_cols + (self.col0 + col)
            for row in range(self.rows)
            for col in range(self.cols)
        )


def build_jp2_subset(
    layout: Jp2Layout,
    *,
    block: Jp2Block,
    head_boxes: bytes,
    tile_parts: Mapping[int, list[bytes]],
) -> bytes:
    """Assemble a small JP2 containing only the tiles of ``block``.

    ``head_boxes`` is the original byte range covering every box before
    ``jp2c`` (with the ``jp2h``/``ihdr`` dimensions patched by the caller via
    :func:`patch_ihdr`); ``tile_parts`` maps each original tile index to its
    fetched tile-part bytes in codestream order.
    """
    siz = layout.siz
    grid_cols = max(1, (siz["xsiz"] - siz["xtosiz"] + siz["xtsiz"] - 1) // siz["xtsiz"])
    wanted = block.isot_list(grid_cols)
    missing = [isot for isot in wanted if isot not in tile_parts]
    if missing:
        raise BoundedReadError(f"Fetched tile-parts are missing for tiles {missing}.")

    # Rebuild the main header with a SIZ that describes only this block.
    original_main = _slice_main_header(layout, head_boxes)
    head_boxes = patch_ihdr(
        head_boxes,
        layout,
        width=(block.col0 + block.cols) * layout.siz["xtsiz"]
        - block.col0 * layout.siz["xtsiz"],
        height=(block.row0 + block.rows) * layout.siz["ytsiz"]
        - block.row0 * layout.siz["ytsiz"],
    )
    # GDAL georeferences from the asoc GML and ignores SIZ XOsiz/YOsiz, so the
    # grid description has to move with the block or the subset would register
    # at the scene corner.
    head_boxes = patch_asoc(head_boxes, layout, block=block)
    patched_main = _patch_siz(
        original_main,
        xosiz=block.col0 * siz["xtsiz"],
        yosiz=block.row0 * siz["ytsiz"],
        xsiz=(block.col0 + block.cols) * siz["xtsiz"],
        ysiz=(block.row0 + block.rows) * siz["ytsiz"],
        xtosiz=block.col0 * siz["xtsiz"],
        ytosiz=block.row0 * siz["ytsiz"],
    )

    out = bytearray(patched_main)
    order = {isot: index for index, isot in enumerate(wanted)}
    for isot in wanted:
        for part in tile_parts[isot]:
            rebuilt = _rebuild_tile_part(part, order[isot])
            out += rebuilt
    out += _JP2_EOC

    boxes = bytearray()
    # Walk the patched head: patch_asoc may have shifted box offsets.
    for box in _parse_boxes(head_boxes):
        if box.box_type == "jp2c":
            break
        boxes += head_boxes[box.start : box.start + (box.length or 0)]
    # Recompute the jp2c length so the box table stays consistent.
    boxes += struct.pack(">I", 8 + len(out)) + b"jp2c" + out
    return bytes(boxes)


def _slice_main_header(layout: Jp2Layout, head_boxes: bytes) -> bytes:
    start = layout.codestream_start
    end = layout.main_header_end
    if end <= start:
        raise BoundedReadError("Empty JPEG 2000 main header.")
    return head_boxes[start:end]


def _strip_marker(segment: bytes, marker: int) -> bytes:
    """Remove every ``FFxx`` segment with ``marker`` from a marker sequence."""
    out = bytearray()
    position = 0
    while position + 2 <= len(segment):
        if segment[position] != 0xFF:
            break
        code = segment[position + 1]
        if code in (0x4F, 0x93, 0xD9):
            break
        length = struct.unpack(">H", segment[position + 2 : position + 4])[0]
        if code != marker:
            out += segment[position : position + 2 + length]
        position += 2 + length
    return bytes(out)


def _patch_siz(
    main: bytes,
    *,
    xosiz: int,
    yosiz: int,
    xsiz: int,
    ysiz: int,
    xtosiz: int,
    ytosiz: int,
) -> bytes:
    """Rewrite SIZ geometry and drop stale length tables (TLM/PLM/PPM)."""
    out = bytearray(main[:2])  # SOC
    position = 2
    while position + 4 <= len(main):
        marker = main[position + 1]
        length = struct.unpack(">H", main[position + 2 : position + 4])[0]
        segment = main[position : position + 2 + length]
        if marker in (0x55, 0x57, 0x60):  # TLM, PLM, PPM: stale after subsetting
            position += 2 + length
            continue
        if marker == 0x51:  # SIZ
            patched = bytearray(segment)
            struct.pack_into(">I", patched, 6, xsiz)
            struct.pack_into(">I", patched, 10, ysiz)
            struct.pack_into(">I", patched, 14, xosiz)
            struct.pack_into(">I", patched, 18, yosiz)
            struct.pack_into(">I", patched, 30, xtosiz)
            struct.pack_into(">I", patched, 34, ytosiz)
            segment = bytes(patched)
        out += segment
        position += 2 + length
    if position != len(main):
        raise BoundedReadError("Internal error while patching the JPEG 2000 main header.")
    return bytes(out)


def _rebuild_tile_part(part: bytes, new_isot: int) -> bytes:
    """Copy one tile-part, reindex its tile and drop stale PLT markers.

    A spec-compliant SOT segment is 12 bytes: marker (2) + Lsot (2) +
    Isot (2) + Psot (4) + TPsot (1) + TNsot (1).
    """
    if part[:2] != _JP2_SOT:
        raise BoundedReadError("Tile-part does not start with SOT.")
    lsot = struct.unpack(">H", part[2:4])[0]
    if lsot != 10:
        raise BoundedReadError(f"Unexpected Lsot {lsot}; expected 10.")
    position = 12  # full SOT segment
    header = bytearray(part[:12])
    struct.pack_into(">H", header, 4, new_isot)
    found_sod = False
    while position + 2 <= len(part):
        if part[position] != 0xFF:
            raise BoundedReadError("Malformed tile-part header.")
        code = part[position + 1]
        if code == 0x93:  # SOD
            position += 2
            found_sod = True
            break
        if position + 4 > len(part):
            raise BoundedReadError("Truncated tile-part header segment.")
        length = struct.unpack(">H", part[position + 2 : position + 4])[0]
        if code != 0x58:  # drop PLT
            header += part[position : position + 2 + length]
        position += 2 + length
    if not found_sod:
        raise BoundedReadError("Tile-part has no SOD marker.")
    body = part[position:]
    # SOD ends the tile-part header: it must be re-emitted before the packet
    # body, otherwise the decoder parses packet bytes as marker segments.
    rebuilt = bytes(header) + _JP2_SOD + body
    mutable = bytearray(rebuilt)
    struct.pack_into(">I", mutable, 6, len(rebuilt))  # Psot covers the rebuilt part
    return bytes(mutable)


def patch_ihdr(head_boxes: bytes, layout: Jp2Layout, *, width: int, height: int) -> bytes:
    """Return ``head_boxes`` with the ``ihdr`` dimensions rewritten."""
    jp2h = next((box for box in layout.boxes if box.box_type == "jp2h"), None)
    if jp2h is None:
        raise BoundedReadError("The JP2 has no jp2h header box.")
    data = bytearray(head_boxes[: jp2h.start + jp2h.length])
    # ihdr is the first box inside jp2h.
    inner = jp2h.start + jp2h.header_size
    if data[inner + 4 : inner + 8] != b"ihdr":
        # Search for ihdr inside jp2h.
        found = bytes(data).find(b"ihdr", jp2h.start, jp2h.start + jp2h.length)
        if found < 0:
            raise BoundedReadError("jp2h contains no ihdr box.")
        inner = found - 4
    struct.pack_into(">I", data, inner + 8, height)
    struct.pack_into(">I", data, inner + 12, width)
    return bytes(data) + head_boxes[jp2h.start + jp2h.length :]


def _rebuild_box(box_type: bytes, payload: bytes, header_size: int) -> bytes:
    """Re-encode a box with the same header style as the original."""
    if header_size == 16:
        return (
            struct.pack(">I", 1)
            + box_type
            + struct.pack(">Q", 16 + len(payload))
            + payload
        )
    if header_size == 8:
        return struct.pack(">I", 8 + len(payload)) + box_type + payload
    raise BoundedReadError(f"Unsupported JP2 box header size {header_size}.")


def _format_grid_number(value: float) -> str:
    if value == int(value):
        return str(int(value))
    return repr(value)


def _patch_rectified_grid(xml: bytes, *, block: Jp2Block, siz: Mapping[str, int]) -> bytes:
    """Shift a GML rectified grid so it describes ``block`` instead of the scene."""
    text = xml.decode("utf-8")
    m_pos = re.search(r"(<gml:pos>)([^<]+)(</gml:pos>)", text)
    m_low = re.search(r"(<gml:low>)([^<]+)(</gml:low>)", text)
    m_high = re.search(r"(<gml:high>)([^<]+)(</gml:high>)", text)
    offsets = re.findall(r"<gml:offsetVector[^>]*>([^<]+)</gml:offsetVector>", text)
    if not (m_pos and m_low and m_high and len(offsets) >= 2):
        raise BoundedReadError("The asoc box does not describe a rectified grid.")
    steps = [[float(v) for v in item.split()] for item in offsets[:2]]
    if len(steps[0]) < 2 or len(steps[1]) < 2:
        raise BoundedReadError("The asoc offsetVectors are malformed.")
    (sx, sy), (rx, ry) = steps[0][:2], steps[1][:2]
    if abs(sy) > 1e-9 or abs(rx) > 1e-9 or sx == 0.0 or ry == 0.0:
        raise BoundedReadError("The asoc grid is rotated; refusing to shift it.")
    low = [int(v) for v in m_low.group(2).split()]
    origin = [float(v) for v in m_pos.group(2).split()]
    if len(low) != 2 or len(origin) != 2:
        raise BoundedReadError("The asoc grid is not two-dimensional.")
    # The subset holds only this block of tiles: move the grid origin onto the
    # block's first pixel and shrink the envelope to the subset dimensions.
    width = block.cols * siz["xtsiz"]
    height = block.rows * siz["ytsiz"]
    shifted = [
        origin[0] + block.col0 * siz["xtsiz"] * sx,
        origin[1] + block.row0 * siz["ytsiz"] * ry,
    ]
    high = [low[0] + width - 1, low[1] + height - 1]
    text = re.sub(
        r"(<gml:pos>)[^<]+(</gml:pos>)",
        lambda m: m.group(1)
        + " ".join(_format_grid_number(v) for v in shifted)
        + m.group(2),
        text,
        count=1,
    )
    text = re.sub(
        r"(<gml:high>)[^<]+(</gml:high>)",
        lambda m: m.group(1) + " ".join(str(v) for v in high) + m.group(2),
        text,
        count=1,
    )
    # The grid function starts at the envelope's last row; keep that mapping.
    text = re.sub(
        r"(<gml:startPoint>)[^<]+(</gml:startPoint>)",
        lambda m: m.group(1) + f"{low[0]} {high[1]}" + m.group(2),
        text,
        count=1,
    )
    return text.encode("utf-8")


def _patch_gml_boxes(
    payload: bytes, *, block: Jp2Block, siz: Mapping[str, int]
) -> tuple[bytes, bool]:
    """Patch the GML inside an ``asoc`` payload; return ``(bytes, found)``.

    Producers embed the XML either directly as the box payload or nested
    inside ``lbl``/``asoc``/``xml`` sub-boxes (Sentinel-2 uses the nested
    form with a 16-byte extended header on the outer box).
    """
    stripped = payload.lstrip()
    if stripped.startswith((b"<?xml", b"<", b"\xef\xbb\xbf")):
        return _patch_rectified_grid(payload, block=block, siz=siz), True
    out = bytearray()
    found = False
    for box in _parse_boxes(payload):
        chunk = payload[box.start : box.start + (box.length or 0)]
        if box.box_type == "xml ":
            xml = payload[box.start + box.header_size : box.start + box.length]
            out += _rebuild_box(
                b"xml ", _patch_rectified_grid(xml, block=block, siz=siz), box.header_size
            )
            found = True
        elif box.box_type == "asoc":
            inner = payload[box.start + box.header_size : box.start + box.length]
            patched, inner_found = _patch_gml_boxes(inner, block=block, siz=siz)
            out += _rebuild_box(box.box_type.encode("latin1"), patched, box.header_size)
            found = found or inner_found
        else:
            out += chunk
    return bytes(out), found


def patch_asoc(head_boxes: bytes, layout: Jp2Layout, *, block: Jp2Block) -> bytes:
    """Shift the ``asoc`` GML rectified grid onto the subset block.

    Sentinel-2 JP2 georeferencing is read from the ``asoc`` GML box, and GDAL
    ignores the SIZ ``XOsiz``/``YOsiz`` offsets.  Leaving the box untouched
    would therefore place the subset at the scene corner instead of the block
    corner - a silent 10 km-scale misregistration for any consumer of
    ``ds.transform``.  Returns ``head_boxes`` unchanged when the file carries
    no ``asoc`` box.
    """
    asoc = next((box for box in layout.boxes if box.box_type == "asoc"), None)
    if asoc is None:
        return head_boxes
    payload = head_boxes[asoc.start + asoc.header_size : asoc.start + asoc.length]
    patched, found = _patch_gml_boxes(payload, block=block, siz=layout.siz)
    if not found:
        raise BoundedReadError("The asoc box contains no GML xml payload.")
    box_bytes = _rebuild_box(b"asoc", patched, asoc.header_size)
    return (
        head_boxes[: asoc.start]
        + box_bytes
        + head_boxes[asoc.start + asoc.length :]
    )
