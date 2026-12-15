"""Offline tests for bounded COG/JP2 range reads and subset assembly.

Every network call goes through an in-memory transport that serves synthetic
Sentinel-1-style COGs and Sentinel-2-style JP2 files, so no socket is opened.
"""

from __future__ import annotations

import re
import struct
import tempfile
import unittest
from pathlib import Path

from pilot.acquisition.bounded import (
    BoundedReadError,
    BoundedReadRefused,
    Jp2Block,
    S3ObjectClient,
    SimpleResponse,
    TiffBlock,
    UrllibRangeTransport,
    _parse_boxes,
    build_jp2_subset,
    build_tiff_subset,
    patch_ihdr,
    read_jp2_layout,
    read_tiff_layout,
    read_tile_table,
)
from pilot.acquisition.s3 import (
    RangeBudgetExceeded,
    S3Credentials,
    S3RequestError,
    TransferBudget,
)

URI = "s3://eodata/Sentinel-1/SAR/IW_GRDH_1S-COG/2018/02/12/DEMO.SAFE/measurement/demo.tiff"
JP2_URI = "s3://eodata/Sentinel-2/MSI/L2A_N0500/2018/01/25/DEMO.SAFE/IMG_DATA/R10m/demo_B02_10m.jp2"
CREDS = S3Credentials(access_key="AKIADEMOTESTKEY01", secret_key="x" * 40)

rasterio = None
try:  # optional: the subset round-trip test needs a real raster decoder
    import rasterio as _rasterio

    rasterio = _rasterio
except ImportError:  # pragma: no cover - environment without the GIS stack
    pass


# --------------------------------------------------------------------------
# Fake transport
# --------------------------------------------------------------------------


class FakeTransport:
    """Serves one in-memory object with HEAD and validated ranged GET."""

    def __init__(self, payload: bytes, *, etag: str = "abc123", honour_range: bool = True):
        self.payload = payload
        self.etag = etag
        self.honour_range = honour_range
        self.calls: list[tuple[str, dict]] = []

    def request(self, method, url, headers):
        # SigV4 output uses lower-case header names; normalise for lookups.
        headers = {str(k).lower(): v for k, v in headers.items()}
        self.calls.append((method, dict(headers)))
        if method == "HEAD":
            return SimpleResponse(
                200,
                {
                    "Content-Length": str(len(self.payload)),
                    "ETag": f'"{self.etag}"',
                    "Content-Type": "image/tiff",
                    "Last-Modified": "Mon, 28 Apr 2025 19:21:02 GMT",
                },
                b"",
            )
        if not self.honour_range:
            return SimpleResponse(
                200, {"Content-Length": str(len(self.payload))}, self.payload
            )
        spec = headers.get("range", "").replace("bytes=", "")
        start_text, _, end_text = spec.partition("-")
        start, end = int(start_text), int(end_text)
        if_match = headers.get("if-match")
        if if_match is not None and if_match != self.etag:
            return SimpleResponse(412, {}, b"")
        chunk = self.payload[start : end + 1]
        return SimpleResponse(
            206,
            {
                "Content-Range": f"bytes {start}-{end}/{len(self.payload)}",
                "Content-Length": str(len(chunk)),
            },
            chunk,
        )


class TruncatingTransport(FakeTransport):
    """Cuts the first ``cuts`` ranged bodies short, as the live provider did.

    The Content-Range header still advertises the full requested range while
    the body stops early - exactly the failure observed on CDSE.
    """

    def __init__(self, payload: bytes, *, cuts: int, cut_at: int, **kwargs):
        super().__init__(payload, **kwargs)
        self.cuts = cuts
        self.cut_at = cut_at

    def request(self, method, url, headers):
        response = super().request(method, url, headers)
        if method != "GET" or self.cuts <= 0 or response.status != 206:
            return response
        self.cuts -= 1
        return SimpleResponse(
            206, dict(response.headers), response.body[: self.cut_at]
        )


# --------------------------------------------------------------------------
# Synthetic tiled TIFF (Sentinel-1 COG shape)
# --------------------------------------------------------------------------


def make_tiled_tiff(
    width: int = 3000,
    height: int = 2000,
    tile_w: int = 1024,
    tile_h: int = 1024,
    *,
    scale=(10.0, 10.0, 0.0),
    tiepoint=(0.0, 0.0, 0.0, 500000.0, 600000.0, 0.0),
    tiepoints: list[tuple[float, ...]] | None = None,
    description: str = "synthetic demo COG",
) -> tuple[bytes, dict[tuple[int, int], bytes]]:
    """Build an uncompressed, little-endian, tiled 16-bit TIFF.

    ``tiepoints`` overrides ``tiepoint`` and writes a full geolocation array
    (the shape Sentinel-1 COGs carry); each entry is an (i, j, k, x, y, z)
    sextuple.
    """
    cols = (width + tile_w - 1) // tile_w
    rows = (height + tile_h - 1) // tile_h
    tiles: dict[tuple[int, int], bytes] = {}
    for row in range(rows):
        for col in range(cols):
            values = [
                ((row * 16 + col) * 100 + index) % 65536
                for index in range(tile_w * tile_h)
            ]
            tiles[(col, row)] = struct.pack(f"<{tile_w * tile_h}H", *values)

    tp_points = (
        [tuple(tiepoint)] if tiepoints is None else [tuple(p) for p in tiepoints]
    )
    if not tp_points or any(len(p) != 6 for p in tp_points):
        raise ValueError("Tiepoints must be non-empty 6-tuples.")

    desc = description.encode("utf-8")
    tags = [
        (256, 3, 1, width),
        (257, 3, 1, height),
        (258, 3, 1, 16),
        (259, 3, 1, 1),
        (270, 2, len(desc), None),  # out-of-line ASCII
        (277, 3, 1, 1),
        (284, 3, 1, 1),
        (322, 3, 1, tile_w),
        (323, 3, 1, tile_h),
        (324, 4, cols * rows, None),
        (325, 4, cols * rows, None),
        (33550, 12, 3, None),  # ModelPixelScale
        (33922, 12, 6 * len(tp_points), None),  # ModelTiepoint array
    ]
    tags.sort()
    ifd_size = 2 + 12 * len(tags) + 4
    cursor = 8 + ifd_size

    def align(n: int) -> int:
        return n + (n % 2)

    payloads: dict[int, bytes] = {}
    offsets: dict[int, int] = {}
    for tag, _ftype, _count, inline in tags:
        if inline is not None or tag in (324, 325):
            continue
        cursor = align(cursor)
        offsets[tag] = cursor
        if tag == 270:
            payloads[tag] = desc
        elif tag == 33550:
            payloads[tag] = struct.pack("<3d", *scale)
        elif tag == 33922:
            payloads[tag] = struct.pack(
                f"<{6 * len(tp_points)}d", *[value for p in tp_points for value in p]
            )
        cursor += len(payloads[tag])

    cursor = align(cursor)
    offsets[324] = cursor
    cursor += 4 * cols * rows
    offsets[325] = cursor
    cursor += 4 * cols * rows
    data_at = cursor

    tile_offsets: list[int] = []
    tile_counts: list[int] = []
    position = data_at
    for row in range(rows):
        for col in range(cols):
            blob = tiles[(col, row)]
            tile_offsets.append(position)
            tile_counts.append(len(blob))
            position += len(blob)

    out = bytearray()
    out += struct.pack("<2sHI", b"II", 42, 8)
    out += struct.pack("<H", len(tags))
    for tag, ftype, count, inline in tags:
        if inline is not None:
            out += struct.pack("<HHI", tag, ftype, count) + struct.pack("<I", inline)
        else:
            out += struct.pack("<HHI", tag, ftype, count) + struct.pack("<I", offsets[tag])
    out += struct.pack("<I", 0)

    for tag, _ftype, _count, inline in tags:
        if inline is not None or tag in (324, 325):
            continue
        if len(out) % 2:
            out += b"\x00"
        if len(out) != offsets[tag]:
            raise AssertionError(f"offset mismatch for {tag}: {len(out)} != {offsets[tag]}")
        out += payloads[tag]
    if len(out) % 2:
        out += b"\x00"
    if len(out) != offsets[324]:
        raise AssertionError("tile table offset mismatch")
    out += struct.pack(f"<{len(tile_offsets)}I", *tile_offsets)
    out += struct.pack(f"<{len(tile_counts)}I", *tile_counts)
    if len(out) != data_at:
        raise AssertionError("tile data offset mismatch")
    for row in range(rows):
        for col in range(cols):
            out += tiles[(col, row)]
    return bytes(out), tiles


# --------------------------------------------------------------------------
# Synthetic JP2 (Sentinel-2 band shape)
# --------------------------------------------------------------------------


def make_jp2(
    width: int = 4096,
    height: int = 4096,
    tile: int = 1024,
    *,
    with_plt: bool = True,
    with_asoc: bool = False,
) -> tuple[bytes, dict[int, list[bytes]]]:
    """Build a JP2 with a valid box table and one self-contained part per tile.

    ``with_asoc`` adds the nested ``lbl``/``asoc``/``xml`` GML box in the
    shape Sentinel-2 uses (16-byte extended header on the outer box).
    """
    cols = (width + tile - 1) // tile
    rows = (height + tile - 1) // tile

    def box(box_type: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", 8 + len(payload)) + box_type + payload

    ihdr = struct.pack(">IIHBBBB", height, width, 1, 15, 7, 0, 0)
    jp2h = box(b"jp2h", box(b"ihdr", ihdr) + box(b"colr", bytes([1, 0, 0, 0]) + b"\x00\x00"))
    ftyp = box(b"ftyp", b"jp2 \x00\x00\x00\x00jp2 ")
    jp_box = box(b"jP  ", bytes.fromhex("0d0a870a"))

    asoc_box = b""
    if with_asoc:
        gml = (
            "<?xml version='1.0' encoding='UTF-8' standalone='no'?>\n"
            '<gml:RectifiedGridCoverage dimension="2">'
            '<gml:rectifiedGridDomain><gml:RectifiedGrid dimension="2">'
            "<gml:limits><gml:GridEnvelope>"
            f"<gml:low>1 1</gml:low><gml:high>{width} {height}</gml:high>"
            "</gml:GridEnvelope></gml:limits>"
            '<gml:origin><gml:Point srsName="urn:ogc:def:crs:EPSG::32632">'
            "<gml:pos>500000 1000000</gml:pos></gml:Point></gml:origin>"
            '<gml:offsetVector srsName="urn:ogc:def:crs:EPSG::32632">10 0'
            "</gml:offsetVector>"
            '<gml:offsetVector srsName="urn:ogc:def:crs:EPSG::32632">0 -10'
            "</gml:offsetVector>"
            "</gml:RectifiedGrid></gml:rectifiedGridDomain>"
            "<gml:coverageFunction><gml:GridFunction>"
            '<gml:sequenceRule order="+x-y">Linear</gml:sequenceRule>'
            f"<gml:startPoint>1 {height}</gml:startPoint>"
            "</gml:GridFunction></gml:coverageFunction>"
            "</gml:RectifiedGridCoverage>"
        ).encode("utf-8")

        def sub(box_type: bytes, payload: bytes) -> bytes:
            return struct.pack(">I", 8 + len(payload)) + box_type + payload

        xml_box = sub(b"xml ", gml)
        inner_asoc = sub(b"asoc", sub(b"lbl ", b"gml.root-instance") + xml_box)
        outer_payload = sub(b"lbl ", b"gml.data") + inner_asoc
        # Extended (16-byte) header on the outer box, exactly like Sentinel-2.
        asoc_box = (
            struct.pack(">I", 1)
            + b"asoc"
            + struct.pack(">Q", 16 + len(outer_payload))
            + outer_payload
        )

    siz = bytearray()
    siz += b"\xff\x51"
    siz += struct.pack(">H", 41)  # Lsiz: 2 length bytes + 39 payload bytes
    siz += struct.pack(">H", 0)  # Rsiz
    siz += struct.pack(">8I", width, height, 0, 0, tile, tile, 0, 0)
    siz += struct.pack(">H", 1)  # Csiz
    siz += bytes([7, 0, 0])  # Ssiz, XRsiz, YRsiz
    cod = struct.pack(">HH", 0xFF52, 12) + bytes([0, 1, 0, 0, 0, 0, 0, 0, 0, 0])
    qcd = struct.pack(">HH", 0xFF5C, 4) + bytes([0x20, 0x00])
    com = struct.pack(">HH", 0xFF64, 8) + bytes([0, 0, 1, 2, 3, 4])
    main = b"\xff\x4f" + bytes(siz) + cod + qcd + com

    parts: dict[int, list[bytes]] = {}
    ordered: list[bytes] = []
    for row in range(rows):
        for col in range(cols):
            isot = row * cols + col
            payload = struct.pack(f"<{tile * tile}H", *([isot * 1000] * (tile * tile)))
            sot = struct.pack(">HHHIBB", 0xFF90, 10, isot, 0, 0, 0)  # Psot patched below
            plt = struct.pack(">HH", 0xFF58, 6) + bytes([0, 1, 2, 3]) if with_plt else b""
            body = bytearray(sot + plt + b"\xff\x93" + payload)
            struct.pack_into(">I", body, 6, len(body))
            blob = bytes(body)
            parts[isot] = [blob]
            ordered.append(blob)

    codestream = main + b"".join(ordered) + b"\xff\xd9"
    jp2c = struct.pack(">I", 8 + len(codestream)) + b"jp2c" + codestream
    return jp_box + ftyp + jp2h + asoc_box + jp2c, parts


# --------------------------------------------------------------------------
# Tests
# --------------------------------------------------------------------------


def tile_parts_have_sod(blob: bytes) -> list[bool]:
    """Walk a JP2 codestream and report whether each tile-part carries SOD.

    ``_rebuild_tile_part`` used to drop the Start-of-Data marker, which made
    every real subset undecodable while header-only assertions still passed.
    """
    index = blob.find(b"\xff\x4f")
    if index < 0:
        raise AssertionError("No SOC marker in JP2.")
    cs = blob[index:]
    position = 2
    # Main-header segments run until the first SOT.
    while position + 4 <= len(cs) and not (
        cs[position] == 0xFF and cs[position + 1] == 0x90
    ):
        position += 2 + struct.unpack(">H", cs[position + 2 : position + 4])[0]
    flags: list[bool] = []
    while position + 12 <= len(cs) and cs[position] == 0xFF and cs[position + 1] == 0x90:
        psot = struct.unpack(">I", cs[position + 6 : position + 10])[0]
        end = position + psot if psot else len(cs)
        cursor = position + 12
        sod = False
        while cursor + 4 <= end:
            if cs[cursor] != 0xFF:
                break
            code = cs[cursor + 1]
            if code == 0x93:
                sod = True
                break
            cursor += 2 + struct.unpack(">H", cs[cursor + 2 : cursor + 4])[0]
        flags.append(sod)
        if not psot:
            break
        position = end
    return flags


def gml_xml(blob: bytes) -> str:
    """Pull the GML document out of a JP2 ``asoc`` box (nested or direct)."""
    asoc = next((b for b in _parse_boxes(blob) if b.box_type == "asoc"), None)
    if asoc is None:
        raise AssertionError("JP2 has no asoc box.")
    payload = blob[asoc.start + asoc.header_size : asoc.start + asoc.length]
    stripped = payload.lstrip()
    if stripped.startswith((b"<?xml", b"<")):
        return payload.decode("utf-8")
    for sub in _parse_boxes(payload):
        if sub.box_type != "asoc":
            continue
        inner = payload[sub.start + sub.header_size : sub.start + sub.length]
        for leaf in _parse_boxes(inner):
            if leaf.box_type == "xml ":
                return inner[leaf.start + leaf.header_size : leaf.start + leaf.length].decode(
                    "utf-8"
                )
    raise AssertionError("asoc box has no xml payload.")


class ClientBehaviourTests(unittest.TestCase):
    def test_head_reports_object_identity(self):
        payload, _ = make_tiled_tiff()
        client = S3ObjectClient(CREDS, FakeTransport(payload))
        info = client.head(URI)
        self.assertEqual(info.size_bytes, len(payload))
        self.assertEqual(info.etag, "abc123")
        self.assertEqual(info.content_type, "image/tiff")

    def test_range_read_returns_exact_window_and_counts_bytes(self):
        payload, _ = make_tiled_tiff()
        transport = FakeTransport(payload)
        client = S3ObjectClient(CREDS, transport)
        body = client.read(URI, 10, 32)
        self.assertEqual(body, payload[10:42])
        self.assertEqual(client.bytes_read, 32)
        self.assertEqual(client.requests, 1)
        self.assertEqual(transport.calls[0][1]["range"], "bytes=10-41")

    def test_a_truncated_stream_resumes_from_the_prefix_it_received(self):
        payload, _ = make_tiled_tiff()
        transport = TruncatingTransport(payload, cuts=1, cut_at=400)
        client = S3ObjectClient(CREDS, transport)
        body = client.read(URI, 0, 1000)
        # The 400-byte prefix was kept and only its tail was requested again.
        self.assertEqual(body, payload[:1000])
        self.assertEqual(client.bytes_read, 1000)
        ranges = [call[1]["range"] for call in transport.calls if call[0] == "GET"]
        self.assertEqual(ranges, ["bytes=0-999", "bytes=400-999"])

    def test_long_reads_are_split_into_bounded_chunks(self):
        payload, _ = make_tiled_tiff()
        transport = FakeTransport(payload)
        client = S3ObjectClient(CREDS, transport, chunk_bytes=1000)
        body = client.read(URI, 500, 2500)
        self.assertEqual(body, payload[500:3000])
        self.assertEqual(client.bytes_read, 2500)
        ranges = [call[1]["range"] for call in transport.calls if call[0] == "GET"]
        self.assertEqual(
            ranges,
            ["bytes=500-1499", "bytes=1500-2499", "bytes=2500-2999"],
        )

    def test_a_stream_that_keeps_truncating_breaks_the_read_contract(self):
        payload, _ = make_tiled_tiff()
        transport = TruncatingTransport(payload, cuts=99, cut_at=100)
        client = S3ObjectClient(CREDS, transport)
        with self.assertRaises(BoundedReadError) as caught:
            client.read(URI, 0, 500)
        self.assertIn("300 of 500 bytes", str(caught.exception))
        # Only the bytes actually received were charged to the budget.
        self.assertEqual(client.bytes_read, 300)

    def test_full_body_fallback_is_refused(self):
        payload, _ = make_tiled_tiff()
        client = S3ObjectClient(CREDS, FakeTransport(payload, honour_range=False))
        with self.assertRaises(BoundedReadRefused):
            client.read(URI, 0, 16)

    def test_range_beyond_object_is_refused_before_any_request(self):
        payload, _ = make_tiled_tiff()
        transport = FakeTransport(payload)
        client = S3ObjectClient(CREDS, transport)
        info = client.head(URI)
        with self.assertRaises(BoundedReadError):
            client.read(URI, len(payload) - 4, 16, info=info)
        # Only the identity HEAD ran; no GET was ever issued.
        self.assertEqual([method for method, _ in transport.calls], ["HEAD"])

    def test_budget_stops_a_run_before_the_object_is_drained(self):
        payload, _ = make_tiled_tiff()
        client = S3ObjectClient(CREDS, FakeTransport(payload), budget=TransferBudget(64))
        client.read(URI, 0, 32)
        with self.assertRaises(RangeBudgetExceeded):
            client.read(URI, 32, 64)
        self.assertEqual(client.bytes_read, 32)

    def test_revision_mismatch_is_detected(self):
        payload, _ = make_tiled_tiff()
        client = S3ObjectClient(CREDS, FakeTransport(payload, etag="other"))
        with self.assertRaises(S3RequestError):
            client.read(URI, 0, 8, expected_etag="abc123")

    def test_live_transport_is_not_constructed_by_accident(self):
        transport = UrllibRangeTransport()
        self.assertGreater(transport.timeout, 0)


class CogLayoutTests(unittest.TestCase):
    def test_layout_and_tile_table_from_small_ranges(self):
        payload, _ = make_tiled_tiff()
        transport = FakeTransport(payload)
        client = S3ObjectClient(CREDS, transport)
        layout = read_tiff_layout(client, URI)
        self.assertEqual(layout.entry(322).payload[:4], struct.pack("<I", 1024))

        info = client.head(URI)
        offsets, counts = read_tile_table(
            lambda s, n: client.read(URI, s, n, info=info), layout
        )
        self.assertEqual(len(offsets), 6)  # 3 x 2 tiles
        self.assertEqual(counts[0], 1024 * 1024 * 2)
        self.assertEqual(list(offsets), sorted(offsets))
        # Discovery must stay far below the full object size.
        self.assertLess(client.bytes_read, len(payload))

    def test_subset_reopens_with_matching_pixels_and_georeferencing(self):
        if rasterio is None:  # pragma: no cover - exercised only with the GIS stack
            self.skipTest("rasterio is not installed")
        payload, tiles = make_tiled_tiff(
            width=3000,
            height=2000,
            tile_w=1024,
            tile_h=1024,
            tiepoint=(0.0, 0.0, 0.0, 500000.0, 600000.0, 0.0),
        )
        client = S3ObjectClient(CREDS, FakeTransport(payload))
        layout = read_tiff_layout(client, URI)
        info = client.head(URI)
        values = {}
        for tag in (33550, 33922, 270):
            entry = layout.entry(tag)
            if not entry.inline:
                offset = int.from_bytes(
                    entry.payload, "little" if layout.byteorder == "<" else "big"
                )
                values[tag] = client.read(URI, offset, entry.value_size, info=info)

        offsets, counts = read_tile_table(
            lambda s, n: client.read(URI, s, n, info=info), layout
        )
        block = TiffBlock(col0=1, row0=0, cols=2, rows=2)
        tile_data = {}
        for index in range(block.tile_count):
            col = block.col0 + index % block.cols
            row = block.row0 + index // block.cols
            src = row * 3 + col  # the original grid is 3 columns wide
            tile_data[index] = client.read(URI, offsets[src], counts[src], info=info)

        subset = build_tiff_subset(
            layout, block=block, tile_w=1024, tile_h=1024, values=values, tile_data=tile_data
        )
        # 4 of 6 tiles: 8,388,608 bytes of pixel data plus a small header.
        self.assertLess(len(subset), len(payload))
        self.assertLess(len(subset), 8_500_000)

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "subset.tif"
            path.write_bytes(subset)
            with rasterio.open(path) as dataset:
                self.assertEqual(dataset.width, 2048)
                self.assertEqual(dataset.height, 2048)
                self.assertAlmostEqual(dataset.transform.c, 500000.0 + 1024 * 10, places=6)
                self.assertAlmostEqual(dataset.transform.f, 600000.0, places=6)
                self.assertAlmostEqual(dataset.transform.a, 10.0, places=9)
                window = dataset.read(1)

        original = struct.unpack(f"<{1024 * 1024}H", tiles[(1, 0)])
        self.assertEqual(int(window[0, 0]), original[0])
        self.assertEqual(int(window[1023, 1023]), original[1023 * 1024 + 1023])
        original_20 = struct.unpack(f"<{1024 * 1024}H", tiles[(2, 0)])
        self.assertEqual(int(window[0, 1024]), original_20[0])

    def test_subset_rejects_incomplete_tile_data(self):
        payload, _ = make_tiled_tiff()
        client = S3ObjectClient(CREDS, FakeTransport(payload))
        layout = read_tiff_layout(client, URI)
        with self.assertRaises(BoundedReadError):
            build_tiff_subset(
                layout,
                block=TiffBlock(0, 0, 2, 2),
                tile_w=1024,
                tile_h=1024,
                values={},
                tile_data={0: b"x"},
            )


class Jp2LayoutTests(unittest.TestCase):
    def test_tile_part_walk_is_bounded(self):
        payload, _parts = make_jp2()
        transport = FakeTransport(payload)
        client = S3ObjectClient(CREDS, transport)
        layout = read_jp2_layout(client, JP2_URI)
        self.assertEqual(len(layout.tile_parts), 16)
        self.assertEqual(layout.siz["xtsiz"], 1024)
        self.assertEqual(layout.siz["xsiz"], 4096)
        self.assertLess(client.bytes_read, len(payload) // 4)
        sizes = []
        for method, headers in transport.calls:
            if method == "GET":
                start, end = headers["range"].replace("bytes=", "").split("-")
                sizes.append(int(end) - int(start) + 1)
        self.assertLessEqual(max(sizes), 8192)

    def test_subset_contains_only_requested_tiles_and_valid_geometry(self):
        payload, parts = make_jp2()
        client = S3ObjectClient(CREDS, FakeTransport(payload))
        layout = read_jp2_layout(client, JP2_URI)
        info = client.head(JP2_URI)
        head_boxes = client.read(
            JP2_URI, 0, layout.main_header_end, info=info
        )
        block = Jp2Block(col0=1, row0=1, cols=2, rows=2)
        subset = build_jp2_subset(
            layout,
            block=block,
            head_boxes=head_boxes,
            tile_parts={isot: parts[isot] for isot in block.isot_list(4)},
        )
        self.assertLess(len(subset), len(payload) // 2)

        layout2 = read_jp2_layout(S3ObjectClient(CREDS, FakeTransport(subset)), JP2_URI)
        # Xsiz/Ysiz are absolute grid coordinates: the subset spans 1024..3072.
        self.assertEqual(layout2.siz["xsiz"], 3072)
        self.assertEqual(layout2.siz["ysiz"], 3072)
        self.assertEqual(layout2.siz["xosiz"], 1024)
        self.assertEqual(layout2.siz["yosiz"], 1024)
        self.assertEqual(layout2.siz["xtosiz"], 1024)
        self.assertEqual(layout2.siz["ytosiz"], 1024)
        self.assertEqual([p.isot for p in layout2.tile_parts], [0, 1, 2, 3])
        ihdr_at = subset.find(b"ihdr")
        height, width = struct.unpack(">II", subset[ihdr_at + 4 : ihdr_at + 12])
        self.assertEqual((width, height), (2048, 2048))
        self.assertEqual(
            layout2.jp2c_box.start + layout2.jp2c_box.length, len(subset)
        )

    def test_subset_drops_plt_markers(self):
        payload, parts = make_jp2(with_plt=True)
        client = S3ObjectClient(CREDS, FakeTransport(payload))
        layout = read_jp2_layout(client, JP2_URI)
        info = client.head(JP2_URI)
        head_boxes = client.read(JP2_URI, 0, layout.main_header_end, info=info)
        subset = build_jp2_subset(
            layout,
            block=Jp2Block(0, 0, 1, 1),
            head_boxes=head_boxes,
            tile_parts={0: parts[0]},
        )
        layout2 = read_jp2_layout(S3ObjectClient(CREDS, FakeTransport(subset)), JP2_URI)
        self.assertEqual(len(layout2.tile_parts), 1)
        part = layout2.tile_parts[0]
        blob = subset[part.start : part.start + part.length]
        self.assertEqual(blob[:2], b"\xff\x90")
        self.assertNotIn(b"\xff\x58", blob[:32], "PLT must be stripped")
        self.assertEqual(len(blob), part.length)

    def test_every_rebuilt_tile_part_keeps_its_sod_marker(self):
        payload, parts = make_jp2()
        client = S3ObjectClient(CREDS, FakeTransport(payload))
        layout = read_jp2_layout(client, JP2_URI)
        info = client.head(JP2_URI)
        head_boxes = client.read(JP2_URI, 0, layout.main_header_end, info=info)
        # Sanity: the fixture itself is well formed.
        self.assertTrue(all(tile_parts_have_sod(payload)))
        block = Jp2Block(col0=1, row0=1, cols=2, rows=2)
        subset = build_jp2_subset(
            layout,
            block=block,
            head_boxes=head_boxes,
            tile_parts={isot: parts[isot] for isot in block.isot_list(4)},
        )
        flags = tile_parts_have_sod(subset)
        self.assertEqual(len(flags), block.tile_count)
        self.assertTrue(
            all(flags),
            "every rebuilt tile-part must carry SOD before its packet body",
        )

    def test_subset_shifts_the_gml_grid_onto_the_block(self):
        payload, parts = make_jp2(with_asoc=True)
        client = S3ObjectClient(CREDS, FakeTransport(payload))
        layout = read_jp2_layout(client, JP2_URI)
        info = client.head(JP2_URI)
        head_boxes = client.read(JP2_URI, 0, layout.main_header_end, info=info)
        block = Jp2Block(col0=1, row0=1, cols=2, rows=2)
        subset = build_jp2_subset(
            layout,
            block=block,
            head_boxes=head_boxes,
            tile_parts={isot: parts[isot] for isot in block.isot_list(4)},
        )

        xml = gml_xml(subset)
        # Origin moves by one tile (1024 px * 10 m) east and south.
        pos = re.search(r"<gml:pos>([^<]+)</gml:pos>", xml).group(1)
        self.assertEqual(pos, "510240 989760")
        # Envelope shrinks to the subset dimensions (2 x 2 tiles of 1024 px).
        high = re.search(r"<gml:high>([^<]+)</gml:high>", xml).group(1)
        self.assertEqual(high, "2048 2048")
        start = re.search(r"<gml:startPoint>([^<]+)</gml:startPoint>", xml).group(1)
        self.assertEqual(start, "1 2048")
        # The box table must stay consistent: asoc immediately precedes jp2c.
        boxes = _parse_boxes(subset)
        self.assertEqual(
            [b.box_type for b in boxes], ["jP  ", "ftyp", "jp2h", "asoc", "jp2c"]
        )
        asoc = next(b for b in boxes if b.box_type == "asoc")
        jp2c = next(b for b in boxes if b.box_type == "jp2c")
        self.assertEqual(asoc.start + asoc.length, jp2c.start)
        # And the file still reopens with its codestream intact.
        layout2 = read_jp2_layout(S3ObjectClient(CREDS, FakeTransport(subset)), JP2_URI)
        self.assertEqual(len(layout2.tile_parts), block.tile_count)

    def test_patch_ihdr_updates_dimensions(self):
        payload, _ = make_jp2()
        client = S3ObjectClient(CREDS, FakeTransport(payload))
        layout = read_jp2_layout(client, JP2_URI)
        info = client.head(JP2_URI)
        head_boxes = client.read(JP2_URI, 0, layout.main_header_end, info=info)
        patched = patch_ihdr(head_boxes, layout, width=1024, height=1024)
        at = patched.find(b"ihdr")
        height, width = struct.unpack(">II", patched[at + 4 : at + 12])
        self.assertEqual((width, height), (1024, 1024))


if __name__ == "__main__":
    unittest.main()
