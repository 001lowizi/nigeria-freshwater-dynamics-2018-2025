"""Human reference intake, reconciliation and spatial release for Task 39.

Inputs from outside the public review package stay in data/private/task39.
The neutral worksheet is copied separately for each reader. Context flags
are deliberately not parameters to the label decision. No classifier runs.
"""

from __future__ import annotations

import csv
import math
import re
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from pathlib import Path

from pilot.classification import reference_frame as frame, reference_register as register, samples
from pilot.processing import task38_core as grid
from pilot.processing.task39_frame import AUDIT, DOMAIN, OUT, ROOT, TRANSFORM, read_csv, read_json

PRIVATE = ROOT / "data/private/task39"
MIN_TRAIN = int(samples.SAMPLING_REQUIREMENTS["min_train_per_claimed_class"])
MIN_VAL = int(samples.SAMPLING_REQUIREMENTS["min_validation_per_claimed_class"])
CRITERIA = {
    1: {"confined_banks", "connected_upstream_downstream", "freshwater_channel"},
    2: {"standing_water", "closed_basin", "natural_origin", "works_excluded"},
    3: {"standing_water", "engineered_structure", "impoundment_control"},
    4: {"herbaceous_cover", "hydric_or_shallow_inundation", "managed_crop_excluded"},
    5: {"woody_canopy", "hydric_soils", "persistent_saturation"},
    6: {"overbank_landform", "drainage_connection", "wet_inundation", "dry_exposure"},
}
REVIEW_FIELDS = (
    "blind_id", "proposed_class", "alternative_class", "evidence_ids", "evidence_for",
    "counterevidence", "criteria_observed", "interpretation_scale", "confidence", "uncertainty",
    "interpreter", "interpretation_date_utc", "decision", "reason",
)
EVIDENCE_FIELDS = (
    "domain", "blind_id", "evidence_id", "observation_id", "source_type", "source_title",
    "publisher_or_observer", "archive_locator", "capture_date", "resolution_m", "position_error_m",
    "licence", "citation", "rights_checked", "independent_source", "footprint_confirmed", "lineage_id",
)
RELEASE_FIELDS = ("blind_id", "action", "cluster_id", "reviewer", "review_date_utc", "rationale")
PROVENANCE_FIELDS = ("domain", "blind_id", "arm", "spatial_block", "cluster_id", "observation_ids",
                     "evidence_ids", "licences", "lineage_ids", "other_interpreter", "reviewer", "review_date_utc",
                     "review_reason", "probability_arm_pi")
REFERENCE_FIELDS = register.REGISTER_FIELDS + PROVENANCE_FIELDS
BLOCKED = re.compile(
    r"sentinel|\bs[12][ab]?\b|world\s*cover|dynamic\s*world|\bjrc\b|global surface water|"
    r"\bglwd\b|\bgdw\b|hydroatlas|riveratlas|lakeatlas|openstreetmap|\bosm\b|"
    r"engineering.water|task\s*3[78]|landsat|cbers|palsar|\bclassifier\b|prediction|model.output",
    re.I,
)
NON_HUMAN = re.compile(r"\b(ai|llm|model|automated|assistant|chatgpt|gpt|opencode|bot|unassigned|unknown|none|tbd)\b", re.I)


def _date(value: str) -> date:
    result = date.fromisoformat(value)
    if result.isoformat() != value or result > datetime.now(timezone.utc).date():
        raise ValueError("invalid_or_future_date")
    return result


def _person(text: str) -> str:
    person = " ".join(text.casefold().split())
    if not person or NON_HUMAN.search(person) or not any(ch.isalpha() for ch in person):
        raise ValueError("named_human_required")
    return person


def _require(row: dict, keys) -> None:
    if not all(str(row.get(k, "")).strip() for k in keys):
        raise ValueError("incomplete_documentation")


def _verified_evidence(item: dict, site: dict, when: date) -> date:
    _require(item, EVIDENCE_FIELDS)
    if (item["domain"], item["blind_id"]) != (site["domain"], site["blind_id"]):
        raise ValueError("wrong_site_or_domain")
    if any(item[k] != "yes" for k in ("rights_checked", "independent_source", "footprint_confirmed")):
        raise ValueError("unverified_rights_independence_or_support")
    if any(item[k].casefold() in {"n/a", "none", "unknown", "pending", "tbd", "-"}
           for k in ("licence", "citation", "lineage_id", "archive_locator", "observation_id")):
        raise ValueError("incomplete_source_record")
    if any(";" in item[k] for k in ("evidence_id", "observation_id", "lineage_id")):
        raise ValueError("single_identifier_required")
    source = item["source_type"]
    # Hydrography alone is contextual. A separately documented fine-scale
    # survey or delineation can qualify as a published reference layer.
    if source not in set(samples.ALLOWED_EVIDENCE_SOURCES) - {"independent_hydrography_layer"}:
        raise ValueError("context_only_or_unknown_source")
    description = " ".join(item[k] for k in ("source_title", "publisher_or_observer", "citation", "archive_locator", "lineage_id"))
    if BLOCKED.search(description) or samples.FORBIDDEN_EVIDENCE.search(description):
        raise ValueError("ineligible_reference_source")
    if source in {"field_record", "expert_photo_record"}:
        _person(item["publisher_or_observer"])
    resolution, error = float(item["resolution_m"]), float(item["position_error_m"])
    if not (0 < resolution <= 10 and 0 <= error <= 10):
        raise ValueError("unsupported_spatial_precision")
    if source == "higher_resolution_imagery_interpretation" and resolution >= 3:
        raise ValueError("vhr_threshold_not_met")
    capture = _date(item["capture_date"])
    if capture.year != int(site["year"]) or capture > when or capture.month not in (1, 2, 3, 7, 8, 9, 10):
        raise ValueError("wrong_evidence_window")
    return capture


def _opinion(row: dict, site: dict, evidence: dict) -> tuple[int, list[dict]]:
    _require(row, REVIEW_FIELDS)
    label = int(row["proposed_class"])
    if label not in CRITERIA or row["decision"] != "include":
        raise ValueError("no_positive_opinion")
    if row["alternative_class"] not in ({str(k) for k in CRITERIA if k != label} | {"none", "other"}):
        raise ValueError("invalid_alternative")
    if row["confidence"] != "high" or row["uncertainty"] not in {"none", "low"}:
        raise ValueError("insufficient_confidence")
    if not re.fullmatch(r"1:[1-9][0-9]*", row["interpretation_scale"]):
        raise ValueError("record_scale_as_1_to_denominator")
    if not CRITERIA[label].issubset({v.strip() for v in row["criteria_observed"].split(";")}):
        raise ValueError("class_evidence_incomplete")
    ids = {key.strip() for key in row["evidence_ids"].split(";")}
    if not ids or not ids.issubset(evidence):
        raise ValueError("missing_evidence_record")
    items = [evidence[key] for key in sorted(ids)]
    when = _date(row["interpretation_date_utc"])
    dates = [_verified_evidence(e, site, when) for e in items]
    if label in (4, 5, 6) and len({d.month <= 3 for d in dates}) != 2:
        raise ValueError("paired_dry_and_wet_evidence_required")
    return label, items


def _index(rows: list[dict], key: str) -> dict[str, dict]:
    result = {}
    for row in rows:
        clean = {k: str(v or "").strip() for k, v in row.items()}
        value = clean.get(key, "")
        if not value or value in result:
            raise ValueError(f"Missing or duplicate {key}")
        result[value] = clean
    return result


def _decision(site: dict, a: dict, b: dict, third: dict, release: dict, evidence: dict):
    if site["arm"] != "legacy" and not any(r.get("decision") for r in (a, b, third)):
        return None, "queued", "new_site_awaiting_first_read"
    if not a.get("decision") or not b.get("decision"):
        return None, "unresolved", "awaiting_two_independent_human_reads"
    if "unresolved" in (a["decision"], b["decision"]):
        return None, "unresolved", "reader_uncertainty"
    readers = [a, b]
    conflict = (a["decision"], a.get("proposed_class")) != (b["decision"], b.get("proposed_class"))
    if conflict:
        if not third:
            return None, "unresolved", "independent_adjudication_required"
        readers.append(third)
    for opinion in readers:
        _require(opinion, ("decision", "reason", "interpreter", "interpretation_date_utc"))
        if opinion["decision"] not in {"include", "exclude"}:
            raise ValueError("no_final_opinion")
    names = {_person(r["interpreter"]) for r in readers}
    if len(names) != len(readers):
        raise ValueError("readers_not_distinct")
    dates = [_date(r["interpretation_date_utc"]) for r in readers]
    if conflict and dates[-1] < max(dates[:2]):
        raise ValueError("premature_adjudication")
    if not release:
        return None, "unresolved", "no_release_decision"
    _require(release, ("action", "rationale", "reviewer", "review_date_utc"))
    if _person(release["reviewer"]) in names or _date(release["review_date_utc"]) < max(dates):
        raise ValueError("release_review_not_independent_or_too_early")
    if (sum(r["decision"] == "exclude" for r in readers) >= 2 and release["action"] == "reject"):
        return None, "rejected", release["rationale"]
    if release["action"] != "accept" or not release.get("cluster_id"):
        raise ValueError("explicit_acceptance_and_cluster_required")
    winner = readers[-1]
    agreeing = [r for r in readers if r["decision"] == "include" and r["proposed_class"] == winner.get("proposed_class")]
    if len(agreeing) < 2:
        raise ValueError("no_two_reader_consensus")
    items = {}
    for opinion in agreeing:
        label, supported = _opinion(opinion, site, evidence)
        items.update({e["evidence_id"]: e for e in supported})
    latest = max(items.values(), key=lambda e: e["capture_date"])
    accepted = {k: site[k] for k in ("sample_id", "cell_id", "row", "col", "x", "y", "domain", "blind_id",
                                     "arm", "spatial_block", "probability_arm_pi")}
    accepted.update(
        ecosystem_class=label, water_permanence=255, evidence_source=latest["source_type"],
        evidence_date=latest["capture_date"],
        evidence_reference="; ".join(e["citation"] + " | " + e["archive_locator"] for e in items.values()),
        interpreter=winner["interpreter"], other_interpreter=agreeing[0]["interpreter"],
        interpretation_date_utc=max(dates).isoformat(), confidence="high",
        uncertainty="low" if any(o["uncertainty"] == "low" for o in agreeing) else "none",
        inclusion_decision="include", inclusion_reason=winner["reason"], partition="unassigned",
        notes=winner["evidence_for"], cluster_id=release["cluster_id"],
        evidence_ids=";".join(sorted(items)), licences="; ".join(sorted({e["licence"] for e in items.values()})),
        observation_ids=";".join(sorted({e["observation_id"] for e in items.values()})),
        lineage_ids=";".join(sorted({e["lineage_id"] for e in items.values()})),
        reviewer=release["reviewer"], review_date_utc=release["review_date_utc"], review_reason=release["rationale"],
    )
    register.validate_register_rows([accepted], cell_id=site["cell_id"], width=grid.GRID_WIDTH, height=grid.GRID_HEIGHT)
    return accepted, "accepted", "adjudicated" if conflict else "concordant"


def _partition(accepted: list[dict]) -> str:
    """Retain a frozen geographic split; withhold targeted validation points."""
    if not accepted:
        return "no_accepted_records"
    register.validate_register_rows(accepted, cell_id=grid.CELL_ID, width=grid.GRID_WIDTH, height=grid.GRID_HEIGHT)
    counts = Counter(r["ecosystem_class"] for r in accepted)
    if any(counts[k] < MIN_TRAIN + MIN_VAL for k in CRITERIA):
        return "insufficient_accepted_before_split"
    try:
        _, assignment = register.partition_register(accepted, cell_id=grid.CELL_ID, block_size=frame.BLOCK_SIZE,
                                                    val_fraction=frame.VAL_FRACTION, seed=frame.FRAME_SEED,
                                                    buffer_blocks=frame.BUFFER_BLOCKS)
    except ValueError:
        return "infeasible_frozen_split"
    # Any feature cluster spanning the split invalidates the proposed split.
    # Do not hunt for a new seed or move a validation point to training.
    blocks = defaultdict(set)
    clusters = defaultdict(set)
    lineages = defaultdict(set)
    for row in accepted:
        part = assignment[row["sample_id"]]
        blocks[part].add(tuple(int(v) for v in row["spatial_block"].split(":")))
        clusters[part].add(row["cluster_id"].casefold())
        lineages[part].update(row["lineage_ids"].casefold().split(";"))
    if clusters["train"] & clusters["validation"]:
        return "feature_cluster_leakage"
    if lineages["train"] & lineages["validation"]:
        return "source_lineage_leakage"
    if any(max(abs(y - yy), abs(x - xx)) <= frame.BUFFER_BLOCKS
           for y, x in blocks["train"] for yy, xx in blocks["validation"]):
        return "spatial_buffer_violation"
    for row in accepted:
        part = assignment[row["sample_id"]]
        if part == "validation" and row["arm"] != "probability":
            part = "excluded"
        row["partition"] = part
    return "buffered_split_checked"


def assess(sites: list[dict], primary=(), secondary=(), adjudication=(), releases=(), evidence_rows=()) -> dict:
    """Screen reader submissions against the canonical site list, never their supplied geometries."""
    canonical = _index(sites, "blind_id")
    _index(sites, "sample_id")
    if len({(int(s["row"]), int(s["col"])) for s in sites}) != len(sites):
        raise ValueError("Duplicate reference pixel")
    for site in sites:
        r, c = int(site["row"]), int(site["col"])
        if (not (0 <= r < grid.GRID_HEIGHT and 0 <= c < grid.GRID_WIDTH)
                or (TRANSFORM.c + (c + .5) * TRANSFORM.a, TRANSFORM.f + (r + .5) * TRANSFORM.e)
                != (float(site["x"]), float(site["y"]))
                or site["arm"] not in ("probability", "enrichment", "legacy")):
            raise ValueError("Invalid site geometry or arm")
        if (site["domain"] != DOMAIN or site["cell_id"] != grid.CELL_ID or int(site["year"]) != 2018 or
                site["spatial_block"] != samples.block_id(r, c, block_size=frame.BLOCK_SIZE)):
            raise ValueError("Wrong pilot domain or spatial block")
    readers = [_index(rows, "blind_id") for rows in (primary, secondary, adjudication, releases)]
    evidence = _index(evidence_rows, "evidence_id")
    if any(set(index) - set(canonical) for index in readers) or any(e.get("blind_id") not in canonical for e in evidence.values()):
        raise ValueError("Unknown review site")
    outcomes, eligible = {}, []
    for site in sites:
        key = site["blind_id"]
        try:
            row, status, reason = _decision(site, *(index.get(key, {}) for index in readers), evidence)
        except (ValueError, KeyError) as exc:
            row, status, reason = None, "unresolved", str(exc).splitlines()[0]
        outcomes[key] = {"blind_id": key, "status": status, "reason": reason}
        if row:
            eligible.append(row)
    uses = Counter(obs.casefold() for r in eligible for obs in r["observation_ids"].split(";"))
    accepted = []
    for row in eligible:
        if any(uses[v.casefold()] > 1 for v in row["observation_ids"].split(";")):
            outcomes[row["blind_id"]].update(status="unresolved", reason="shared_ground_observation")
        else:
            accepted.append(row)
    split = _partition(accepted)
    reviewed = sum(bool(readers[0].get(k, {}).get("decision") and readers[1].get(k, {}).get("decision"))
                   for k in canonical)
    # Gross lead counts are scenarios, not prevalence estimates. A falling
    # realised yield or a larger frozen exclusion band can only increase them.
    yield_floor = min(.40, len(accepted) / reviewed) if reviewed else .40
    outside_buffer = (sum(s["partition"] in ("train", "validation") for s in accepted) / len(accepted)
                      if split == "buffered_split_checked" else .90)
    retention = min(.90, outside_buffer)
    counts = []
    for code, name in grid.TARGET_NAMES.items():
        rows = [r for r in accepted if r["ecosystem_class"] == code]
        entry = {"class_code": code, "ecosystem": name, "accepted": len(rows)}
        for part in ("train", "validation", "buffer", "excluded", "unassigned"):
            subset = [r for r in rows if r["partition"] == part]
            entry[part] = len(subset)
            if part in ("train", "validation"):
                entry[part + "_blocks"] = len({r["spatial_block"] for r in subset})
                entry[part + "_clusters"] = len({r["cluster_id"].casefold() for r in subset})
        tr_gap = max(0, MIN_TRAIN - min(entry["train_blocks"], entry["train_clusters"]))
        val_gap = max(0, MIN_VAL - min(entry["validation_blocks"], entry["validation_clusters"]))
        # Planning stress case, not an estimated yield or a class quota.
        target = max(tr_gap / .70, val_gap / .30)
        remaining = math.ceil(target / (yield_floor * retention)) if yield_floor * retention else "source_change_required"
        entry.update(train_independent_gap=tr_gap, validation_independent_gap=val_gap,
                     target_review_opportunities=remaining,
                     minimum_met=tr_gap == val_gap == 0)
        counts.append(entry)
    ready = split == "buffered_split_checked" and all(r["minimum_met"] for r in counts)
    return {"accepted": accepted, "outcomes": list(outcomes.values()), "counts": counts, "split": split,
            "reference_minimum_met": ready, "model_rows": [r for r in accepted if ready and r["partition"] in {"train", "validation"}],
            "evidence_quality": {"admitted_confidence": dict(Counter(r["confidence"] for r in accepted)),
                                 "two_reads_entered": reviewed, "planning_yield_cap": yield_floor,
                                 "planning_retention_cap": retention,
                                 "admitted_uncertainty": dict(Counter(r["uncertainty"] for r in accepted)),
                                 "source_types": dict(Counter(r["evidence_source"] for r in accepted)),
                                 "decision_reasons": dict(Counter(r["reason"] for r in outcomes.values()))},
            "decisions": dict(Counter(r["status"] for r in outcomes.values())), "classifier_fitted": False}


def write_rows(path: Path, rows, columns) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(columns), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def save_release(folder: Path, result: dict) -> None:
    for filename, key in (("accepted_reference.csv", "accepted"), ("model_development_validation.csv", "model_rows")):
        write_rows(folder / filename, result[key], REFERENCE_FIELDS)
    write_rows(folder / "class_counts.csv", result["counts"], result["counts"][0])
    write_rows(folder / "review_decisions.csv", result["outcomes"], ("blind_id", "status", "reason"))
    grid.write_json(folder / "quality_summary.json", {k: result[k] for k in
                    ("split", "decisions", "reference_minimum_met", "classifier_fitted", "counts", "evidence_quality")})


def main() -> None:
    inputs = PRIVATE / "submissions"
    master = OUT / "candidate_frame.csv"
    pins = {e["path"]: e for e in read_json(AUDIT)["products"]}
    if grid.file_record(master, ROOT) != pins[master.relative_to(ROOT).as_posix()]:
        raise ValueError("Canonical review frame differs from Task 39 audit")
    sites = read_csv(master)
    decisions = [read_csv(inputs / (name + ".csv")) for name in ("primary", "secondary", "adjudication", "release", "evidence")]
    result = assess(sites, *decisions)
    save_release(PRIVATE / "checked", result)
    print(result["decisions"], result["split"], "reference_minimum_met:", result["reference_minimum_met"])


if __name__ == "__main__":
    main()
