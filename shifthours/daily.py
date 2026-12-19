"""Turn each employee-day of punches into worked hours, status, late marks and overtime."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from .config import Employee, Policy, Shift
from .punches import Punch


@dataclass
class Day:
    employee_id: str
    name: str
    day: date
    shift: str
    status: str  # present, half_day, absent, weekly_off, holiday, off_day_worked, missed_punch
    first_in: datetime | None = None
    last_out: datetime | None = None
    worked_hours: float = 0.0
    late_minutes: int = 0
    early_leave_minutes: int = 0
    ot_hours: float = 0.0
    punches: int = 0
    notes: list[str] = field(default_factory=list)


def _pairs(punches: list[Punch]) -> tuple[list[tuple[datetime, datetime]], bool]:
    """In/out pairs. Uses the device's direction when present, otherwise alternates. Returns (pairs, complete)."""
    ps = sorted(punches, key=lambda p: p.at)
    if all(p.direction for p in ps):
        pairs, open_in, ok = [], None, True
        for p in ps:
            if p.direction == "in":
                if open_in is not None:
                    ok = False  # two INs in a row: an OUT is missing
                open_in = p.at
            elif open_in is None:
                ok = False  # OUT without IN
            else:
                pairs.append((open_in, p.at))
                open_in = None
        return pairs, ok and open_in is None
    times = [p.at for p in ps]
    return list(zip(times[::2], times[1::2])), len(times) % 2 == 0


def _round_down(hours: float, block_minutes: int) -> float:
    if block_minutes <= 0:
        return round(hours, 2)
    blocks = int(hours * 60 // block_minutes)
    return blocks * block_minutes / 60


def compute_day(emp: Employee, shift: Shift, day: date, punches: list[Punch], policy: Policy) -> Day:
    off = day.weekday() in emp.weekly_off
    holiday = day in policy.holidays
    d = Day(emp.id, emp.name, day, shift.code, "absent", punches=len(punches))
    if not punches:
        d.status = "holiday" if holiday else "weekly_off" if off else "absent"
        return d
    pairs, complete = _pairs(punches)
    times = sorted(p.at for p in punches)
    d.first_in, d.last_out = times[0], (times[-1] if len(times) > 1 else None)
    if not complete or not pairs:
        d.status = "missed_punch"
        d.notes.append("odd or unmatched punches: needs regularisation" if pairs else "single punch: needs regularisation")
        if pairs:  # best effort: count matched pairs only, flag for HR
            d.worked_hours = round(sum((b - a).total_seconds() for a, b in pairs) / 3600, 2)
        return d
    span = sum((b - a).total_seconds() for a, b in pairs) / 3600
    s, e = shift.bounds(day)
    took_break = len(pairs) > 1  # punched out and back in: the break is already outside the pairs
    worked = span if took_break else max(0.0, span - (shift.break_minutes / 60 if span > shift.half_day_hours + 1 else 0))
    d.worked_hours = round(worked, 2)
    if off or holiday:
        d.status = "off_day_worked"
        d.ot_hours = _round_down(worked, policy.ot_round_minutes)
        d.notes.append("worked on a " + ("holiday" if holiday else "weekly off") + ": all hours are overtime")
        return d
    late = (d.first_in - s).total_seconds() / 60
    if late > shift.grace_minutes:
        d.late_minutes = int(late)
    early = (e - pairs[-1][1]).total_seconds() / 60
    if early > shift.grace_minutes:
        d.early_leave_minutes = int(early)
    if worked >= shift.full_day_hours:
        d.status = "present"
    elif worked >= shift.half_day_hours:
        d.status = "half_day"
    else:
        d.status = "absent"
        d.notes.append(f"only {worked:.1f}h worked")
    extra = worked - shift.scheduled_hours
    if extra * 60 >= policy.ot_after_minutes:
        d.ot_hours = _round_down(extra, policy.ot_round_minutes)
    return d


def compute_period(employees: dict[str, Employee], shifts: dict[str, Shift], days_map, start: date, end: date,
                   policy: Policy) -> list[Day]:
    out = []
    for emp in sorted(employees.values(), key=lambda e: e.id):
        cur = start
        while cur <= end:
            out.append(compute_day(emp, shifts[emp.shift], cur, days_map.get((emp.id, cur), []), policy))
            cur += timedelta(days=1)
    return out
