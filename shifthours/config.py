"""Shifts, employees, holidays and payroll policy."""
from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from pathlib import Path

WEEKDAYS = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}


@dataclass(frozen=True)
class Shift:
    code: str
    start: time
    end: time
    grace_minutes: int = 10  # late / early-leave tolerance
    break_minutes: int = 60  # unpaid break deducted when a full span is worked
    full_day_hours: float = 8.0
    half_day_hours: float = 4.0

    @property
    def crosses_midnight(self) -> bool:
        return self.end <= self.start

    def bounds(self, day: date) -> tuple[datetime, datetime]:
        s = datetime.combine(day, self.start)
        e = datetime.combine(day + timedelta(days=1) if self.crosses_midnight else day, self.end)
        return s, e

    @property
    def scheduled_hours(self) -> float:
        s, e = self.bounds(date(2000, 1, 1))
        return (e - s).total_seconds() / 3600 - self.break_minutes / 60


@dataclass(frozen=True)
class Employee:
    id: str
    name: str
    shift: str
    weekly_off: tuple[int, ...] = (6,)


@dataclass
class Policy:
    double_tap_minutes: int = 3  # punches closer than this are one punch
    ot_after_minutes: int = 30  # overtime only counts beyond this much extra time
    ot_round_minutes: int = 30  # overtime is paid in whole blocks
    late_marks_per_half_day: int = 3  # every N late marks cost half a day (0 = off)
    window_before_hours: float = 4.0  # how early before shift start a punch still belongs to that day
    window_after_hours: float = 8.0  # how late after shift end
    holidays: set[date] = field(default_factory=set)


def _t(v: str) -> time:
    return datetime.strptime(v, "%H:%M").time()


def load_config(path) -> tuple[dict[str, Shift], Policy]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    shifts = {}
    for code, s in data["shifts"].items():
        shifts[code] = Shift(code, _t(s["start"]), _t(s["end"]),
                             **{k: s[k] for k in ("grace_minutes", "break_minutes", "full_day_hours", "half_day_hours")
                                if k in s})
    pol = dict(data.get("policy", {}))
    pol["holidays"] = {date.fromisoformat(d) for d in data.get("holidays", [])}
    return shifts, Policy(**pol)


def load_employees(path, shifts: dict[str, Shift]) -> dict[str, Employee]:
    out = {}
    with open(path, newline="", encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            if row["shift"] not in shifts:
                raise ValueError(f"employee {row['employee_id']}: unknown shift {row['shift']!r}")
            offs = tuple(WEEKDAYS[d.strip().lower()[:3]] for d in (row.get("weekly_off") or "sun").split("|") if d.strip())
            out[row["employee_id"].strip()] = Employee(row["employee_id"].strip(), row["name"].strip(), row["shift"], offs)
    return out
