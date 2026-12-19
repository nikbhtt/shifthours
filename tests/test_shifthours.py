from datetime import date, datetime, time
from pathlib import Path

import pytest
from openpyxl import load_workbook

from shifthours.cli import main
from shifthours.config import Employee, Policy, Shift
from shifthours.daily import compute_day
from shifthours.pipeline import run
from shifthours.punches import Punch, assign_days, drop_double_taps, parse_ts

GEN = Shift("GEN", time(9, 30), time(18, 30), grace_minutes=10, break_minutes=60, full_day_hours=8, half_day_hours=4)
NIGHT = Shift("NIGHT", time(22, 0), time(6, 0), grace_minutes=10, break_minutes=30, full_day_hours=7.5,
              half_day_hours=4)
SHIFTS = {"GEN": GEN, "NIGHT": NIGHT}
ANITA = Employee("E01", "Anita", "GEN", (6,))
RAVI = Employee("E02", "Ravi", "NIGHT", (6,))
EMPS = {"E01": ANITA, "E02": RAVI}
WED = date(2026, 12, 16)
EX = Path(__file__).resolve().parent.parent / "examples"


def P(emp, ts, d=""):
    return Punch(emp, datetime.fromisoformat(ts), d)


def day(punches, emp=ANITA, shift=GEN, on=WED, policy=None):
    return compute_day(emp, shift, on, punches, policy or Policy())


def test_parse_ts_accepts_device_formats():
    assert parse_ts("16-12-2026 09:31:05") == datetime(2026, 12, 16, 9, 31, 5)
    assert parse_ts("2026-12-16 09:31") == datetime(2026, 12, 16, 9, 31)
    assert parse_ts("16/12/2026 18:02") == datetime(2026, 12, 16, 18, 2)
    with pytest.raises(ValueError):
        parse_ts("yesterday")


def test_double_taps_are_dropped_but_real_punches_kept():
    ps = [P("E01", "2026-12-16 09:30:00"), P("E01", "2026-12-16 09:31:30"), P("E01", "2026-12-16 18:30:00"),
          P("E02", "2026-12-16 09:31:00")]
    kept, dropped = drop_double_taps(ps, 3)
    assert dropped == 1
    assert [p.at.strftime("%H:%M") for p in kept if p.employee_id == "E01"] == ["09:30", "18:30"]


def test_in_then_out_within_window_is_not_a_double_tap():
    kept, dropped = drop_double_taps([P("E01", "2026-12-16 09:30", "in"), P("E01", "2026-12-16 09:31", "out")], 3)
    assert dropped == 0 and len(kept) == 2


def test_night_shift_punch_out_belongs_to_previous_day():
    ps = [P("E02", "2026-12-16 21:55"), P("E02", "2026-12-17 06:05")]
    days, unknown = assign_days(ps, EMPS, SHIFTS, Policy())
    assert unknown == []
    assert list(days) == [("E02", WED)]
    d = day(days[("E02", WED)], emp=RAVI, shift=NIGHT)
    assert d.status == "present" and d.worked_hours == pytest.approx(7.67, abs=0.01)


def test_full_day_with_break_deducted_and_no_overtime_below_threshold():
    d = day([P("E01", "2026-12-16 09:35"), P("E01", "2026-12-16 18:50")])
    assert d.status == "present"
    assert d.worked_hours == pytest.approx(8.25)  # 9h15 span - 1h break
    assert d.late_minutes == 0  # 5 min is inside the 10 min grace
    assert d.ot_hours == 0  # 15 extra minutes < 30 min threshold


def test_overtime_is_rounded_down_to_whole_blocks():
    d = day([P("E01", "2026-12-16 09:30"), P("E01", "2026-12-16 20:20")])
    assert d.worked_hours == pytest.approx(9.83, abs=0.01)
    assert d.ot_hours == 1.5  # 1h50 extra -> three 30 min blocks


def test_late_and_early_leave_beyond_grace_and_half_day():
    d = day([P("E01", "2026-12-16 10:05"), P("E01", "2026-12-16 16:00")])
    assert d.late_minutes == 35
    assert d.early_leave_minutes == 150
    assert d.status == "half_day"  # 5h55 span - 1h break = 4.9h


def test_lunch_punches_mean_break_is_not_deducted_twice():
    ps = [P("E01", "2026-12-16 09:30", "in"), P("E01", "2026-12-16 13:30", "out"),
          P("E01", "2026-12-16 14:00", "in"), P("E01", "2026-12-16 18:30", "out")]
    d = day(ps)
    assert d.worked_hours == 8.5 and d.status == "present"


def test_missing_out_punch_is_flagged_not_guessed():
    d = day([P("E01", "2026-12-16 09:30", "in"), P("E01", "2026-12-16 13:00", "in")])
    assert d.status == "missed_punch"
    d2 = day([P("E01", "2026-12-16 09:30")])
    assert d2.status == "missed_punch" and "single punch" in d2.notes[0]


def test_sunday_and_holiday_work_is_all_overtime():
    sun = date(2026, 12, 20)
    d = day([P("E01", "2026-12-20 10:00"), P("E01", "2026-12-20 15:10")], on=sun)
    assert d.status == "off_day_worked" and d.ot_hours == 4.0  # 5h10 span - 1h break = 4.17 -> 4.0
    hol = Policy(holidays={WED})
    assert day([], policy=hol).status == "holiday"
    assert day([], on=sun).status == "weekly_off"
    assert day([]).status == "absent"


def test_every_three_late_marks_cost_half_a_day_and_unknown_ids_are_reported():
    ps, start = [], date(2026, 12, 14)
    for i in range(5):  # Mon-Fri, all 20 min late, 8h10 worked
        ps += [P("E01", f"2026-12-{14 + i} 09:50"), P("E01", f"2026-12-{14 + i} 19:00")]
    ps.append(P("E99", "2026-12-15 09:00"))
    res = run(ps, {"E01": ANITA}, SHIFTS, Policy(), start, date(2026, 12, 20))
    row = res.summary[0]
    assert row["late_marks"] == 5 and row["late_deduction_days"] == 0.5
    assert row["present"] == 5 and row["weekly_off"] == 1 and row["absent"] == 1  # Sat has no punches
    assert row["payable_days"] == 5.5 and row["lop_days"] == 1.5
    assert any(e["issue"] == "unknown employee" and e["employee_id"] == "E99" for e in res.exceptions)


def test_cli_on_example_data_writes_workbook(tmp_path, capsys):
    out = tmp_path / "att.xlsx"
    assert main(["run", "--punches", str(EX / "punches.csv"), "--employees", str(EX / "employees.csv"),
                 "--config", str(EX / "config.json"), "--month", "2026-12", "-o", str(out),
                 "--csv-dir", str(tmp_path)]) == 0
    text = capsys.readouterr().out
    assert "10 employees" in text and "double taps dropped" in text
    wb = load_workbook(out)
    assert wb.sheetnames == ["Summary", "Daily", "Exceptions"]
    ws = wb["Summary"]
    assert ws.max_row == 12  # header + 10 employees + TOTAL
    assert ws.cell(ws.max_row, 1).value == "TOTAL"
    assert str(ws.cell(ws.max_row, 5).value).startswith("=SUM(")
    assert wb["Daily"].max_row == 1 + 10 * 31
    assert (tmp_path / "exceptions.csv").read_text().count("unknown employee") >= 1
