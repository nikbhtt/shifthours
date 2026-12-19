"""Read raw punches, drop double taps, and assign each punch to the shift day it belongs to."""
from __future__ import annotations

import csv
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from .config import Employee, Policy, Shift

FORMATS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%d-%m-%Y %H:%M:%S", "%d-%m-%Y %H:%M", "%d/%m/%Y %H:%M:%S",
           "%d/%m/%Y %H:%M")


@dataclass(frozen=True)
class Punch:
    employee_id: str
    at: datetime
    direction: str = ""  # "in", "out" or "" when the device doesn't say


def parse_ts(value: str) -> datetime:
    value = value.strip()
    for fmt in FORMATS:
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    raise ValueError(f"unrecognised timestamp {value!r}")


def read_punches(path) -> list[Punch]:
    out = []
    with open(path, newline="", encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            d = (row.get("direction") or "").strip().lower()
            d = {"i": "in", "in": "in", "o": "out", "out": "out", "check-in": "in", "check-out": "out"}.get(d, "")
            out.append(Punch(row["employee_id"].strip(), parse_ts(row["timestamp"]), d))
    return out


def drop_double_taps(punches: list[Punch], minutes: int) -> tuple[list[Punch], int]:
    kept: list[Punch] = []
    dropped = 0
    for p in sorted(punches, key=lambda p: (p.employee_id, p.at)):
        last = kept[-1] if kept else None
        if last and last.employee_id == p.employee_id and p.at - last.at < timedelta(minutes=minutes) \
                and (not p.direction or p.direction == last.direction):
            dropped += 1
            continue
        kept.append(p)
    return kept, dropped


def assign_days(punches: list[Punch], employees: dict[str, Employee], shifts: dict[str, Shift], policy: Policy):
    """Group punches by (employee, shift day). A 02:00 punch on a night shift belongs to the previous day."""
    days: dict[tuple[str, date], list[Punch]] = defaultdict(list)
    unknown: list[Punch] = []
    before = timedelta(hours=policy.window_before_hours)
    after = timedelta(hours=policy.window_after_hours)
    for p in punches:
        emp = employees.get(p.employee_id)
        if emp is None:
            unknown.append(p)
            continue
        shift = shifts[emp.shift]
        best = None
        for d in (p.at.date() - timedelta(days=1), p.at.date()):
            s, e = shift.bounds(d)
            if s - before <= p.at <= e + after:
                mid = s + (e - s) / 2
                dist = abs((p.at - mid).total_seconds())
                if best is None or dist < best[0]:
                    best = (dist, d)
        days[(p.employee_id, best[1] if best else p.at.date())].append(p)
    return days, unknown
