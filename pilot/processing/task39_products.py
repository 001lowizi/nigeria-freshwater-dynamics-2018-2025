"""Assemble the Task 39 public, unlabelled review copy. No remote calls or private input."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sqlite3
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import rasterio
import shapely

from pilot.acquisition import task39_evidence as acq
from pilot.cartography.task39_panels import write_panels
from pilot.classification import task39_review as qc
from pilot.processing import task38_core as grid
from pilot.processing import task38_products as t38
from pilot.processing import task39_frame as frame
from pilot.processing import task39_imagery as im

ROOT, OUT = frame.ROOT, frame.OUT
SOURCES = ROOT / "docs/datasets/task39_source_investigation.csv"
READINGS = ROOT / "docs/datasets/task39_obu_2018_image_readings.csv"
CATALOGUE = ROOT / "docs/datasets/task39_acquisition_manifest.json"
GPKG = OUT / "OBU_2018_review.gpkg"
BLIND_GPKG = OUT / "blind/OBU_2018_blind.gpkg"
BLIND = ("blind_id", "domain", "year", "longitude", "latitude", "x", "y", "crs", "utm32n_e", "utm32n_n",
         "dry_t1_dates", "wet_t1_dates", "palsar_capture_date", "palsar_quality", "cbers_20180320")
QUESTIONS = {
    1: "Trace both banks and follow the same channel upstream and downstream; distinguish bars and ditches.",
    2: "Find a closed shoreline and document an independent natural origin; identify or exclude earthworks.",
    3: "Locate the controlling structure and establish that it impounded the observed water in 2018.",
    4: "Verify non-woody freshwater cover and seasonal wetting or hydric soil; rule out managed rice.",
    5: "Verify a woody canopy together with sustained wet ground beneath it. A dark canopy is insufficient.",
    6: "Demonstrate dry exposure and wet overbank connection to a channel. Separate active bars and farm plots.",
}
# Topics are analyst prompts, not classes or labels. Readers never receive
# this matrix, the screening flags or any predeclared sampling target.
REVIEW_PAIRS = {
    "continuity": "Confined thread / inundation outside banks",
    "bar": "Exposed channel material / overbank surface",
    "seasonal_contrast": "Connected spill / isolated hollow or shade",
    "edge": "Bank mixing / active channel or adjacent land",
    "visibility": "Obscured terrain / cloud or cast shadow",
    "cover": "Dry vegetation / woody or herbaceous wetland",
    "small_feature": "Narrow drainage / standing feature or linear vegetation",
    "land_use": "Managed or built surface / natural wet vegetation",
}


def integrity() -> dict:
    t38_inputs = t38.snapshot_obu_inputs(ROOT)
    stack = {}
    for name, rel, n in (("dry", t38.DRY_MANIFEST_REL, 12), ("wet", t38.WET_MANIFEST_REL, 38),
                         ("task38", t38.OUTPUT_MANIFEST_REL, 40)):
        result = grid.manifest_output_checks(ROOT, rel)
        if not result["all_unchanged"] or result["outputs_matched"] != n:
            raise ValueError(f"Frozen {name} products differ from manifest")
        stack[name] = result
    stack["watched"] = {k: v["sha256"] for k, v in t38_inputs.items()}
    return stack


def _source_id(record):
    name = Path(record["local"]["path"]).name
    tag = record.get("scene", name)
    if "PAN10M" in tag:
        return "CB4_PAN10"
    if "PAN5M" in tag:
        return "CB4_PAN5"
    if "MUX" in tag:
        return "CB4_MUX"
    if tag.startswith(("alos", "N07")):
        return "PALSAR2"
    if "L1TP" in tag:
        return "LANDSAT_C1_PAN"
    if tag.startswith("cross_"):
        return "OSM_ROADS" if "roads" in tag else "OSM_BANKS"
    return "LANDSAT_L2"


def _source_records(coverage, offsets):
    records = acq.verify_cache()
    definitions = {r["source_id"]: r for r in frame.read_csv(SOURCES)}
    windows = defaultdict(list)
    for r in records:
        r["source_id"] = _source_id(r)
        if r["source_id"] not in definitions or re.search(r"[?&](sig|token|key)=", r["url"], re.I):
            raise ValueError("Unregistered source or non-public link")
        if "band" in r:
            windows[r["scene"]].append(r)
    if len(records) != 197 or sum(len(v) for v in windows.values()) != 160:
        raise ValueError("Incomplete or unexpected Task 39 cache")
    qa = {r["scene"]: r for r in frame.read_csv(acq.RAW / "landsat_2018_qa.csv")}
    if len(qa) != 46:
        raise ValueError("Expected complete 2018 Landsat QA selection")
    inventory = []
    for scene, files in sorted(windows.items()):
        spec = definitions[files[0]["source_id"]]
        stamp, key, decision = "", "", ""
        notes, capture = spec["finding_and_limit"], ""
        if scene.startswith("CBERS"):
            xml = ET.parse(acq.RAW / "catalogue" / f"{scene}_{files[0]['band']}_xml.xml")
            capture = xml.findtext("{*}viewing/{*}center")
            stamp = xml.findtext("{*}reception/{*}center")
            key = {im.PAN5: "CB5", im.PAN10: "CB10"}.get(scene, "")
            decision = "registered_context" if key else "reject_image_quality"
            if not key:
                notes = "Cloud and no interpretable ground contrast" if "MUX" in scene else "Striping, fill and saturation"
            else:
                notes = "L2 system correction only. Display shift (UTM metres): " + str(offsets[scene]["east_m"]) + ", " + str(offsets[scene]["north_m"])
        elif scene == acq.PALSAR:
            capture, key, decision = "2018-08-01;2018-08-29", "ALOS", "texture_context"
        elif "_L1TP_" in scene:
            txt = (acq.RAW / "catalogue" / f"{scene}_MTL.txt").read_text(encoding="utf-8")
            capture = (re.search(r"DATE_ACQUIRED = (\S+)", txt)[1] + "T" +
                       re.search(r'SCENE_CENTER_TIME = "([^"]+)"', txt)[1])
            key = "P" + scene.split("_")[3][4:]
            decision = "off_window_check" if key == "P1227" else "unmasked_pan_context"
        else:
            capture = qa[scene]["date_utc"]
            if len(files) == 1:
                decision = "qa_only"
            else:
                key = "L" + scene.split("_")[3][4:]
                decision = ("tier2_context_only" if scene.endswith("T2") else "off_window_check"
                            if key in ("L0509", "L1227") else "tier1_window_context")
        inventory.append({"scene": scene, "capture": capture, "reception_cbers": stamp,
                          "publisher": spec["publisher"], "resolution": spec["resolution"],
                          "licence": spec["licence_or_access"], "reference_url": spec["url"],
                          "native_bands": ";".join(f["band"] for f in files), "display_key": key,
                          "screening": decision, "original_centres_display_support": coverage.get(key, {}).get("original_supported", ""),
                          "all_centres_display_support": coverage.get(key, {}).get("all_supported", ""),
                          "window_bytes": sum(f["local"]["size_bytes"] for f in files), "limitations": notes})
    acq.write_table(OUT / "scene_inventory.csv", inventory)
    shutil.copyfile(acq.RAW / "landsat_2018_qa.csv", OUT / "landsat_2018_qa.csv")
    summary = {"acquisitions_and_records": len(records), "native_windows": sum("band" in r for r in records),
               "metadata_and_browse": sum("band" not in r for r in records),
               "transfer_bytes": sum(r.get("bytes_read", r["object_bytes"]) for r in records),
               "staged_bytes": sum(r["local"]["size_bytes"] for r in records),
               "scenes": dict(Counter(i["screening"] for i in inventory))}
    grid.write_json(CATALOGUE, {"schema": "task39_public_acquisition_v1", "summary": summary,
        "bounds_4326": list(acq.WINDOW), "sources": grid.file_record(SOURCES, ROOT),
        "notes": "SHA-256 local files; transfer_sha256 hashes only listed intervals [start,stop) in order, not full objects. Source registry joins on source_id.",
        "records": records})
    return summary


def _geopackages(sites, legacy_rows, hydro):
    import geopandas as gpd

    def write(path, layer, data, geom):
        geo = gpd.GeoDataFrame(data, geometry=geom, crs=grid.GRID_CRS)
        if not geo.is_valid.all() or geo.is_empty.any():
            raise ValueError(f"Bad geometry: {layer}")
        geo.to_file(path, layer=layer, driver="GPKG", engine="pyogrio", mode="a" if path.exists() else "w")

    for path in (BLIND_GPKG, GPKG):
        path.parent.mkdir(parents=True, exist_ok=True)
        scratch = path.with_suffix(".tmp.gpkg")
        scratch.unlink(missing_ok=True)
        if path == BLIND_GPKG:
            blind = sorted(({k: s[k] for k in BLIND} for s in sites), key=lambda r: r["blind_id"])
            xy = np.array([(float(p["x"]), float(p["y"])) for p in blind])
            write(scratch, "blind_centres", blind, shapely.points(xy))
            write(scratch, "sample_footprints", [{"blind_id": s["blind_id"]} for s in blind],
                  shapely.box(xy[:, 0]-10, xy[:, 1]-10, xy[:, 0]+10, xy[:, 1]+10))
        else:
            centres = shapely.points([(float(s["x"]), float(s["y"])) for s in sites])
            write(scratch, "candidate_frame", sites, centres)
            write(scratch, "legacy_assessment", legacy_rows, centres[:150])
            boxes, ids = [], []
            for block in sorted({s["spatial_block"] for s in sites}):
                y, x = [int(v) * frame.BLOCK for v in block.split(":")]
                west, north = frame.TRANSFORM * (x, y)
                east, south = frame.TRANSFORM * (min(x+frame.BLOCK, grid.GRID_WIDTH), min(y+frame.BLOCK, grid.GRID_HEIGHT))
                boxes.append(shapely.box(west, south, east, north))
                ids.append({"block": block, "final_partition": "unassigned"})
            write(scratch, "sampling_blocks", ids, boxes)
            bounds = shapely.box(*grid.GRID_BOUNDS)
            for key, geom in hydro.items():
                write(scratch, key, [{"snapshot": "2018-12-31", "credit": frame.OSM_CREDIT,
                                      "role": "context only; original mapping date unknown"}], [geom.intersection(bounds)])
        connection = sqlite3.connect(scratch.as_uri() + "?mode=ro", uri=True)
        try:
            if connection.execute("PRAGMA integrity_check").fetchone() != ("ok",):
                raise ValueError("Failed SQLite integrity check")
        finally:
            connection.close()
        scratch.replace(path)


def _blind_site(s):
    x, y = float(s["x"]), float(s["y"])
    corners = []
    for dx, dy in ((-10, 10), (10, 10), (10, -10), (-10, -10)):
        e, n = im.TO_UTM.transform(x+dx, y+dy)
        corners.append([round(e - s["utm32n_e"], 2), round(n - s["utm32n_n"], 2)])
    return {"id": s["blind_id"], "batch": 1 if s["arm"] == "legacy" else 2,
            "lat": s["latitude"], "lon": s["longitude"], "e": s["utm32n_e"], "n": s["utm32n_n"],
            "corners": corners, "dry": s["dry_display"], "wet": s["wet_display"], "radar": s["palsar_capture_date"],
            "t1": [d for k in ("dry_t1_dates", "wet_t1_dates") for d in s[k].split(";") if d],
            "available": s["clear_views"].split(";"), "bright": s["cbers_20180320"].startswith("bright")}


def _desk(sites, views):
    images = [v.export() for v in views.values()]
    data = {"frameID": grid.sha256_file(OUT / "candidate_frame.csv"),
            "sites": sorted((_blind_site(s) for s in sites), key=lambda s: s["id"]), "images": images,
            "fields": list(qc.REVIEW_FIELDS), "legend": grid.TARGET_NAMES,
            "criteria": {k: sorted(v) for k, v in qc.CRITERIA.items()}}
    payload = json.dumps(data, separators=(",", ":"), allow_nan=False)
    (im.WEB / "records.js").write_text(f"window.OBU39={payload};\n", encoding="utf-8", newline="\n")
    acq.write_table(OUT / "blind/view_key.csv", images)
    worksheet = []
    for s in sorted(sites, key=lambda s: s["blind_id"]):
        worksheet.append({**{k: s[k] for k in BLIND}, "cbers_capture": "2018-03-20",
                          "cbers_source": "INPE CBERS-4 PAN5M and PAN10M L2; 5 and 10 m; CC BY 4.0",
                          "optical_source": "USGS EROS Landsat 7/8 C2 L2; 30 m; public domain",
                          "radar_source": "PALSAR-2 August: © JAXA/EORC; 25 m; research display",
                          "suggested_scale": "1:5000 centre + 1:25000 context; record actual scale",
                          "desk": "../desk/index.html#" + s["blind_id"],
                          **{k: "" for k in qc.REVIEW_FIELDS if k != "blind_id"}})
    acq.write_table(OUT / "blind/interpretation_worksheet.csv", worksheet)
    acq.write_table(OUT / "blind/first_batch.csv", [{"blind_id": s["id"]} for s in data["sites"] if s["batch"] == 1])
    for filename, fields in (("primary", qc.REVIEW_FIELDS), ("secondary", qc.REVIEW_FIELDS),
                             ("adjudication", qc.REVIEW_FIELDS), ("evidence", qc.EVIDENCE_FIELDS),
                             ("release", qc.RELEASE_FIELDS)):
        qc.write_rows(OUT / "templates" / f"{filename}.csv", [], fields)


def _screen(legacy, sites):
    readings = frame.read_csv(READINGS)
    notes = {x["review_id"]: x for x in readings}
    if len(readings) != 150 or set(notes) != {s["t38_review_id"] for s in legacy}:
        raise ValueError("All original sites require a distinct image reading")
    records, six = [], []
    for old, site in zip(legacy, sites[:150], strict=True):
        row = notes[site["t38_review_id"]]
        if old["candidate_id"] != site["candidate_id"] or None in row:
            raise ValueError("Invalid image reading or site order")
        page = (int(row["review_id"][-3:]) - 1) // 10 + 1
        record = dict(old)
        record.update({"t39_" + k: v for k, v in site.items() if k not in old})
        record.update(t39_plate=f"panels/plate_{page:02d}.jpg", t39_desk="desk/index.html#" + site["blind_id"],
                      t39_image_sources="CB5;CB10;P0125;ALOS;" + ";".join(k for k in (site["dry_display"], site["wet_display"]) if k),
                      t39_cbers_capture="2018-03-20", t39_scale="1080 m / panel; 6 m / display pixel",
                      t39_source_key="scene_inventory.csv + blind/view_key.csv", t39_issue=row["review_issue"],
                      t39_image_observation=row["image_observation"], t39_open_question=row["unresolved_check"],
                      t39_review_contrast=REVIEW_PAIRS[row["review_issue"]],
                      t39_screening="AI-assisted visual inspection 2026-12-27; no human interpretation",
                      t39_status="unresolved", t39_accepted=0, t39_proposed_class="", t39_alternative_class="")
        records.append(record)
        for class_id in range(1, 7):
            temporal = "paired optical context" if site["paired_t1"] else "incomplete paired optical context"
            six.append({"candidate_id": site["candidate_id"], "review_id": row["review_id"],
                        "class_examined": class_id, "interpretation": "unresolved", "centre_support": temporal,
                        "observed_issue": row["review_issue"], "site_check": row["unresolved_check"],
                        "class_check_still_required": QUESTIONS[class_id]})
    acq.write_table(OUT / "legacy_150_assessment.csv", records)
    acq.write_table(OUT / "six_class_review.csv", six)
    return records


def _statistics(sites):
    rows = []
    for arm in ("legacy", "probability", "enrichment", "all"):
        group = [s for s in sites if arm == "all" or s["arm"] == arm]
        rows.append({"arm": arm, "sites": len(group), "blocks": len({s["spatial_block"] for s in group}),
                     "t1_dry": sum(bool(s["dry_display"]) for s in group),
                     "t1_wet": sum(bool(s["wet_display"]) for s in group),
                     "paired_t1": sum(s["paired_t1"] for s in group),
                     "both_5x5_full": sum(min(s["wet_best_5x5"], s["dry_best_5x5"]) == 25 for s in group),
                     "no_t1_in_either": sum(not s["wet_display"] and not s["dry_display"] for s in group),
                     "cbers_brightness_checks": sum(s["cbers_20180320"].startswith("bright") for s in group),
                     "palsar_usable": sum(s["palsar_quality"] == "usable_context" for s in group),
                     "nearest_site_min_grid_m": min(s["nearest_other_site_grid_m"] for s in group)})
    acq.write_table(OUT / "support_by_arm.csv", rows)
    return rows


def _native_observations(originals, views):
    """Sample without resampling: missing observations are blanks, never a zero signal."""
    e = np.asarray([s["utm32n_e"] for s in originals])
    n = np.asarray([s["utm32n_n"] for s in originals])
    lon, lat = im.TO_WGS.transform([float(s["x"]) for s in originals], [float(s["y"]) for s in originals])
    hh, tx = im.load(acq.PALSAR, "HH")
    hv, _ = im.load(acq.PALSAR, "HV")
    rr, cc = rasterio.transform.rowcol(tx, lon, lat)
    rows = []
    for i, site in enumerate(originals):
        usable = site["palsar_quality"] == "usable_context"
        rows.append({"candidate_id": site["candidate_id"], "review_id": site["t38_review_id"],
                     "capture_date": site["palsar_capture_date"], "scene": acq.PALSAR, "key": "ALOS",
                     "role": site["palsar_quality"], "native_support_m": 25,
                     "red_sr": "", "nir_sr": "", "swir1_sr": "", "qa_pixel": "", "qa_radsat": "",
                     "hh_gamma0_db": round(float(20 * np.log10(float(hh[rr[i], cc[i]])) - 83), 2) if usable else "",
                     "hv_gamma0_db": round(float(20 * np.log10(float(hv[rr[i], cc[i]])) - 83), 2) if usable else ""})
    for view in views.values():
        if not view.key.startswith("L"):
            continue
        rr, cc = rasterio.transform.rowcol(view.affine, e, n)
        bands = {b: im.load(view.scene, b)[0][rr, cc] for b in (*acq.OPTICAL, "qa_pixel")}
        for i, site in enumerate(originals):
            valid = bool(view.valid[rr[i], cc[i]])
            role = ("tier2_only" if view.scene.endswith("T2") else "outside_windows" if view.key in {"L0509", "L1227"}
                    else "panel" if view.key in (site["dry_display"], site["wet_display"]) else "other_window_date")
            def reflectance(band):
                return round(float(bands[band][i]) * .0000275 - .2, 6) if valid else ""
            rows.append({"candidate_id": site["candidate_id"], "review_id": site["t38_review_id"],
                         "capture_date": view.capture, "scene": view.scene, "key": view.key,
                         "role": role if valid else "screened_out", "native_support_m": 30,
                         "red_sr": reflectance("red"), "nir_sr": reflectance("nir08"), "swir1_sr": reflectance("swir16"),
                         "qa_pixel": int(bands["qa_pixel"][i]), "qa_radsat": int(bands["qa_radsat"][i]),
                         "hh_gamma0_db": "", "hv_gamma0_db": ""})
    acq.write_table(OUT / "legacy_native_observations.csv", sorted(rows, key=lambda r: (r["review_id"], r["capture_date"])))


def run(*, reuse_panels: bool = False):
    before = integrity()
    old = frame.frozen_sites()
    views, meta, offsets, checks = im.build_views()
    paired = im.support_grid(views)
    sites, stats, hydro = frame.expand(old, paired)
    coverage = im.annotate(sites, views, meta)
    _native_observations(sites[:150], views)
    acq.write_table(OUT / "candidate_frame.csv", sites)
    acq.write_table(OUT / "registration_chips.csv", checks)
    acq.write_table(OUT / "enrichment_yield.csv", stats["search"])
    acquisition = _source_records(coverage, offsets)
    records = _screen(old, sites)
    if not reuse_panels:
        write_panels(sites, views)
    elif len(list((OUT / "panels").glob("plate_*.jpg"))) != 15:
        raise FileNotFoundError("Missing inspection panels")
    _desk(sites, views)
    _geopackages(sites, records, hydro)
    stats["support"] = _statistics(sites)
    stats["paired_grid_centres"] = int(paired.sum())
    stats["legacy_issues"] = dict(Counter(s["t39_issue"] for s in records))
    result = qc.assess(sites)
    qc.save_release(OUT / "release", result)
    if before != integrity():
        raise ValueError("Frozen products changed")
    # Inventory only published templates and research products, never a reader's
    # saved session or GIS lock file that happens to sit in the delivery tree.
    paths = [CATALOGUE, READINGS, SOURCES, GPKG, BLIND_GPKG, im.WEB / "index.html", im.WEB / "records.js"]
    paths += [OUT / f"panels/plate_{i:02d}.jpg" for i in range(1, 16)]
    paths += [im.WEB / "images" / f"{key}.{ext}" for key in views for ext in ("jpg", "jgw", "prj")]
    paths += [OUT / name for name in (
        "candidate_frame.csv", "registration_chips.csv", "enrichment_yield.csv", "support_by_arm.csv",
        "legacy_150_assessment.csv", "legacy_native_observations.csv", "six_class_review.csv",
        "scene_inventory.csv", "landsat_2018_qa.csv", "blind/interpretation_worksheet.csv", "blind/first_batch.csv",
        "blind/view_key.csv", "templates/primary.csv", "templates/secondary.csv", "templates/adjudication.csv",
        "templates/evidence.csv", "templates/release.csv", "release/accepted_reference.csv", "release/class_counts.csv",
        "release/review_decisions.csv", "release/model_development_validation.csv", "release/quality_summary.json",
    )]
    inventory = [grid.file_record(path, ROOT) for path in sorted(paths)]
    payload = {"schema": "task39_obu_independent_review_v1", "generated_utc": grid.utc_now(),
               "base_commit": "0bc68775150a67eabdf222689c271517426938b5", "frame": stats,
               "assisted_readings": len(records), "human_submissions": 0, "accepted_labels": len(result["accepted"]),
               "partition_status": result["split"], "class_counts": result["counts"], "classifier_fitted": False,
               "national_processing": False, "historical_sources": acquisition, "registration": offsets,
               "frozen_before_after_equal": True, "frozen": before, "products": inventory,
               "product_count_excluding_self": len(inventory), "bytes_excluding_self": sum(r["size_bytes"] for r in inventory)}
    grid.write_json(frame.AUDIT, payload)
    print(json.dumps({"frame": stats, "acquisition": acquisition, "products": len(inventory),
                      "bytes": payload["bytes_excluding_self"], "accepted": len(result["accepted"])}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", required=True)
    parser.add_argument("--reuse-panels", action="store_true", help="Use the existing inspected 15 sheets")
    run(reuse_panels=parser.parse_args().reuse_panels)
