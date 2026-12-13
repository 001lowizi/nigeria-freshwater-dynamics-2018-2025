"""Manifest identity, revision, replay and file round-trip tests."""

from dataclasses import replace
from pathlib import Path
import tempfile
import unittest

from pilot.acquisition.catalog import AssetInfo, ProductRecord
from pilot.acquisition.manifest import (
    AcquisitionEntry,
    DuplicateManifestEntry,
    Manifest,
    ManifestError,
    ManifestMismatchError,
    assert_manifest_unchanged,
    build_manifest,
    entry_from_record,
    read_manifest,
    replay_entries_consistent,
    verify_manifest,
    write_manifest,
)

LOK_DRY = "PILOT-LOK-2018-DRY"
LOK_2025_DRY = "PILOT-LOK-2025-DRY"
LOK_2025_REPLAY = "PILOT-LOK-2025-DRY-R2"


def s2_entry(
    cell_id=LOK_DRY,
    tile="T32NKP",
    product_id="S2A_MSIL2A_20180201T100000_N0500_R079_T32NKP_TEST",
    revision="N0500",
    day="2018-02-01",
):
    return AcquisitionEntry(
        cell_id=cell_id,
        mission="SENTINEL-2",
        product_type="L2A",
        acquisition_date=day,
        product_id=product_id,
        revision=revision,
        tile=tile,
        relative_orbit="R079",
        size_bytes=1500,
        endpoint=f"https://example.org/{product_id}.zip",
        integrity="sha256:" + "a" * 64,
    )


def s1_entry(cell_id=LOK_DRY, day="2018-02-02"):
    return AcquisitionEntry(
        cell_id=cell_id,
        mission="SENTINEL-1",
        product_type="GRD",
        acquisition_date=day,
        product_id=f"S1A_IW_GRDH_1SDV_{day.replace('-', '')}T100000_TEST",
        revision="003.40",
        tile=None,
        relative_orbit="R079",
        size_bytes=800,
        endpoint="https://example.org/s1.zip",
        integrity=None,
    )


class EntryValidationTests(unittest.TestCase):
    def test_rejects_unknown_revision_and_wrong_tile(self):
        with self.assertRaises(ManifestError):
            replace(s2_entry(), revision="unknown")
        obu_entry = s2_entry(cell_id="PILOT-OBU-2018-DRY", tile="T32NMM")
        with self.assertRaises(ManifestError):
            replace(obu_entry, tile="T31NHJ")  # valid tile, wrong AOI
        with self.assertRaises(ManifestError):
            s2_entry(cell_id="PILOT-OBU-2018-DRY", tile="T32NKP")

    def test_sentinel1_requires_orbit_and_no_tile(self):
        with self.assertRaises(ManifestError):
            replace(s1_entry(), relative_orbit=None)
        with self.assertRaises(ManifestError):
            replace(s1_entry(), tile="T32NKP")

    def test_entry_from_record_uses_asset_href(self):
        record = ProductRecord(
            collection="sentinel-2-l2a",
            product_id="S2A_MSIL2A_20180201T100000_N0500_R079_T32NKP_TEST",
            acquisition_date="2018-02-01",
            mission="SENTINEL-2",
            product_type="L2A",
            revision="N0500",
            tile="T32NKP",
            relative_orbit="R079",
            size_bytes=150,
            assets=(AssetInfo("B02", "https://example.org/b02", 150),),
        )
        entry = entry_from_record(record, LOK_DRY)
        self.assertEqual(entry.endpoint, "https://example.org/b02")
        self.assertEqual(entry.integrity, None)


class ManifestVersionTests(unittest.TestCase):
    def test_order_does_not_change_the_version(self):
        first, second = s2_entry(), s1_entry()
        self.assertEqual(
            build_manifest([first, second]).version,
            build_manifest([second, first]).version,
        )

    def test_status_is_not_part_of_the_identity_version(self):
        manifest = build_manifest([s2_entry(), s1_entry()])
        updated = manifest.with_status(LOK_DRY, s2_entry().product_id, "verified")
        self.assertEqual(manifest.version, updated.version)
        self.assertEqual(
            [(entry.product_id, entry.status) for entry in updated.entries if entry.status == "verified"],
            [(s2_entry().product_id, "verified")],
        )

    def test_duplicate_entry_in_one_cell_is_rejected(self):
        entry = s2_entry()
        with self.assertRaises(DuplicateManifestEntry):
            Manifest((entry, entry))

    def test_replay_may_reuse_original_products_but_not_change_revision(self):
        original = s2_entry(
            cell_id=LOK_2025_DRY,
            product_id="S2A_MSIL2A_20250201T100000_N0511_R079_T32NKP_TEST",
            revision="N0511",
            day="2025-02-01",
        )
        replay = replace(original, cell_id=LOK_2025_REPLAY)
        manifest = build_manifest([original, replay])
        self.assertTrue(replay_entries_consistent(manifest))

        changed = replace(replay, revision="N0510")
        self.assertFalse(replay_entries_consistent(build_manifest([original, changed])))


class ManifestVerificationTests(unittest.TestCase):
    def test_missing_and_changed_products_are_reported(self):
        pinned = build_manifest([s2_entry(), s1_entry()])
        missing = build_manifest([s1_entry()])
        report = verify_manifest(pinned, missing)
        self.assertEqual(len(report.missing), 1)
        self.assertFalse(report.ok)

        changed = build_manifest([replace(s2_entry(), revision="N0511"), s1_entry()])
        report = verify_manifest(pinned, changed)
        self.assertEqual(report.changed, ((LOK_DRY, s2_entry().product_id, "N0500", "N0511"),))
        self.assertFalse(report.ok)

        with self.assertRaises(ManifestMismatchError):
            assert_manifest_unchanged(pinned, changed)

    def test_unpinned_extra_product_is_reported(self):
        pinned = build_manifest([s1_entry()])
        current = build_manifest([s1_entry(), s2_entry()])
        report = verify_manifest(pinned, current)
        self.assertEqual(len(report.extra), 1)
        self.assertFalse(report.ok)

    def test_identical_manifests_are_unchanged(self):
        manifest = build_manifest([s2_entry(), s1_entry()])
        self.assertTrue(verify_manifest(manifest, manifest).ok)


class ManifestFileTests(unittest.TestCase):
    def test_write_and_read_round_trip_preserves_version(self):
        manifest = build_manifest([s2_entry(), s1_entry()])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "acquisition_manifest.json"
            write_manifest(manifest, path)
            loaded = read_manifest(path)
        self.assertEqual(loaded.version, manifest.version)
        self.assertEqual(loaded.entries, manifest.entries)

    def test_tampered_version_is_rejected(self):
        manifest = build_manifest([s2_entry()])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "manifest.json"
            write_manifest(manifest, path)
            text = path.read_text(encoding="utf-8").replace(
                manifest.version, "0" * 64
            )
            path.write_text(text, encoding="utf-8")
            with self.assertRaises(ManifestError):
                read_manifest(path)


if __name__ == "__main__":
    unittest.main()
