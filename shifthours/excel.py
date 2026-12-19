"""Payroll-ready workbook: Summary, Daily and Exceptions sheets."""
from __future__ import annotations

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from .daily import Day

HEAD = Font(bold=True, color="FFFFFF")
FILL = PatternFill("solid", fgColor="1F4E78")
FLAG = PatternFill("solid", fgColor="FCE4D6")


def _sheet(ws, header, rows, flag_col=None):
    ws.append(header)
    for c in ws[1]:
        c.font, c.fill = HEAD, FILL
    for r in rows:
        ws.append(r)
        if flag_col is not None and r[flag_col]:
            for c in ws[ws.max_row]:
                c.fill = FLAG
    for i, h in enumerate(header, 1):
        width = max([len(str(h))] + [len(str(r[i - 1])) for r in rows]) + 2
        ws.column_dimensions[get_column_letter(i)].width = min(width, 60)
    ws.freeze_panes = "A2"


def write_workbook(path, summary: list[dict], days: list[Day], exceptions: list[dict]) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    cols = list(summary[0].keys()) if summary else ["employee_id"]
    _sheet(ws, cols, [[r[c] for c in cols] for r in summary])
    n = len(summary) + 1
    if summary:  # totals row with live formulas so HR can edit and re-total
        ws.append(["TOTAL"] + [""] * 3 + [f"=SUM({get_column_letter(i)}2:{get_column_letter(i)}{n})"
                                          for i in range(5, len(cols) + 1)])
        for c in ws[ws.max_row]:
            c.font = Font(bold=True)
    _sheet(wb.create_sheet("Daily"),
           ["employee_id", "name", "date", "shift", "status", "first_in", "last_out", "worked_hours", "late_min",
            "early_leave_min", "ot_hours", "punches", "notes"],
           [[d.employee_id, d.name, d.day.isoformat(), d.shift, d.status,
             d.first_in.strftime("%Y-%m-%d %H:%M") if d.first_in else "",
             d.last_out.strftime("%Y-%m-%d %H:%M") if d.last_out else "", d.worked_hours, d.late_minutes,
             d.early_leave_minutes, d.ot_hours, d.punches, "; ".join(d.notes)] for d in days], flag_col=12)
    _sheet(wb.create_sheet("Exceptions"), ["employee_id", "date", "issue", "detail"],
           [[e["employee_id"], e["date"], e["issue"], e["detail"]] for e in exceptions])
    wb.save(path)
