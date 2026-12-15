"""Offline tests for the Task 20 bounded pilot-cell acquisition driver.

No socket is opened and no real credential is needed: every HEAD and ranged
GET is served by an in-memory object store, and the credential file is written
to a temporary directory with obviously fake values that are asserted never to
leak into the manifest.

Two AOIs appear here on purpose:

* the approved OBU AOI, used to prove the Sentinel-2 GML projection and the
  Sentinel-1 tiepoint inversion against real geometry;
* a synthetic 0.004-degree sub-AOI used by the end-to-end case, so the tile
  block is provably smaller than the full object and bounded reads can be
  asserted. It exercises driver mechanics only, never science.
"""

from __future__ import annotations

import json
import math
import struct
import tempfile
import unittest
from pathlib import Path

import numpy as np
from pyproj import Transformer

from pilot.acquisition.bounded import SimpleResponse
from pilot.acquisition.pilot_cell import (
    GeolocationError,
    MetadataTooLarge,
    PinMismatchError,
    PinResolutionError,
    acquire_cell,
    jp2_window,
    load_env_credentials,
    parse_jp2_georef,
    resolve_asset_pins,
    s1_window_from_tiepoints,
)
from pilot.acquisition.resources import (
    ConcurrentJobError,
    SingleJobLock,
    hash_file,
)
from pilot.acquisition.s3 import (
    RangeBudgetExceeded,
    S3Location,
    S3RequestError,
)
from pilot.acquisition.workload import AOI_BOUNDS

try:  # tests run both as ``tests.test_*`` and through discovery
    from tests.test_acquisition_bounded import make_jp2, make_tiled_tiff
except ImportError:  # pragma: no cover - discovery puts tests/ on sys.path
    from test_acquisition_bounded import make_jp2, make_tiled_tiff

CELL_ID = "PILOT-OBU-2018-DRY"
INDEX_PATH = Path("docs/datasets/task19_stac_candidate_index.json")
OBU_AOI = AOI_BOUNDS["OBU"]
# Synthetic mechanics AOI: small enough that the tile block is a strict
# subset of the object, centred inside the approved OBU footprint.
SUB_AOI = (8.3280, 6.0780, 8.3320, 6.0820)

S2_ID = "S2B_MSIL2A_20180125T094249_N0500_R036_T32NMM_20230806T022639"
S1_ID = "S1A_IW_GRDH_1SDV_20180212T174508_20180212T174533_020577_02336C_FC68_COG"

S2_BANDS_10M = ("B02_10m", "B03_10m", "B04_10m", "B08_10m")
S2_BANDS_20M = ("B11_20m", "B12_20m")
S2_QA = ("SCL_20m", "CLD_20m")
S2_META = ("product_metadata", "granule_metadata")
S2_KEYS = S2_BANDS_10M + S2_BANDS_20M + S2_QA + S2_META + ("safe_manifest",)
S1_MEAS = ("vv", "vh")
S1_ANN = (
    "schema-calibration-vv",
    "schema-calibration-vh",
    "schema-noise-vv",
    "schema-noise-vh",
    "schema-product-vv",
    "schema-product-vh",
)
S1_KEYS = S1_ANN + S1_MEAS + ("safe_manifest",)

FAKE_ACCESS = "CDSETESTACCESSKEY00000001"
FAKE_SECRET = "S" * 40
FAKE_TOKEN = "LOCALDEMTOKEN"

_PAYLOADS: dict[tuple[str, str], bytes] | None = None


# --------------------------------------------------------------------------
# Fixtures
# --------------------------------------------------------------------------


def write_env(path: Path, *, access: str = FAKE_ACCESS, secret: str = FAKE_SECRET) -> Path:
    """Write a temporary credential file with obviously fake values."""
    path.write_text(
        "\n".join(
            [
                "# local-only credential file used by the offline tests",
                f"CDSE_S3_ACCESS_KEY={access}",
                f"CDSE_S3_SECRET_KEY={secret}",
                f"CDSE_S3_SESSION_TOKEN={FAKE_TOKEN}",
                # Deliberately stale: a local expiry claim must be ignored,
                # because the server is the only authority for validity.
                "CDSE_S3_EXPIRES_AT=2020-01-01T00:00:00Z",
                "",
            ]
        ),
        encoding="utf-8",
    )
    return path


def _asoc_box(gml: str) -> bytes:
    raw = gml.encode("utf-8")
    return struct.pack(">I", 8 + len(raw)) + b"asoc" + raw


def _head_boxes(gml: str) -> bytes:
    """Minimal JP2 box table (jP + ftyp) carrying an ``asoc`` GML box."""
    return (
        struct.pack(">I", 12) + b"jP  " + bytes.fromhex("0d0a870a")
        + struct.pack(">I", 20) + b"ftyp" + b"jp2 \x00\x00\x00\x00jp2 "
        + _asoc_box(gml)
    )


def with_gml(payload: bytes, gml: str) -> bytes:
    """Insert an ``asoc`` GML box immediately before the ``jp2c`` box."""
    marker = payload.find(b"jp2c")
    if marker < 4:
        raise AssertionError("jp2c box not found in the synthetic JP2")
    start = marker - 4
    return payload[:start] + _asoc_box(gml) + payload[start:]


def gml_for(epsg: int, origin_x: float, origin_y: float, width: int, height: int, step: float) -> str:
    """GML rectified grid shaped exactly like a Sentinel-2 band description."""
    return (
        f'<gml:RectifiedGrid srsName="urn:ogc:def:crs:EPSG::{epsg}" dimension="2">'
        f"<gml:limits><gml:GridEnvelope>"
        f"<gml:low>1 1</gml:low><gml:high>{width} {height}</gml:high>"
        f"</gml:GridEnvelope></gml:limits>"
        f"<gml:origin><gml:pos>{origin_x} {origin_y}</gml:pos></gml:origin>"
        f'<gml:offsetVector>{step} 0 0</gml:offsetVector>'
        f'<gml:offsetVector>0 {-step} 0</gml:offsetVector>'
        f"</gml:RectifiedGrid>"
    )


def _projected_bbox(aoi, epsg: int = 32632) -> tuple[float, float, float, float]:
    transformer = Transformer.from_crs("EPSG:4326", f"EPSG:{epsg}", always_xy=True)
    xs: list[float] = []
    ys: list[float] = []
    for lon in (aoi[0], aoi[2]):
        for lat in (aoi[1], aoi[3]):
            x, y = transformer.transform(lon, lat)
            xs.append(x)
            ys.append(y)
    return min(xs), min(ys), max(xs), max(ys)


def make_s2_band(aoi, *, grid: int, tile: int, step: float, epsg: int = 32632) -> bytes:
    """Synthetic Sentinel-2-style JP2 whose GML grid contains ``aoi``."""
    min_x, min_y, max_x, max_y = _projected_bbox(aoi, epsg)
    centre_x = (min_x + max_x) / 2.0
    centre_y = (min_y + max_y) / 2.0
    origin_x = round(centre_x - (grid / 2.0) * step, 3)
    origin_y = round(centre_y + (grid / 2.0) * step, 3)
    payload, _ = make_jp2(grid, grid, tile)
    return with_gml(payload, gml_for(epsg, origin_x, origin_y, grid, grid, step))


def make_s1_raster(
    aoi,
    *,
    width: int = 4096,
    height: int = 2048,
    tile: int = 1024,
    lon_w: float = 7.5,
    lon_e: float = 9.5,
    lat_n: float = 7.0,
    lat_s: float = 5.0,
) -> bytes:
    """Synthetic Sentinel-1-style COG with a dense lon/lat tiepoint grid."""
    tiepoints: list[tuple[float, ...]] = []
    for column in range(9):
        fx = column / 8.0
        for row in range(5):
            fy = row / 4.0
            tiepoints.append(
                (
                    fx * (width - 1),
                    fy * (height - 1),
                    0.0,
                    lon_w + fx * (lon_e - lon_w),
                    lat_n - fy * (lat_n - lat_s),
                    0.0,
                )
            )
    payload, _ = make_tiled_tiff(
        width,
        height,
        tile,
        tile,
        scale=((lon_e - lon_w) / width, (lat_n - lat_s) / height, 0.0),
        tiepoints=tiepoints,
        description="synthetic Sentinel-1 COG with geolocation array",
    )
    return payload


def build_payloads(aoi) -> dict[tuple[str, str], bytes]:
    """Every object the driver pins, keyed by (sensor, asset key)."""
    payloads: dict[tuple[str, str], bytes] = {}
    for key in S2_BANDS_10M:
        payloads[("S2", key)] = make_s2_band(aoi, grid=1024, tile=128, step=10.0)
    for key in S2_BANDS_20M + S2_QA:
        # Finer tiles than the 10 m bands so the AOI block is a strict
        # subset of the grid instead of swallowing every tile.
        payloads[("S2", key)] = make_s2_band(aoi, grid=512, tile=64, step=20.0)
    payloads[("S2", "product_metadata")] = (
        b'<?xml version="1.0" encoding="UTF-8"?>'
        b'<n1:Level-2A_User_Product xmlns:n1="https://psd-14.sentinel2.eo.esa.int/PSD/'
        b'User_Product_Level-2A.xsd"><n1:General_Info><PRODUCT_ID>SYNTHETIC</PRODUCT_ID>'
        b"</n1:General_Info></n1:Level-2A_User_Product>"
    )
    payloads[("S2", "granule_metadata")] = (
        b'<?xml version="1.0" encoding="UTF-8"?><n1:Granule_list xmlns:n1="https://psd-14'
        b'.sentinel2.eo.esa.int/PSD/S2_PDI_Level-1C_Granule.xsd"><GRANULE_LIST/></n1:'
        b"Granule_list>"
    )
    payloads[("S2", "safe_manifest")] = (
        b'<?xml version="1.0" encoding="UTF-8"?><xfdu:XFDU xmlns:xfdu="urn:ccsds:schema:'
        b'xfdu:1"><informationPackageMap/></xfdu:XFDU>'
    )
    for key in S1_MEAS:
        payloads[("S1", key)] = make_s1_raster(aoi)
    for key in S1_ANN:
        payloads[("S1", key)] = (
            f'<?xml version="1.0" encoding="UTF-8"?><product><annotation>'
            f"{key}</annotation></product>"
        ).encode("utf-8")
    payloads[("S1", "safe_manifest")] = (
        b'<?xml version="1.0" encoding="UTF-8"?><xfdu:XFDU xmlns:xfdu="urn:ccsds:schema:'
        b'xfdu:1"><informationPackageMap/></xfdu:XFDU>'
    )
    return payloads


def cached_payloads() -> dict[tuple[str, str], bytes]:
    """Build the synthetic object set once per test run (it is ~45 MB)."""
    global _PAYLOADS
    if _PAYLOADS is None:
        _PAYLOADS = build_payloads(SUB_AOI)
    return _PAYLOADS


def build_index(
    payloads: dict[tuple[str, str], bytes],
    *,
    size_overrides: dict[tuple[str, str], int] | None = None,
) -> tuple[dict, dict[tuple[str, str], str]]:
    """A Task-19-shaped index plus the (sensor, key) -> href lookup."""
    overrides = size_overrides or {}

    def href(sensor: str, item_id: str, key: str) -> str:
        if sensor == "S2":
            return (
                "s3://eodata/Sentinel-2/MSI/L2A_N0500/2018/01/25/"
                f"{item_id}.SAFE/IMG_DATA/{key}"
            )
        return (
            "s3://eodata/Sentinel-1/SAR/IW_GRDH_1S-COG/2018/02/12/"
            f"{item_id}.SAFE/{key}"
        )

    hrefs: dict[tuple[str, str], str] = {}

    def assets(sensor: str, item_id: str, keys: tuple[str, ...]) -> dict:
        out = {}
        for key in keys:
            uri = href(sensor, item_id, key)
            hrefs[(sensor, key)] = uri
            size = overrides.get((sensor, key), len(payloads[(sensor, key)]))
            out[key] = {"href": uri, "size_bytes": int(size)}
        return out

    index = {
        "schema_version": 1,
        "cells": [
            {
                "cell_id": CELL_ID,
                "s2": {"recommendations": {"T32NMM": {"primary_item_id": S2_ID}}},
                "s1": {"recommendations": {"anchor_item_ids": [S1_ID]}},
                "shortlist": [
                    {
                        "item_id": S2_ID,
                        "assets": assets("S2", S2_ID, S2_KEYS),
                        "acquisition_date": "2018-01-25",
                        "product_name": S2_ID,
                        "tile": "T32NMM",
                        "processing_version": "N0500",
                        "cloud_cover": 3.7,
                    },
                    {
                        "item_id": S1_ID,
                        "assets": assets("S1", S1_ID, S1_KEYS),
                        "acquisition_date": "2018-02-12",
                        "product_name": S1_ID,
                        "relative_orbit": 30,
                        "orbit_state": "ASCENDING",
                        "polarisations": "VV VH",
                    },
                ],
            }
        ],
    }
    return index, hrefs


class FakeObjectStore:
    """Multi-object in-memory transport: HEAD plus validated ranged GET."""

    def __init__(self, objects: dict[str, bytes], *, status: int = 200) -> None:
        self.objects = dict(objects)
        self.status = status
        self.etags = {uri: f"{index:08x}" for index, uri in enumerate(objects, start=1)}
        self.by_url = {S3Location.from_uri(uri).url: uri for uri in objects}
        self.calls: list[tuple[str, str]] = []

    def request(self, method, url, headers):
        headers = {str(key).lower(): value for key, value in headers.items()}
        self.calls.append((method, url))
        if self.status != 200:
            return SimpleResponse(self.status, {}, b"")
        uri = self.by_url.get(url)
        if uri is None:
            return SimpleResponse(404, {}, b"")
        payload = self.objects[uri]
        etag = self.etags[uri]
        if method == "HEAD":
            return SimpleResponse(
                200,
                {
                    "Content-Length": str(len(payload)),
                    "ETag": f'"{etag}"',
                    "Content-Type": "application/octet-stream",
                    "Last-Modified": "Mon, 28 Apr 2025 19:21:02 GMT",
                },
                b"",
            )
        spec = headers.get("range", "").replace("bytes=", "")
        start_text, _, end_text = spec.partition("-")
        start, end = int(start_text), int(end_text)
        if_match = headers.get("if-match")
        if if_match is not None and if_match != etag:
            return SimpleResponse(412, {}, b"")
        chunk = payload[start : end + 1]
        if not chunk:
            return SimpleResponse(416, {}, b"")
        return SimpleResponse(
            206,
            {
                "Content-Range": f"bytes {start}-{end}/{len(payload)}",
                "Content-Length": str(len(chunk)),
            },
            chunk,
        )


class Workspace:
    """Temporary index, credential file, store and output locations."""

    def __init__(self, root: Path, *, payloads=None, size_overrides=None, status=200):
        self.root = root
        self.payloads = payloads if payloads is not None else cached_payloads()
        self.index_doc, self.hrefs = build_index(
            self.payloads, size_overrides=size_overrides
        )
        self.index = root / "index.json"
        self.index.write_text(json.dumps(self.index_doc), encoding="utf-8")
        self.env = write_env(root / ".env")
        self.store = FakeObjectStore(
            {uri: self.payloads[key] for key, uri in self.hrefs.items()}, status=status
        )
        self.staging = root / "pilot_cells" / CELL_ID / "staging"
        self.provenance = root / "provenance" / "task20_acquisition.json"
        self.ledger = root / "ledger.json"
        self.lock = root / "pilot_cells" / "single_job.lock"

    def acquire(self, **kwargs):
        kwargs.setdefault("aoi", SUB_AOI)
        kwargs.setdefault("transport", self.store)
        return acquire_cell(
            CELL_ID,
            index_path=self.index,
            env_path=self.env,
            staging_dir=self.staging,
            provenance_path=self.provenance,
            ledger_path=self.ledger,
            **kwargs,
        )


# --------------------------------------------------------------------------
# Credentials
# --------------------------------------------------------------------------


class CredentialTests(unittest.TestCase):
    def test_credentials_load_from_env_and_are_never_exposed(self):
        with tempfile.TemporaryDirectory() as tmp:
            creds = load_env_credentials(write_env(Path(tmp) / ".env"))
            self.assertEqual(creds.access_key, FAKE_ACCESS)
            self.assertEqual(creds.session_token, FAKE_TOKEN)
            # The local expiry claim is untrusted and therefore ignored: the
            # server decides validity through a live signed HEAD.
            self.assertIsNone(creds.expires_at)
            self.assertFalse(creds.is_expired())
            for text in (repr(creds), str(creds)):
                self.assertNotIn(FAKE_SECRET, text)
                self.assertNotIn(FAKE_ACCESS, text)
                self.assertNotIn(FAKE_TOKEN, text)

    def test_missing_or_incomplete_env_file_is_a_domain_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(PinResolutionError):
                load_env_credentials(root / "absent.env")
            partial = root / ".env"
            partial.write_text("OTHER_KEY=1\n", encoding="utf-8")
            with self.assertRaises(PinResolutionError):
                load_env_credentials(partial)


# --------------------------------------------------------------------------
# Pin resolution against the committed Task 19 index
# --------------------------------------------------------------------------


class PinResolutionTests(unittest.TestCase):
    def test_pins_are_the_bounded_asset_set_from_the_task19_index(self):
        pins = resolve_asset_pins(CELL_ID, INDEX_PATH)
        self.assertEqual(len(pins), 20)
        keys = {(pin.sensor, pin.asset_key) for pin in pins}
        expected = {("S2", key) for key in S2_KEYS} | {("S1", key) for key in S1_KEYS}
        self.assertEqual(keys, expected)

        for pin in pins:
            self.assertTrue(pin.uri.startswith("s3://eodata/"), pin.uri)
            self.assertGreater(pin.expected_size, 0)
            self.assertTrue(pin.is_metadata or pin.is_imagery)
        # Product archives and thumbnails are never selected.
        selected = {pin.asset_key for pin in pins}
        self.assertNotIn("Product", selected)
        self.assertNotIn("thumbnail", selected)
        self.assertFalse(any(pin.uri.endswith(".zip") for pin in pins))

        self.assertEqual({pin.item_id for pin in pins}, {S2_ID, S1_ID})
        dates = {pin.sensor: {p.acquisition_date for p in pins if p.sensor == pin.sensor} for pin in pins}
        self.assertEqual(dates["S2"], {"2018-01-25"})
        self.assertEqual(dates["S1"], {"2018-02-12"})

    def test_cell_outside_the_approved_manifest_is_refused(self):
        with self.assertRaises(ValueError):
            resolve_asset_pins("PILOT-NOPE-2018-DRY", INDEX_PATH)
        with self.assertRaises(PinResolutionError):
            resolve_asset_pins(CELL_ID, Path("docs/datasets/absent_index.json"))


# --------------------------------------------------------------------------
# Window derivation against real geometry
# --------------------------------------------------------------------------


class WindowDerivationTests(unittest.TestCase):
    def test_sentinel2_gml_parses_and_windows_the_approved_aoi(self):
        # Real Sentinel-2 values: origin is the pixel centre, so GDAL reports
        # the corner one half step away (399960 / 700020).
        georef = parse_jp2_georef(_head_boxes(gml_for(32632, 399965.0, 700015.0, 10980, 10980, 10.0)))
        self.assertEqual(georef.epsg, 32632)
        self.assertEqual((georef.origin_x, georef.origin_y), (399965.0, 700015.0))
        # The offsetVector pair is "10 0 0" then "0 -10 0": the second vector
        # is the row step and must not be mistaken for a rotation.
        self.assertEqual((georef.step_x, georef.step_y), (10.0, -10.0))
        self.assertEqual((georef.grid_width, georef.grid_height), (10980, 10980))

        window = jp2_window(georef, OBU_AOI)
        self.assertTrue(0 <= window.col_min < window.col_max <= 10980)
        self.assertTrue(0 <= window.row_min < window.row_max <= 10980)
        self.assertAlmostEqual(window.width, 1003, delta=6)
        self.assertAlmostEqual(window.height, 1003, delta=6)

        transformer = Transformer.from_crs("EPSG:4326", "EPSG:32632", always_xy=True)
        for lon in (OBU_AOI[0], OBU_AOI[2]):
            for lat in (OBU_AOI[1], OBU_AOI[3]):
                x, y = transformer.transform(lon, lat)
                col = (x - georef.origin_x) / georef.step_x + 0.5
                row = (y - georef.origin_y) / georef.step_y + 0.5
                self.assertGreaterEqual(col, window.col_min)
                self.assertLessEqual(col, window.col_max)
                self.assertGreaterEqual(row, window.row_min)
                self.assertLessEqual(row, window.row_max)

    def test_rotated_gml_grid_is_refused(self):
        gml = (
            '<gml:RectifiedGrid srsName="urn:ogc:def:crs:EPSG::32632" dimension="2">'
            "<gml:limits><gml:GridEnvelope><gml:low>1 1</gml:low>"
            "<gml:high>10980 10980</gml:high></gml:GridEnvelope></gml:limits>"
            "<gml:origin><gml:pos>399965 700015</gml:pos></gml:origin>"
            "<gml:offsetVector>10 4 0</gml:offsetVector>"
            "<gml:offsetVector>0 -10 0</gml:offsetVector>"
            "</gml:RectifiedGrid>"
        )
        with self.assertRaises(GeolocationError):
            parse_jp2_georef(_head_boxes(gml))

    def test_sentinel1_tiepoints_invert_to_the_approved_aoi(self):
        width, height = 4096, 2048
        lon_w, lon_e, lat_n, lat_s = 7.5, 9.5, 7.0, 5.0
        tiepoints: list[tuple[float, ...]] = []
        for column in range(9):
            fx = column / 8.0
            for row in range(5):
                fy = row / 4.0
                tiepoints.append(
                    (
                        fx * (width - 1),
                        fy * (height - 1),
                        0.0,
                        lon_w + fx * (lon_e - lon_w),
                        lat_n - fy * (lat_n - lat_s),
                        0.0,
                    )
                )
        window, residual = s1_window_from_tiepoints(
            np.asarray(tiepoints), OBU_AOI, image_width=width, image_height=height
        )
        self.assertLess(residual, 1e-6)
        self.assertTrue(0 <= window.col_min < window.col_max <= width)
        self.assertTrue(0 <= window.row_min < window.row_max <= height)

        # The synthetic grid is affine and separable, so the exact window can
        # be recomputed independently from the AOI edges.
        cols = [
            (lon - lon_w) / (lon_e - lon_w) * (width - 1)
            for lon in (OBU_AOI[0], OBU_AOI[2])
        ]
        rows = [
            (lat_n - lat) / (lat_n - lat_s) * (height - 1)
            for lat in (OBU_AOI[1], OBU_AOI[3])
        ]
        self.assertEqual(
            (window.col_min, window.col_max),
            (max(0, math.floor(min(cols))), min(width, math.ceil(max(cols)))),
        )
        self.assertEqual(
            (window.row_min, window.row_max),
            (max(0, math.floor(min(rows))), min(height, math.ceil(max(rows)))),
        )

        # Every AOI corner must invert into the reported window.
        for lon in (OBU_AOI[0], OBU_AOI[2]):
            for lat in (OBU_AOI[1], OBU_AOI[3]):
                col = (lon - lon_w) / (lon_e - lon_w) * (width - 1)
                row = (lat_n - lat) / (lat_n - lat_s) * (height - 1)
                self.assertGreaterEqual(col, window.col_min)
                self.assertLessEqual(col, window.col_max)
                self.assertGreaterEqual(row, window.row_min)
                self.assertLessEqual(row, window.row_max)

    def test_a_curved_geolocation_grid_is_inverted_bilinearly(self):
        # Over a full slice the geolocation curves, so a single global affine
        # would either trip the 2 px refusal or clip the AOI. The bilinear
        # lattice model must reproduce the exact window instead.
        width, height = 4096, 2048
        lon_w, lon_e = 7.5, 9.5
        lat_n, lat_s = 7.0, 5.0
        curvature = 0.4

        def lon_of_t(t):
            return lon_w + (lon_e - lon_w) * (t + curvature * t * t)

        tiepoints = []
        for column in range(9):
            t = column / 8.0
            for row in range(5):
                fy = row / 4.0
                tiepoints.append(
                    (
                        t * width,
                        fy * height,
                        0.0,
                        lon_of_t(t),
                        lat_n - fy * (lat_n - lat_s),
                        0.0,
                    )
                )
        window, residual = s1_window_from_tiepoints(
            np.asarray(tiepoints), OBU_AOI, image_width=width, image_height=height
        )
        self.assertLess(residual, 1e-6)

        # Exact inversion of the piecewise-linear (bilinear) longitude axis.
        def px_of_lon(target):
            lons = np.array([lon_of_t(column / 8.0) for column in range(9)])
            segment = min(max(int(np.searchsorted(lons, target)) - 1, 0), 7)
            frac = (target - lons[segment]) / (lons[segment + 1] - lons[segment])
            return (segment + frac) * (width / 8.0)

        def py_of_lat(target):
            return (lat_n - target) / (lat_n - lat_s) * height

        expected = (
            max(0, math.floor(px_of_lon(OBU_AOI[0]))),
            max(0, math.floor(py_of_lat(OBU_AOI[3]))),
            min(width, math.ceil(px_of_lon(OBU_AOI[2]))),
            min(height, math.ceil(py_of_lat(OBU_AOI[1]))),
        )
        self.assertEqual(
            (window.col_min, window.row_min, window.col_max, window.row_max),
            expected,
        )

        # The affine model this replaced cannot represent the grid at all:
        # its residual is far beyond the 2 px refusal threshold.
        tp = np.asarray(tiepoints)
        design = np.column_stack([tp[:, 3], tp[:, 4], np.ones(len(tp))])
        coef, *_ = np.linalg.lstsq(design, tp[:, 0], rcond=None)
        self.assertGreater(float(np.abs(design @ coef - tp[:, 0]).max()), 2.0)

    def test_a_geolocation_grid_that_no_longer_fits_is_refused(self):
        rng = np.random.default_rng(7)
        tiepoints = []
        for column in range(9):
            fx = column / 8.0
            for row in range(5):
                fy = row / 4.0
                tiepoints.append(
                    (
                        fx * 4095 + rng.normal(0.0, 4.0),
                        fy * 2047 + rng.normal(0.0, 4.0),
                        0.0,
                        7.5 + fx * 2.0,
                        7.0 - fy * 2.0,
                        0.0,
                    )
                )
        with self.assertRaises(GeolocationError):
            s1_window_from_tiepoints(
                np.asarray(tiepoints), OBU_AOI, image_width=4096, image_height=2048
            )


# --------------------------------------------------------------------------
# End-to-end acquisition on the in-memory object store
# --------------------------------------------------------------------------


class AcquisitionTests(unittest.TestCase):
    def test_end_to_end_run_stages_bounded_subsets_and_a_clean_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Workspace(Path(tmp))
            manifest = workspace.acquire()

            self.assertEqual(manifest["totals"]["objects"], 20)
            self.assertTrue(manifest["credentials"]["server_validated"])
            self.assertFalse(manifest["credentials"]["values_recorded"])
            self.assertFalse(manifest["storage"]["hard_filesystem_cap_enforced"])

            text = workspace.provenance.read_text(encoding="utf-8")
            self.assertNotIn(FAKE_ACCESS, text)
            self.assertNotIn(FAKE_SECRET, text)
            self.assertNotIn(FAKE_TOKEN, text)

            records = manifest["records"]
            by_key = {(r["sensor"], r["asset_key"]): r for r in records}
            self.assertEqual(len(by_key), 20)

            staged = 0
            for record in records:
                output = record["output"]
                path = Path(output["path"])
                self.assertTrue(path.is_file(), path)
                self.assertEqual(path.stat().st_size, output["size_bytes"])
                self.assertEqual(hash_file(path), output["sha256"])
                self.assertGreaterEqual(record["live_size_bytes"], output["size_bytes"])
                staged += output["size_bytes"]

                if record["kind"] in ("s2_band", "s2_qa", "s1_measurement"):
                    self.assertEqual(record["access"], "bounded_ranges")
                    self.assertLess(record["read_fraction"], 1.0)
                    self.assertTrue(record["ranges"])
                else:
                    self.assertEqual(record["access"], "full_object_metadata")

            # AOI clipping happens before retention: only subsets are kept.
            full_bytes = sum(len(payload) for payload in workspace.payloads.values())
            self.assertEqual(manifest["totals"]["staged_bytes"], staged)
            self.assertLess(staged, full_bytes)
            self.assertLess(manifest["totals"]["bytes_read"], full_bytes)

            # Identity: pinned size matched the live object, ETag recorded.
            for record in records:
                self.assertEqual(record["pinned_size_bytes"], record["live_size_bytes"])
                self.assertTrue(record["etag"])
                self.assertFalse(record["etag_is_multipart"])

            # Storage controls accounted every staged byte, before the write.
            self.assertEqual(manifest["storage"]["cell_used_bytes"], staged)
            ledger = json.loads(workspace.ledger.read_text(encoding="utf-8"))
            self.assertEqual(ledger["used_bytes"], staged)
            self.assertEqual(manifest["storage"]["aggregate_used_bytes"], staged)
            self.assertLessEqual(
                manifest["budgets"]["transfer_used_bytes"],
                manifest["budgets"]["transfer_limit_bytes"],
            )

            # Expected output names, and no lock left behind.
            names = {Path(r["output"]["path"]).name for r in records}
            for expected in (
                "S2_B02_10m.jp2",
                "S2_SCL_20m.jp2",
                "S2_MTD_MSIL2A.xml",
                "S2_MTD_TL.xml",
                "S2_manifest.safe",
                "S1_vv.tif",
                "S1_vh.tif",
                "S1_schema-calibration-vv.xml",
                "S1_manifest.safe",
            ):
                self.assertIn(expected, names)
            self.assertFalse(workspace.lock.exists())

            # Windows were derived, not guessed.
            self.assertEqual(by_key[("S2", "B02_10m")]["window"]["col_min"] >= 0, True)
            self.assertIn("tiepoint_fit_residual_px", by_key[("S1", "vv")])

    def test_live_object_disagreeing_with_the_pin_stops_before_any_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Workspace(
                Path(tmp),
                size_overrides={("S2", "B02_10m"): len(cached_payloads()[("S2", "B02_10m")]) + 1},
            )
            with self.assertRaises(PinMismatchError):
                workspace.acquire()
            self.assertTrue(workspace.staging.is_dir())
            self.assertEqual(list(workspace.staging.iterdir()), [])
            self.assertFalse(workspace.provenance.exists())
            self.assertFalse(workspace.lock.exists())

    def test_authorisation_failure_stops_before_any_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Workspace(Path(tmp), status=403)
            with self.assertRaises(S3RequestError):
                workspace.acquire()
            self.assertEqual(list(workspace.staging.iterdir()), [])
            self.assertFalse(workspace.provenance.exists())
            self.assertFalse(workspace.lock.exists())

    def test_transfer_budget_stops_the_run_and_releases_the_reservation(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Workspace(Path(tmp))
            with self.assertRaises(RangeBudgetExceeded):
                workspace.acquire(transfer_budget_bytes=50_000)
            self.assertFalse(workspace.provenance.exists())
            self.assertFalse(workspace.lock.exists())
            if workspace.ledger.exists():
                ledger = json.loads(workspace.ledger.read_text(encoding="utf-8"))
                self.assertEqual(ledger["used_bytes"], 0)

    def test_metadata_cap_refuses_a_whole_file_read_that_is_too_large(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Workspace(Path(tmp))
            with self.assertRaises(MetadataTooLarge):
                workspace.acquire(metadata_cap_bytes=10)
            staged = sorted(path.name for path in workspace.staging.iterdir())
            # The eight imagery subsets were staged before the cap was hit;
            # no metadata file was retained.
            self.assertEqual(len(staged), 8)
            self.assertTrue(all(name.endswith((".jp2", ".tif")) for name in staged))
            self.assertFalse(workspace.provenance.exists())
            self.assertFalse(workspace.lock.exists())

    def test_a_second_job_is_refused_while_one_holds_the_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Workspace(Path(tmp))
            with SingleJobLock(workspace.lock):
                with self.assertRaises(ConcurrentJobError):
                    workspace.acquire()
            self.assertFalse(workspace.provenance.exists())
            self.assertFalse(workspace.lock.exists())


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
