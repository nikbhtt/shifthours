"""shifthours run --punches punches.csv --employees employees.csv --config config.json --month 2026-12 -o out.xlsx"""
from __future__ import annotations

import argparse
import calendar
import csv
from datetime import date
from pathlib import Path

from . import __version__
from .config import load_config, load_employees
from .excel import write_workbook
from .pipeline import run
from .punches import read_punches


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="shifthours", description="Biometric punches to payroll-ready hours.")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--punches", required=True)
    r.add_argument("--employees", required=True)
    r.add_argument("--config", required=True)
    r.add_argument("--month", required=True, help="YYYY-MM")
    r.add_argument("-o", "--output", default="attendance.xlsx")
    r.add_argument("--csv-dir", help="also write summary.csv and exceptions.csv here")
    a = p.parse_args(argv)

    shifts, policy = load_config(a.config)
    employees = load_employees(a.employees, shifts)
    y, m = map(int, a.month.split("-"))
    start, end = date(y, m, 1), date(y, m, calendar.monthrange(y, m)[1])
    res = run(read_punches(a.punches), employees, shifts, policy, start, end)
    write_workbook(a.output, res.summary, res.days, res.exceptions)
    if a.csv_dir:
        out = Path(a.csv_dir)
        out.mkdir(parents=True, exist_ok=True)
        for name, rows in (("summary.csv", res.summary), ("exceptions.csv", res.exceptions)):
            with open(out / name, "w", newline="", encoding="utf-8") as fh:
                if rows:
                    w = csv.DictWriter(fh, list(rows[0].keys()))
                    w.writeheader()
                    w.writerows(rows)
    print(f"{len(employees)} employees, {start:%b %Y}: {sum(r['ot_hours'] for r in res.summary):g} OT hours, "
          f"{sum(r['missed_punch'] for r in res.summary)} missed punches, {res.double_taps} double taps dropped, "
          f"{len(res.exceptions)} exceptions")
    print(f"{'id':<6}{'name':<16}{'payable':>8}{'LOP':>6}{'late':>6}{'OT h':>7}{'missed':>8}")
    for row in res.summary:
        print(f"{row['employee_id']:<6}{row['name']:<16}{row['payable_days']:>8g}{row['lop_days']:>6g}"
              f"{row['late_marks']:>6}{row['ot_hours']:>7g}{row['missed_punch']:>8}")
    print(f"wrote {a.output}")
    return 0
