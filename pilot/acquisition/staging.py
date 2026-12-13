"""Sentinel-1 staging comparison and peak-scratch estimation (offline).

The estimates are deliberately explicit: every byte input is supplied by the
caller or by :func:`illustrative_assumptions`, whose values are **synthetic**.
No product size, DEM size or RTC working-set figure here is a measurement.
"""

from __future__ import annotations

from dataclasses import dataclass
import math

PER_CELL_LIMIT_BYTES = 20_000_000_000

ROUTE_ODATA_ZIP = "odata_zip"
ROUTE_S3_PREFIX = "s3_prefix"
ROUTE_S3_RANGES = "s3_ranges"
ROUTES = (ROUTE_ODATA_ZIP, ROUTE_S3_PREFIX, ROUTE_S3_RANGES)


@dataclass(frozen=True)
class StagingAssumptions:
    """Bytes and overhead used to compare S1 staging routes.

    ``needed_object_bytes`` is the sum of the unpacked objects selected from a
    SAFE/COG_SAFE product (measurement bands plus calibration, noise, orbit and
    geolocation annotations). ``range_read_bytes`` is the much smaller sum of
    AOI-window ranges planned by the caller from the actual block layout.
    """

    archive_bytes: int
    unpacked_product_bytes: int
    needed_object_bytes: int
    range_read_bytes: int
    clipped_output_bytes: int
    working_bytes: int
    dem_bytes: int
    orbit_bytes: int
    safety_factor: float = 1.25

    def __post_init__(self) -> None:
        for name in (
            "archive_bytes",
            "unpacked_product_bytes",
            "needed_object_bytes",
            "range_read_bytes",
            "clipped_output_bytes",
            "working_bytes",
            "dem_bytes",
            "orbit_bytes",
        ):
            value = getattr(self, name)
            if type(value) is not int or value < 0:
                raise ValueError(f"{name} must be a non-negative integer.")
        if self.safety_factor < 1.0:
            raise ValueError("The safety factor cannot be below 1.0.")
        if self.needed_object_bytes > self.unpacked_product_bytes:
            raise ValueError("Selected objects cannot exceed the unpacked product.")
        if self.range_read_bytes > self.needed_object_bytes:
            raise ValueError("Range reads cannot exceed the selected objects.")


@dataclass(frozen=True)
class StagingOption:
    route: str
    peak_bytes: int
    full_product_download: bool
    bounded_aoi_reads: bool
    needs_signed_range_reader: bool
    within_cell_limit: bool
    notes: str


def peak_estimate(route: str, assumptions: StagingAssumptions) -> int:
    """Return a conservative peak byte estimate for one staging route."""
    common = (
        assumptions.clipped_output_bytes
        + assumptions.working_bytes
        + assumptions.dem_bytes
        + assumptions.orbit_bytes
    )
    if route == ROUTE_ODATA_ZIP:
        base = assumptions.archive_bytes + assumptions.needed_object_bytes + common
    elif route == ROUTE_S3_PREFIX:
        base = assumptions.needed_object_bytes + common
    elif route == ROUTE_S3_RANGES:
        base = assumptions.range_read_bytes + common
    else:
        raise ValueError(f"Unknown staging route: {route}")
    return int(math.ceil(base * assumptions.safety_factor))


def compare_staging(assumptions: StagingAssumptions) -> tuple[StagingOption, ...]:
    common = (
        "Peak = selected bytes + clipped output + working copies + DEM + orbit, "
        "multiplied by the declared safety factor."
    )
    return (
        StagingOption(
            route=ROUTE_ODATA_ZIP,
            peak_bytes=peak_estimate(ROUTE_ODATA_ZIP, assumptions),
            full_product_download=True,
            bounded_aoi_reads=False,
            needs_signed_range_reader=False,
            within_cell_limit=peak_estimate(ROUTE_ODATA_ZIP, assumptions)
            <= PER_CELL_LIMIT_BYTES,
            notes=(
                "Streams the whole OData ZIP to bounded scratch, extracts selected "
                "objects, clips, then deletes the archive. " + common
            ),
        ),
        StagingOption(
            route=ROUTE_S3_PREFIX,
            peak_bytes=peak_estimate(ROUTE_S3_PREFIX, assumptions),
            full_product_download=True,
            bounded_aoi_reads=False,
            needs_signed_range_reader=True,
            within_cell_limit=peak_estimate(ROUTE_S3_PREFIX, assumptions)
            <= PER_CELL_LIMIT_BYTES,
            notes=(
                "Fetches every needed unpacked object under the SAFE prefix. It "
                "removes the archive but is still a whole-product object download. "
                + common
            ),
        ),
        StagingOption(
            route=ROUTE_S3_RANGES,
            peak_bytes=peak_estimate(ROUTE_S3_RANGES, assumptions),
            full_product_download=False,
            bounded_aoi_reads=True,
            needs_signed_range_reader=True,
            within_cell_limit=peak_estimate(ROUTE_S3_RANGES, assumptions)
            <= PER_CELL_LIMIT_BYTES,
            notes=(
                "Reads only the AOI windows from COG/SAFE objects, with a per-object "
                "range cap and a refusal of full-body fallbacks. " + common
            ),
        ),
    )


@dataclass(frozen=True)
class StagingDecision:
    recommended_route: str | None
    blocked: bool
    requires_full_product_download: bool
    bounded_aoi_reads: bool
    peak_bytes: int | None
    blockers: tuple[str, ...]
    rationale: str


def recommend_sentinel1(
    assumptions: StagingAssumptions,
    *,
    signed_range_reader: bool,
    cog_safe_available: bool,
    rtc_engine_available: bool,
    dem_available: bool,
) -> StagingDecision:
    """Choose a staging route without assuming that a small AOI is cheap.

    A bounded range route is recommended only when the signed reader, COG_SAFE
    layout, local RTC engine and GLO-30 DEM are all qualified. Otherwise the
    decision is blocked; a whole-product ZIP is never the default merely because
    the AOI is small.
    """
    options = {option.route: option for option in compare_staging(assumptions)}
    blockers: list[str] = []
    if not signed_range_reader:
        blockers.append("signed S3 range reader is not runtime-qualified")
    if not cog_safe_available:
        blockers.append("COG_SAFE availability is not verified for the pinned product")
    if not rtc_engine_available:
        blockers.append("no qualified local RTC engine")
    if not dem_available:
        blockers.append("GLO-30 DEM access and identity are not verified")

    ranged = options[ROUTE_S3_RANGES]
    if not blockers and ranged.within_cell_limit:
        return StagingDecision(
            recommended_route=ROUTE_S3_RANGES,
            blocked=False,
            requires_full_product_download=False,
            bounded_aoi_reads=True,
            peak_bytes=ranged.peak_bytes,
            blockers=(),
            rationale=(
                "Bounded S3 ranges are the only route that preserves AOI-window "
                "access and avoids a whole-product staging decision."
            ),
        )

    zip_option = options[ROUTE_ODATA_ZIP]
    if zip_option.within_cell_limit:
        blockers = blockers + [
            "whole-product OData ZIP staging needs separate explicit approval"
        ]
        return StagingDecision(
            recommended_route=ROUTE_ODATA_ZIP,
            blocked=True,
            requires_full_product_download=True,
            bounded_aoi_reads=False,
            peak_bytes=zip_option.peak_bytes,
            blockers=tuple(blockers),
            rationale=(
                "The ZIP estimate fits the 20 GB cell ceiling, but a whole-product "
                "download is a fallback requiring separate approval, not an "
                "acceptable default for a small AOI."
            ),
        )

    return StagingDecision(
        recommended_route=None,
        blocked=True,
        requires_full_product_download=False,
        bounded_aoi_reads=False,
        peak_bytes=None,
        blockers=tuple(
            blockers + ["no evaluated staging route fits the 20 GB cell ceiling"]
        ),
        rationale="No Sentinel-1 staging route is currently safe to authorise.",
    )


def illustrative_assumptions() -> StagingAssumptions:
    """SYNTHETIC placeholders for documentation and tests. Never measured.

    Replace every value with the first authorised HEAD/catalogue result before
    using an estimate as evidence.
    """
    return StagingAssumptions(
        archive_bytes=1_200_000_000,
        unpacked_product_bytes=2_400_000_000,
        needed_object_bytes=1_000_000_000,
        range_read_bytes=50_000_000,
        clipped_output_bytes=50_000_000,
        working_bytes=200_000_000,
        dem_bytes=100_000_000,
        orbit_bytes=10_000_000,
        safety_factor=1.25,
    )
