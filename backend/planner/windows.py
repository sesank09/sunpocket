"""Minute-by-minute sunlight for every seat, reduced to usable windows.

Times are minutes after local midnight. Each minute is one sample, so windows
are sampled approximations, not a continuous physical guarantee.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from .geometry import CLEAR, NIGHT, classify
from .solar import sun_position, sunward_vector

SAMPLE_MINUTES = 1
BUFFER_MINUTES = 1
DAY_MINUTES = 1440


class UnsupportedDay(ValueError):
    """The local day does not have exactly 24 hours (a clock change)."""


def day_start_utc(day: date, tz_name: str) -> datetime:
    tz = ZoneInfo(tz_name)
    start = datetime.combine(day, time(), tz).astimezone(timezone.utc)
    end = datetime.combine(day + timedelta(days=1), time(), tz).astimezone(timezone.utc)
    if end - start != timedelta(days=1):
        raise UnsupportedDay("The clocks change on this date at this site, which is not supported.")
    return start


def compute_day(site: Mapping, day: date) -> dict:
    """Sun track and per-seat segments for one local day. This is the cached unit."""
    start = day_start_utc(day, site["timezone"])
    samples = []
    for minute in range(0, DAY_MINUTES, SAMPLE_MINUTES):
        sun = sun_position(start + timedelta(minutes=minute), site["latitude"], site["longitude"])
        samples.append((minute, sun, sunward_vector(*sun, site["northOrientationDeg"])))

    seats = {}
    for bench in site["benches"]:
        origin = (bench["x"], bench["y"], bench["seatZ"])
        seats[bench["id"]] = to_segments(
            (minute, *classify(origin, vector, site["buildings"])) for minute, _, vector in samples
        )

    daylight = [(minute, sun) for minute, sun, vector in samples if vector[2] > 0]
    return {
        "sun": {
            "minutes": [minute for minute, _ in daylight],
            "azimuth": [round(sun.azimuth, 3) for _, sun in daylight],
            "elevation": [round(sun.elevation, 3) for _, sun in daylight],
        },
        "seats": seats,
    }


def to_segments(samples: Iterable[tuple[int, str, str | None]]) -> list[dict]:
    """Run-length encode samples. ``start`` and ``end`` are the first and last sample, inclusive."""
    segments: list[dict] = []
    for minute, status, cause in samples:
        last = segments[-1] if segments else None
        if last and last["status"] == status and last["buildingId"] == cause:
            last["end"] = minute
        else:
            segments.append({"status": status, "buildingId": cause, "start": minute, "end": minute})
    return segments


def windows_where(segments: Sequence[Mapping], statuses: Iterable[str]) -> list[tuple[int, int]]:
    """Contiguous runs of the given statuses, trimmed by the buffer at both ends."""
    allowed = set(statuses)
    runs: list[list[int]] = []
    previous_allowed = False
    for seg in segments:
        ok = seg["status"] in allowed
        if ok and previous_allowed:
            runs[-1][1] = seg["end"]
        elif ok:
            runs.append([seg["start"], seg["end"]])
        previous_allowed = ok
    return [
        (a + BUFFER_MINUTES, b - BUFFER_MINUTES) for a, b in runs if b - BUFFER_MINUTES > a + BUFFER_MINUTES
    ]


def conservative_windows(segments: Sequence[Mapping]) -> list[tuple[int, int]]:
    """Windows that stay in sun even if every building has its maximum height."""
    return windows_where(segments, (CLEAR,))


def minutes_in_status(segments: Sequence[Mapping], status: str, start: int, end: int) -> int:
    """Whole minutes in [start, end] whose samples at both ends have this status."""
    return sum(max(0, min(end, b) - max(start, a)) for a, b in _runs(segments, status))


def _runs(segments: Sequence[Mapping], status: str) -> list[tuple[int, int]]:
    runs: list[tuple[int, int]] = []
    for seg in segments:
        if seg["status"] != status:
            continue
        if runs and runs[-1][1] + SAMPLE_MINUTES == seg["start"]:
            runs[-1] = (runs[-1][0], seg["end"])
        else:
            runs.append((seg["start"], seg["end"]))
    return runs


__all__ = [
    "NIGHT",
    "UnsupportedDay",
    "compute_day",
    "conservative_windows",
    "minutes_in_status",
    "to_segments",
    "windows_where",
]
