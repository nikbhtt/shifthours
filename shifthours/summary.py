"""Monthly payroll summary per employee."""
from __future__ import annotations

from collections import defaultdict

from .config import Policy
from .daily import Day


def summarise(days: list[Day], policy: Policy) -> list[dict]:
    by_emp: dict[str, list[Day]] = defaultdict(list)
    for d in days:
        by_emp[d.employee_id].append(d)
    rows = []
    for emp_id, ds in by_emp.items():
        count = lambda s: sum(d.status == s for d in ds)  # noqa: E731
        late_marks = sum(d.late_minutes > 0 for d in ds)
        late_deduction = (late_marks // policy.late_marks_per_half_day) * 0.5 if policy.late_marks_per_half_day else 0
        present, half = count("present"), count("half_day")
        paid_off = count("weekly_off") + count("holiday")
        worked_off = count("off_day_worked")
        payable = present + 0.5 * half + paid_off + worked_off - late_deduction
        rows.append({
            "employee_id": emp_id, "name": ds[0].name, "shift": ds[0].shift, "days": len(ds),
            "present": present, "half_day": half, "absent": count("absent"), "weekly_off": count("weekly_off"),
            "holiday": count("holiday"), "off_day_worked": worked_off, "missed_punch": count("missed_punch"),
            "late_marks": late_marks, "late_minutes": sum(d.late_minutes for d in ds),
            "late_deduction_days": late_deduction,
            "worked_hours": round(sum(d.worked_hours for d in ds), 2),
            "ot_hours": round(sum(d.ot_hours for d in ds), 2),
            "payable_days": payable,
            "lop_days": round(len(ds) - payable - count("missed_punch"), 2),
        })
    return sorted(rows, key=lambda r: r["employee_id"])
