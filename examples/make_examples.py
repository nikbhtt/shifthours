"""Write a month of synthetic biometric punches for a small factory and office (December 2026).

Includes the mess real exports have: double taps, forgotten punches, late arrivals, long days, night shifts
crossing midnight, someone working on a Sunday, an ID that isn't on the employee list, and a device that
records no IN/OUT direction. All names are made up. Run: python examples/make_examples.py
"""
from __future__ import annotations

import csv
import random
from datetime import date, datetime, time, timedelta
from pathlib import Path

EMPLOYEES = [
    ("E01", "Anita Rao", "GEN", "sun"), ("E02", "Vikram Shah", "GEN", "sun"), ("E03", "Pooja Nair", "GEN", "sat|sun"),
    ("E04", "Rahul Verma", "GEN", "sun"), ("E05", "Sunita Devi", "EARLY", "sun"), ("E06", "Mohan Lal", "EARLY", "sun"),
    ("E07", "Imran Khan", "EARLY", "mon"), ("E08", "Deepak Yadav", "NIGHT", "sun"), ("E09", "Ravi Kumar", "NIGHT", "sun"),
    ("E10", "Kavita Joshi", "GEN", "sun"),
]
SHIFTS = {"GEN": (time(9, 30), 9 * 60), "EARLY": (time(6, 0), 8 * 60), "NIGHT": (time(22, 0), 8 * 60)}
OFF = {"mon": 0, "sat": 5, "sun": 6}
HOLIDAY = date(2026, 12, 25)
HABITS = {  # (late chance, overtime chance, forgets a punch chance, absent chance)
    "E01": (0.03, 0.05, 0.0, 0.02), "E02": (0.35, 0.05, 0.05, 0.03), "E03": (0.05, 0.4, 0.0, 0.0),
    "E04": (0.1, 0.1, 0.15, 0.08), "E05": (0.02, 0.3, 0.0, 0.02), "E06": (0.2, 0.0, 0.0, 0.1),
    "E07": (0.05, 0.2, 0.05, 0.0), "E08": (0.1, 0.25, 0.05, 0.03), "E09": (0.05, 0.1, 0.0, 0.05),
    "E10": (0.05, 0.0, 0.0, 0.0),
}


def main(dest: str | Path = Path(__file__).parent, seed: int = 5) -> None:
    dest = Path(dest)
    rng = random.Random(seed)
    with open(dest / "employees.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["employee_id", "name", "shift", "weekly_off"])
        w.writerows(EMPLOYEES)
    rows = []
    for emp_id, _, shift, off in EMPLOYEES:
        late_p, ot_p, forget_p, absent_p = HABITS[emp_id]
        start, length = SHIFTS[shift]
        offs = {OFF[o] for o in off.split("|")}
        for day_no in range(1, 32):
            d = date(2026, 12, day_no)
            if d.weekday() in offs or d == HOLIDAY:
                if emp_id == "E03" and d == date(2026, 12, 12):  # Saturday stock-take
                    rows += [(emp_id, datetime(2026, 12, 12, 10, 2), ""), (emp_id, datetime(2026, 12, 12, 15, 40), "")]
                continue
            if rng.random() < absent_p:
                continue
            s = datetime.combine(d, start)
            arrive = s + timedelta(minutes=rng.randint(12, 55) if rng.random() < late_p else rng.randint(-15, 5))
            leave = s + timedelta(minutes=length + (rng.randint(60, 180) if rng.random() < ot_p else rng.randint(0, 15)))
            punches = [arrive, leave]
            if rng.random() < 0.1:  # finger slipped: the device read twice
                punches.append(arrive + timedelta(seconds=rng.randint(20, 90)))
            if rng.random() < forget_p:
                punches.remove(leave)  # forgot to punch out
            for p in punches:
                rows.append((emp_id, p, ""))
    rows += [("E99", datetime(2026, 12, 8, 9, 31), ""), ("E99", datetime(2026, 12, 8, 18, 40), "")]  # contractor
    rng.shuffle(rows)  # devices export in sync order, not time order
    with open(dest / "punches.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["employee_id", "timestamp", "direction"])
        for emp_id, at, direction in rows:
            w.writerow([emp_id, at.strftime("%d-%m-%Y %H:%M:%S"), direction])


if __name__ == "__main__":
    main()
