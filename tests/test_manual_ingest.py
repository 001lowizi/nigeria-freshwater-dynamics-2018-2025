"""Offline tests for the Task 25 manual-download register and local ingestion.

No socket is opened and no real imagery is used. The register and detection
tests run against the frozen Task 19 shortlist (local JSON); verification and
staging tests build tiny synthetic SAFE packages whose file sizes come from
synthetic pins, or use the shared synthetic JP2/COG builders that already
prove the bounded subset code. The tests prove that

* the register lists exactly the vetted shortlist with official links,
  destinations, required assets and verification steps;
* detection never assumes a product exists and reports strays;
* verification rejects missing, truncated or identity-mismatched products,
  records SHA-256 for the files that pass, and never invents a verdict;
* AOI staging only accepts verified products, refuses a second staging of the
  same label, writes per-product acquisition manifests shaped like
  ``acquire_cell``'s, and never records credential values.
"""

from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from pilot.acquisition.manual_ingest import (
    CELL_ID,
    DOWNLOAD_ROOT,
    IngestError,
    LocalObjectClient,
    build_register,
    detect_downloads,
    download_dest,
    required_products,
    stage_product,
    stage_verified,
    verify_downloads,
    verify_product,
    write_register,
)
from pilot.acquisition.pilot_cell import AssetPin

try:  # pragma: no cover - import layout depends on the discovery start dir
    from tests.test_pilot_cell import SUB_AOI, make_s1_raster, make_s2_band
except ImportError:  # pragma: no cover
    from test_pilot_cell import SUB_AOI, make_s1_raster, make_s2_band

INDEX = Path("docs/datasets/task19_stac_candidate_index.json")

S2_ITEM = "S2A_MSIL2A_20181027T094101_N0500_R036_T32NMM_20230705T032459"
S2_SAFE = S2_ITEM + ".SAFE"
S1_ITEM = "S1A_IW_GRDH_1SDV_20180904T174517_20180904T174542_023552_0290A2_6F2F_COG"
S1_SAFE = S1_ITEM + ".SAFE"

_S2_MTD = (
    '<n1:Level-2A_User_Product xmlns:n1="https://psd-14.sentinel2.eo.esa.int/'
    'PSD/User_Product_L2A.xsd"><Product_Info>'
    f"<PRODUCT_URI>{S2_ITEM}</PRODUCT_URI>"
    "<PROCESSING_BASELINE>04.00</PROCESSING_BASELINE>"
    "</Product_Info></n1:Level-2A_User_Product>"
).encode("utf-8")

_S2_MTD_TL = (
    '<n1:Level-1C_Tile_ID xmlns:n1="https://psd-14.sentinel2.eo.esa.int/'
    'PSD/S2_PDI_Level-1C_Tile_Metadata.xsd"><TILE_ID>'
    "S2A_MSIL2A_20181027T094101_A017479_T32NMM"
    "</TILE_ID></n1:Level-1C_Tile_ID>"
).encode("utf-8")

_FAKE_BAND = b"jp2-not-really-but-sized-exactly" * 4  # 128 bytes

_S1_MANIFEST = (
    b'<?xml version="1.0"?><xfdu:XFDU xmlns:xfdu="urn:ccsds:schema:xfdu:1">'
    b"<informationPackageMap/></xfdu:XFDU>"
)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _s2_spec() -> dict:
    return {
        "item_id": S2_ITEM,
        "product_name": S2_SAFE,
        "label": "S2_20181027",
        "sensor": "S2",
        "acquisition_date": "2018-10-27",
        "tile": "T32NMM",
        "relative_orbit": 36,
        "required_assets": [],
        "expected_total_bytes": 0,
    }


def _s1_spec() -> dict:
    return {
        "item_id": S1_ITEM,
        "product_name": S1_SAFE + ".zip",
        "label": "S1_20180904",
        "sensor": "S1",
        "acquisition_date": "2018-09-04",
        "tile": None,
        "relative_orbit": 30,
        "required_assets": [],
        "expected_total_bytes": 0,
    }


def _pin(asset_key: str, uri: str, size: int, kind: str, sensor: str,
         item_id: str, product_name: str, resolution_m=None) -> AssetPin:
    return AssetPin(
        asset_key=asset_key,
        uri=uri,
        expected_size=size,
        kind=kind,
        sensor=sensor,
        resolution_m=resolution_m,
        item_id=item_id,
        product_name=product_name,
        acquisition_date="2018-10-27" if sensor == "S2" else "2018-09-04",
    )


def _s2_metadata_pins() -> list[AssetPin]:
    base = f"s3://local/{S2_SAFE}/GRANULE/L2A_T32NMM_A017479_20181027T095441"
    return [
        _pin("product_metadata", f"s3://local/{S2_SAFE}/MTD_MSIL2A.xml",
             len(_S2_MTD), "s2_metadata", "S2", S2_ITEM, S2_SAFE),
        _pin("granule_metadata", f"{base}/MTD_TL.xml", len(_S2_MTD_TL),
             "s2_metadata", "S2", S2_ITEM, S2_SAFE),
    ]


def _s2_full_pins(band: bytes) -> list[AssetPin]:
    base = f"s3://local/{S2_SAFE}/GRANULE/L2A_T32NMM_A017479_20181027T095441"
    return _s2_metadata_pins() + [
        _pin("B04_10m", f"{base}/IMG_DATA/R10m/T32NMM_20181027T094101_B04_10m.jp2",
             len(band), "s2_band", "S2", S2_ITEM, S2_SAFE, resolution_m=10),
    ]


def _s2_files(band: bytes = _FAKE_BAND) -> dict[str, bytes]:
    return {
        f"{S2_SAFE}/MTD_MSIL2A.xml": _S2_MTD,
        f"{S2_SAFE}/GRANULE/L2A_T32NMM_A017479_20181027T095441/MTD_TL.xml": _S2_MTD_TL,
        f"{S2_SAFE}/GRANULE/L2A_T32NMM_A017479_20181027T095441/IMG_DATA/R10m/"
        f"T32NMM_20181027T094101_B04_10m.jp2": band,
    }


def _s1_files(vv: bytes) -> dict[str, bytes]:
    return {
        f"{S1_SAFE}/manifest.safe": _S1_MANIFEST,
        f"{S1_SAFE}/measurement/s1a-iw-grdh-vv-20180904t174517-20180904t174542-"
        f"023552-0290a2-6f2f.tiff": vv,
    }


def _s1_pins(vv: bytes) -> list[AssetPin]:
    return [
        _pin("safe_manifest", f"s3://local/{S1_SAFE}/manifest.safe",
             len(_S1_MANIFEST), "safe_manifest", "S1", S1_ITEM, S1_SAFE + ".zip"),
        _pin("vv",
             f"s3://local/{S1_SAFE}/measurement/s1a-iw-grdh-vv-20180904t174517-"
             "20180904t174542-023552-0290a2-6f2f.tiff",
             len(vv), "s1_measurement", "S1", S1_ITEM, S1_SAFE + ".zip",
             resolution_m=10),
    ]


def _write_dir(root: Path, files: dict[str, bytes]) -> Path:
    for rel, payload in files.items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
    return root


def _write_zip(path: Path, files: dict[str, bytes]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_STORED) as archive:
        for rel, payload in files.items():
            archive.writestr(rel, payload)
    return path


class RegisterTests(unittest.TestCase):
    """Section 3: the register is exact, complete and download-free."""

    def test_required_products_matches_frozen_shortlist(self) -> None:
        specs = required_products(CELL_ID, INDEX)
        self.assertEqual(len(specs), 11)
        self.assertEqual(sum(1 for s in specs if s["sensor"] == "S1"), 10)
        self.assertEqual(sum(1 for s in specs if s["sensor"] == "S2"), 1)
        labels = [s["label"] for s in specs]
        self.assertEqual(len(labels), len(set(labels)))
        # The anchor is the S1 datatake nearest the window midpoint (2018-09-04).
        anchors = [s for s in specs if s["is_anchor"]]
        self.assertEqual(len(anchors), 1)
        self.assertEqual(anchors[0]["acquisition_date"], "2018-09-04")

    def test_required_products_resolves_pins_offline(self) -> None:
        for spec in required_products(CELL_ID, INDEX):
            pins = spec["required_assets"]
            self.assertEqual(len(pins), 9 if spec["sensor"] == "S1" else 11)
            self.assertTrue(all(p["expected_size_bytes"] > 0 for p in pins))
            self.assertGreater(spec["expected_total_bytes"], 0)
            self.assertIn(".SAFE/", pins[0]["uri"])

    def test_register_is_deterministic_and_covers_every_product(self) -> None:
        first = build_register(index_path=INDEX)
        second = build_register(index_path=INDEX)
        self.assertEqual(first, second)
        for spec in required_products(CELL_ID, INDEX):
            self.assertIn(spec["item_id"], first)
            self.assertIn(download_dest(spec).as_posix(), first)
        self.assertIn("No automatic download", first)
        self.assertIn("stac.dataspace.copernicus.eu", first)
        self.assertIn("catalogue.dataspace.copernicus.eu/odata/v1/Products", first)
        self.assertIn(DOWNLOAD_ROOT.as_posix(), first)
        self.assertIn("PRODUCT_URI", first)
        self.assertIn("sha256", first)
        self.assertIn("Verification steps after download", first)
        # The S2 scene is registered as evidence, never as cloud-compliant.
        self.assertIn("57.97", first)
        self.assertIn("40 %", first)

    def test_register_refuses_empty_input(self) -> None:
        with self.assertRaises(IngestError):
            build_register(specs=[])

    def test_register_written_with_lf_endings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = write_register(Path(tmp) / "register.md", index_path=INDEX)
            raw = path.read_bytes()
            self.assertNotIn(b"\r\n", raw)
            self.assertTrue(raw.startswith(b"# Task 25"))


class DetectionTests(unittest.TestCase):
    """Sections 3-4: detection assumes nothing and flags strays."""

    def test_missing_download_is_reported_not_assumed(self) -> None:
        specs = required_products(CELL_ID, INDEX)
        with tempfile.TemporaryDirectory() as tmp:
            report = detect_downloads(specs, tmp)
        self.assertEqual(report["unexpected"], [])
        states = {v["state"] for v in report["products"].values()}
        self.assertEqual(states, {"not_downloaded"})

    def test_downloaded_zip_is_found(self) -> None:
        spec = next(s for s in required_products(CELL_ID, INDEX) if s["sensor"] == "S2")
        with tempfile.TemporaryDirectory() as tmp:
            _write_zip(Path(tmp) / spec["item_id"] / f"{spec['item_id']}.SAFE.zip", {})
            report = detect_downloads([spec], tmp)
        self.assertEqual(report["products"][spec["item_id"]]["state"], "found")

    def test_stray_file_is_reported_as_unexpected(self) -> None:
        specs = required_products(CELL_ID, INDEX)[:1]
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "notes.txt").write_text("hello", encoding="utf-8")
            report = detect_downloads(specs, tmp)
        self.assertEqual(len(report["unexpected"]), 1)
        self.assertTrue(report["unexpected"][0].endswith("notes.txt"))
        self.assertEqual(
            report["products"][specs[0]["item_id"]]["state"], "not_downloaded"
        )


class VerificationTests(unittest.TestCase):
    """Section 4: identity, completeness, sizes and SHA-256."""

    def _verify(self, files: dict[str, bytes], pins=None, spec=None):
        spec = spec or _s2_spec()
        # Default pins are built from the pristine sizes on purpose: a file
        # mutated by a test must fail the size check against the original.
        if pins is None:
            pins = _s2_full_pins(_FAKE_BAND)
        with tempfile.TemporaryDirectory() as tmp:
            root = _write_dir(Path(tmp), files)
            return verify_product(spec, root, pins=pins)

    def test_complete_product_is_verified_with_sha256(self) -> None:
        report = self._verify(_s2_files())
        self.assertEqual(report["verdict"], "verified")
        self.assertEqual(report["problems"], [])
        self.assertEqual(report["identity"]["product_uri"], S2_ITEM)
        self.assertIn("T32NMM", report["identity"]["tile_id"])
        by_key = {f["asset_key"]: f for f in report["files"]}
        self.assertEqual(set(by_key), {"product_metadata", "granule_metadata", "B04_10m"})
        self.assertEqual(by_key["B04_10m"]["sha256"], _sha(_FAKE_BAND))
        self.assertEqual(by_key["B04_10m"]["size_bytes"], len(_FAKE_BAND))
        self.assertEqual(
            report["verified_bytes"], sum(len(v) for v in _s2_files().values())
        )

    def test_complete_zip_source_is_verified(self) -> None:
        spec = _s2_spec()
        pins = _s2_metadata_pins()
        with tempfile.TemporaryDirectory() as tmp:
            zip_path = _write_zip(Path(tmp) / "product.zip", _s2_files(_FAKE_BAND))
            report = verify_product(spec, zip_path, pins=pins)
        self.assertEqual(report["verdict"], "verified")
        self.assertEqual(report["source_kind"], "zip")

    def test_truncated_file_is_rejected(self) -> None:
        files = _s2_files()
        key = next(k for k in files if k.endswith("B04_10m.jp2"))
        files[key] = files[key][:-8]
        report = self._verify(files)
        self.assertEqual(report["verdict"], "rejected")
        self.assertTrue(any("size" in p for p in report["problems"]))
        self.assertEqual(report["files"], [])

    def test_missing_required_file_is_rejected(self) -> None:
        files = _s2_files()
        key = next(k for k in files if k.endswith("MTD_TL.xml"))
        del files[key]
        report = self._verify(files, pins=_s2_metadata_pins())
        self.assertEqual(report["verdict"], "rejected")
        self.assertTrue(any("granule_metadata" in p for p in report["problems"]))

    def test_wrong_product_uri_is_rejected(self) -> None:
        files = _s2_files()
        key = next(k for k in files if k.endswith("MTD_MSIL2A.xml"))
        files[key] = files[key].replace(
            S2_ITEM.encode(),
            b"S2A_MSIL2A_19990101T000000_N0000_R000_T32NMM_19990101T000000",
        )
        report = self._verify(files, pins=_s2_metadata_pins())
        self.assertEqual(report["verdict"], "rejected")
        self.assertTrue(any("PRODUCT_URI" in p for p in report["problems"]))

    def test_absent_product_uri_is_rejected_not_gapped(self) -> None:
        files = _s2_files()
        key = next(k for k in files if k.endswith("MTD_MSIL2A.xml"))
        # Same byte length as the real metadata so only the identity check can
        # reject it, not the size check.
        pad = len(_S2_MTD) - len(b"<Product_Info></Product_Info>")
        files[key] = b"<Product_Info>" + b"X" * pad + b"</Product_Info>"
        report = self._verify(files, pins=_s2_metadata_pins())
        self.assertEqual(report["verdict"], "rejected")
        self.assertTrue(any("PRODUCT_URI absent" in p for p in report["problems"]))

    def test_wrong_tile_is_rejected(self) -> None:
        files = _s2_files()
        key = next(k for k in files if k.endswith("MTD_TL.xml"))
        files[key] = files[key].replace(b"T32NMM", b"T33NME")
        report = self._verify(files, pins=_s2_metadata_pins())
        self.assertEqual(report["verdict"], "rejected")
        self.assertTrue(any("TILE_ID" in p for p in report["problems"]))

    def test_wrong_safe_package_name_is_rejected(self) -> None:
        files = {
            k.replace(S2_SAFE, "S2A_MSIL2A_19990101T000000_N0000_R000_T32NMM_X.SAFE", 1): v
            for k, v in _s2_files().items()
        }
        report = self._verify(files, pins=_s2_metadata_pins())
        self.assertEqual(report["verdict"], "rejected")
        self.assertTrue(any("SAFE package" in p for p in report["problems"]))

    def test_s1_identity_is_checked_against_the_identifier(self) -> None:
        vv = b"x" * 64
        report = self._verify(
            _s1_files(vv), pins=_s1_pins(vv), spec=_s1_spec()
        )
        self.assertEqual(report["verdict"], "verified")
        self.assertTrue(report["identity"]["sensing_stamp_in_manifest"])

    def test_verify_downloads_never_assumes_and_rejects_strays(self) -> None:
        specs = required_products(CELL_ID, INDEX)
        s2 = next(s for s in specs if s["sensor"] == "S2")
        with tempfile.TemporaryDirectory() as tmp:
            # Right filename, wrong contents: must be rejected, never adopted
            # because the name matches.
            _write_zip(
                Path(tmp) / s2["item_id"] / f"{s2['item_id']}.SAFE.zip",
                {f"{s2['item_id']}.SAFE/MTD_MSIL2A.xml": b"not the product"},
            )
            report = verify_downloads(specs, index_path=INDEX, download_root=tmp)
        self.assertEqual(report["summary"]["required"], 11)
        self.assertEqual(report["summary"]["verified"], 0)
        self.assertEqual(report["summary"]["not_downloaded"], 10)
        self.assertEqual(report["summary"]["rejected"], 1)
        record = next(r for r in report["records"] if r["item_id"] == s2["item_id"])
        self.assertTrue(record["problems"])
        self.assertEqual(record["files"], [])


class StagingTests(unittest.TestCase):
    """Section 4: only verified products are AOI-staged, once, with provenance."""

    def _stage_kwargs(self, root: Path) -> dict:
        return dict(
            staging_root=root / "staging",
            provenance_dir=root / "prov",
            ledger_path=root / "ledger.json",
            lock_path=root / "lock",
        )

    def test_unverified_product_is_refused(self) -> None:
        spec = _s2_spec()
        record = {"verdict": "rejected", "item_id": spec["item_id"], "files": []}
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(IngestError):
                stage_product(
                    CELL_ID, spec, record, pins=_s2_metadata_pins(),
                    **self._stage_kwargs(Path(tmp)),
                )

    def test_metadata_files_are_staged_with_provenance(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            spec = _s2_spec()
            pins = _s2_metadata_pins()
            record = verify_product(spec, _write_dir(root / "source", _s2_files()),
                                    pins=pins)
            self.assertEqual(record["verdict"], "verified")
            manifest = stage_product(CELL_ID, spec, record, pins=pins,
                                     **self._stage_kwargs(root))
            staged = sorted(
                p.name for p in (root / "staging" / "S2_20181027").iterdir()
            )
            self.assertEqual(staged, ["S2_MTD_MSIL2A.xml", "S2_MTD_TL.xml"])
            self.assertEqual(manifest["route"], "manual_download_aoi_clip")
            self.assertEqual(manifest["endpoint"], "local_manual_download")
            self.assertEqual(manifest["credentials"]["values_recorded"], False)
            self.assertEqual(manifest["totals"]["objects"], 2)
            for rec in manifest["records"]:
                self.assertEqual(rec["source"]["route"], "manual_download")
                self.assertEqual(rec["source"]["sha256"], _sha(_S2_MTD)
                                 if rec["asset_key"] == "product_metadata"
                                 else _sha(_S2_MTD_TL))
                out = Path(rec["output"]["path"])
                self.assertTrue(out.is_file())
                self.assertEqual(rec["output"]["sha256"],
                                 hashlib.sha256(out.read_bytes()).hexdigest())
            prov = root / "prov" / "task25_PILOT-OBU-2018-WET_acquisition_S2_20181027.json"
            self.assertTrue(prov.is_file())
            payload = json.loads(prov.read_text(encoding="utf-8"))
            self.assertEqual(payload["cell_id"], CELL_ID)
            self.assertEqual(len(payload["records"]), 2)
            # The single-job lock is released and the ledger persists usage.
            self.assertFalse((root / "lock").exists())
            ledger = json.loads((root / "ledger.json").read_text(encoding="utf-8"))
            self.assertEqual(
                ledger["used_bytes"],
                sum(r["output"]["size_bytes"] for r in manifest["records"]),
            )

    def test_sentinel2_band_is_aoi_clipped_not_copied_whole(self) -> None:
        band = make_s2_band(SUB_AOI, grid=1024, tile=128, step=10.0)
        pins = _s2_full_pins(band)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            spec = _s2_spec()
            record = verify_product(spec, _write_dir(root / "source", _s2_files(band)),
                                    pins=pins)
            self.assertEqual(record["verdict"], "verified")
            manifest = stage_product(CELL_ID, spec, record, pins=pins,
                                     aoi=SUB_AOI, **self._stage_kwargs(root))
            band_record = next(r for r in manifest["records"]
                               if r["asset_key"] == "B04_10m")
            out = Path(band_record["output"]["path"])
            self.assertTrue(out.is_file())
            # Strictly smaller than the source object: never a full scene.
            self.assertLess(band_record["output"]["size_bytes"], len(band))
            self.assertLess(band_record["read_fraction"], 1.0)
            self.assertEqual(band_record["source"]["sha256"], _sha(band))
            self.assertIn("window", band_record)
            self.assertIn("georef", band_record)

    def test_sentinel1_measurement_is_aoi_clipped_not_copied_whole(self) -> None:
        vv = make_s1_raster(SUB_AOI)
        pins = _s1_pins(vv)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            spec = _s1_spec()
            record = verify_product(spec, _write_dir(root / "source", _s1_files(vv)),
                                    pins=pins)
            self.assertEqual(record["verdict"], "verified")
            manifest = stage_product(CELL_ID, spec, record, pins=pins,
                                     aoi=SUB_AOI, **self._stage_kwargs(root))
            vv_record = next(r for r in manifest["records"] if r["asset_key"] == "vv")
            out = Path(vv_record["output"]["path"])
            self.assertTrue(out.is_file())
            self.assertLess(vv_record["output"]["size_bytes"], len(vv))
            self.assertEqual(vv_record["source"]["sha256"], _sha(vv))
            staged = sorted(p.name for p in (root / "staging" / "S1_20180904").iterdir())
            self.assertEqual(staged, ["S1_manifest.safe", "S1_vv.tif"])

    def test_second_staging_of_same_label_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            spec = _s2_spec()
            pins = _s2_metadata_pins()
            record = verify_product(spec, _write_dir(root / "source", _s2_files()),
                                    pins=pins)
            kwargs = self._stage_kwargs(root)
            stage_product(CELL_ID, spec, record, pins=pins, **kwargs)
            with self.assertRaises(IngestError):
                stage_product(CELL_ID, spec, record, pins=pins, **kwargs)

    def test_stage_verified_without_verified_records_stages_nothing(self) -> None:
        manifests = stage_verified(report={"records": []})
        self.assertEqual(manifests, [])

    def test_local_client_refuses_unverified_uri(self) -> None:
        client = LocalObjectClient({})
        with self.assertRaises(IngestError):
            client.head("s3://local/whatever")
        with self.assertRaises(IngestError):
            client.read("s3://local/whatever", 0, 1)

    def test_local_client_accounts_reads(self) -> None:
        from pilot.acquisition.manual_ingest import _Entry

        entry = _Entry(key=__file__, size=10, _open=None, _zip=None)
        client = LocalObjectClient({"s3://local/x": entry})
        info = client.head("s3://local/x")
        self.assertEqual(info.size_bytes, 10)
        data = client.read("s3://local/x", 0, 5, info=info)
        self.assertEqual(len(data), 5)
        self.assertEqual(client.bytes_read, 5)
        self.assertEqual(client.requests, 1)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
