"""End to end: punches + config -> daily records, summary, exceptions."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from .config import Employee, Policy, Shift
from .daily import Day, compute_period
from .punches import Punch, assign_days, drop_double_taps
from .summary import summarise


@dataclass
class Result:
    days: list[Day]
    summary: list[dict]
    exceptions: list[dict]
    double_taps: int


def run(punches: list[Punch], employees: dict[str, Employee], shifts: dict[str, Shift], policy: Policy,
        start: date, end: date) -> Result:
    kept, dropped = drop_double_taps(punches, policy.double_tap_minutes)
    days_map, unknown = assign_days(kept, employees, shifts, policy)
    days = compute_period(employees, shifts, days_map, start, end, policy)
    exceptions = []
    for d in days:
        if d.status == "missed_punch":
            exceptions.append({"employee_id": d.employee_id, "date": d.day.isoformat(), "issue": "missed punch",
                               "detail": f"{d.punches} punch(es); {'; '.join(d.notes)}"})
        elif d.status == "absent" and d.punches:
            exceptions.append({"employee_id": d.employee_id, "date": d.day.isoformat(), "issue": "short day",
                               "detail": "; ".join(d.notes)})
    for p in unknown:
        exceptions.append({"employee_id": p.employee_id, "date": p.at.date().isoformat(), "issue": "unknown employee",
                           "detail": f"punch at {p.at:%H:%M} for an ID not in the employee list"})
    outside = sorted({k for k in days_map if not start <= k[1] <= end})
    for emp_id, day in outside:
        exceptions.append({"employee_id": emp_id, "date": day.isoformat(), "issue": "outside period",
                           "detail": f"{len(days_map[(emp_id, day)])} punch(es) ignored"})
    return Result(days, summarise(days, policy), exceptions, dropped)
