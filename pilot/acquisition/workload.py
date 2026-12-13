"""Approved pilot AOIs and the 12 + 1 workload manifest.

Values are copied from the approved Task 10/11 records:
``docs/datasets/pilot_aoi_proposals.md`` and
``docs/datasets/pilot_workload_manifest_proposal.md``. Do not edit them here
without a new recorded approval.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

AOI_BOUNDS: dict[str, tuple[float, float, float, float]] = {
    # (west, south, east, north) in EPSG:4326, approved 2026-12-11.
    "OBU": (8.284757, 6.034714, 8.375235, 6.125283),
    "LOK": (6.694437, 7.754564, 6.785553, 7.845434),
    "NGU": (10.413676, 12.834541, 10.506341, 12.925453),
}

S2_TILES: dict[str, tuple[str, ...]] = {
    "OBU": ("T32NMM",),
    "LOK": ("T32NKP", "T31NHJ"),
    "NGU": ("T32PPV",),
}

SEASON_WINDOWS: dict[str, tuple[tuple[int, int], tuple[int, int]]] = {
    # Approved inclusive last day: dry Jan 1 - Mar 31; wet Jul 1 - Oct 31.
    "DRY": ((1, 1), (3, 31)),
    "WET": ((7, 1), (10, 31)),
}


@dataclass(frozen=True)
class WorkloadCell:
    cell_id: str
    aoi: str
    year: int
    season: str
    start_date: date
    end_date: date
    s2_tiles: tuple[str, ...]
    replay_of: str | None = None

    def __post_init__(self) -> None:
        if self.aoi not in AOI_BOUNDS:
            raise ValueError(f"Unknown approved AOI: {self.aoi}")
        if self.season not in SEASON_WINDOWS:
            raise ValueError(f"Unknown approved season: {self.season}")
        if self.year not in (2018, 2025):
            raise ValueError("Only the approved years 2018 and 2025 are allowed.")
        if tuple(self.s2_tiles) != S2_TILES[self.aoi]:
            raise ValueError(f"{self.aoi} must use the approved S2 tile list.")
        if not (self.start_date < self.end_date):
            raise ValueError("A workload window must have a positive length.")
        if self.replay_of == self.cell_id:
            raise ValueError("A replay cannot refer to itself.")

    @property
    def bbox(self) -> tuple[float, float, float, float]:
        return AOI_BOUNDS[self.aoi]

    @property
    def start_utc(self) -> str:
        return f"{self.start_date.isoformat()}T00:00:00Z"

    @property
    def end_utc(self) -> str:
        """Exclusive query bound: the day after the approved inclusive last day."""
        return f"{(self.end_date + timedelta(days=1)).isoformat()}T00:00:00Z"


def _cell(aoi: str, year: int, season: str, replay_of: str | None = None) -> WorkloadCell:
    (start_month, start_day), (end_month, end_day) = SEASON_WINDOWS[season]
    suffix = f"{aoi}-{year}-{season}"
    cell_id = f"PILOT-{suffix}" if replay_of is None else f"PILOT-{suffix}-R2"
    return WorkloadCell(
        cell_id=cell_id,
        aoi=aoi,
        year=year,
        season=season,
        start_date=date(year, start_month, start_day),
        end_date=date(year, end_month, end_day),
        s2_tiles=S2_TILES[aoi],
        replay_of=replay_of,
    )


WORKLOAD: tuple[WorkloadCell, ...] = tuple(
    [
        _cell(aoi, year, season)
        for aoi in ("OBU", "LOK", "NGU")
        for year in (2018, 2025)
        for season in ("DRY", "WET")
    ]
    + [_cell("LOK", 2025, "DRY", replay_of="PILOT-LOK-2025-DRY")]
)

CELLS: dict[str, WorkloadCell] = {cell.cell_id: cell for cell in WORKLOAD}


def get_cell(cell_id: str) -> WorkloadCell:
    try:
        return CELLS[cell_id]
    except KeyError as exc:
        raise ValueError(f"Cell is outside the approved manifest: {cell_id}") from exc


def cells_for(aoi: str, year: int, season: str) -> tuple[WorkloadCell, ...]:
    return tuple(
        cell
        for cell in WORKLOAD
        if cell.aoi == aoi and cell.year == year and cell.season == season
    )
