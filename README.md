# shifthours

Turn a month of raw biometric attendance punches into payroll-ready numbers: payable days, loss-of-pay days,
late marks, overtime hours, and a list of the days HR has to fix by hand. Output is an Excel workbook
(Summary, Daily, Exceptions) plus optional CSVs.

Most small offices, factories and clinics export punches from an eSSL / ZKTeco style device as a flat CSV
and then spend two days at month end working it out in Excel. The hard parts are always the same:
people tap twice, night shifts cross midnight, someone forgets to punch out, Sunday work is overtime,
and "3 lates = half day" is applied by hand. shifthours does those rules in code, the same way every month.

## What it handles

| Problem in the raw export | What shifthours does |
| --- | --- |
| Double taps (two punches within seconds) | Merged into one punch (window is configurable, default 3 min) |
| Night shift 22:00 to 06:00 | The 06:05 punch is assigned to the previous day's shift, not counted as a new day |
| No IN/OUT direction from the device | Punches are paired in time order; direction is used when present |
| Forgotten punch-out, single punch | Day is marked `missed_punch` and listed in Exceptions. It is never guessed |
| Lunch break | Deducted once for a single in/out span; not deducted again when the person punched out for lunch |
| Late arrival / early leave | Counted only beyond the shift's grace minutes |
| Overtime | Only after a threshold (default 30 min) and paid in whole blocks (default 30 min), rounded down |
| Work on weekly off or holiday | Status `off_day_worked`; all hours count as overtime |
| Late marks policy | Every N late marks (default 3) cost half a payable day |
| Punch for an ID not on the employee list | Reported as `unknown employee` instead of being dropped silently |

## Quick start

```bash
pip install -e ".[dev]"
python examples/make_examples.py          # 10 made-up employees, December 2026
shifthours run --punches examples/punches.csv --employees examples/employees.csv \
  --config examples/config.json --month 2026-12 -o attendance.xlsx --csv-dir out
```

Real output on the example data:

```
10 employees, Dec 2026: 62.5 OT hours, 8 missed punches, 25 double taps dropped, 10 exceptions
id    name             payable   LOP  late   OT h  missed
E01   Anita Rao             30     1     0      0       0
E02   Vikram Shah           23     5     8      5       3
E03   Pooja Nair            29     2     3   21.5       0
E04   Rahul Verma           25     1     3    5.5       5
E05   Sunita Devi           29     2     1   10.5       0
E06   Mohan Lal           25.5   5.5     8      0       0
E07   Imran Khan            30     1     1     12       0
E08   Deepak Yadav        26.5   4.5     2    6.5       0
E09   Ravi Kumar            27     4     2    1.5       0
E10   Kavita Joshi          30     1     1      0       0
wrote attendance.xlsx
```

The example data is generated (seeded, so it is the same every run): no real people or company data.

## Inputs

`punches.csv` (timestamps as `YYYY-MM-DD HH:MM[:SS]`, `DD-MM-YYYY HH:MM[:SS]` or `DD/MM/YYYY HH:MM[:SS]`;
`direction` may be empty, `in`/`out`, `I`/`O`):

```
employee_id,timestamp,direction
E07,23-12-2026 14:08:00,
```

`employees.csv`: `employee_id,name,shift,weekly_off` where `weekly_off` is like `sun` or `sat|sun`.

`config.json`: shifts, policy and holidays.

```json
{
  "shifts": {
    "GEN":   {"start": "09:30", "end": "18:30", "grace_minutes": 10, "break_minutes": 60, "full_day_hours": 8, "half_day_hours": 4},
    "NIGHT": {"start": "22:00", "end": "06:00", "grace_minutes": 10, "break_minutes": 30, "full_day_hours": 7.5, "half_day_hours": 4}
  },
  "policy": {"double_tap_minutes": 3, "ot_after_minutes": 30, "ot_round_minutes": 30, "late_marks_per_half_day": 3},
  "holidays": ["2026-12-25"]
}
```

## How a day is decided

1. Punches are grouped to the shift day whose window (4 h before start to 8 h after end) contains them,
   choosing the day whose shift midpoint is nearest.
2. Worked hours = sum of in/out pairs, minus the unpaid break when there was only one long pair.
3. `present` if worked >= full-day hours, `half_day` if >= half-day hours, otherwise `absent` (and listed as a short day).
4. Odd or unmatched punches give `missed_punch`: the day is neither paid nor counted as LOP until HR regularises it.

Monthly summary: `payable = present + 0.5 x half_day + weekly_off + holiday + off_day_worked - late deduction`,
`LOP = days - payable - missed_punch days`.

## Workbook

* **Summary**: one row per employee with every count above, plus a TOTAL row built from `=SUM()` formulas
  so the numbers stay live if HR edits a cell.
* **Daily**: one row per employee per day (first in, last out, worked hours, late, early, OT, notes); rows with notes are highlighted.
* **Exceptions**: missed punches, short days, unknown IDs and punches outside the month.

## Tests

```bash
pytest -q   # 12 tests
```

They cover timestamp formats, double taps, night shifts across midnight, break handling, OT threshold and rounding,
late/early with grace, missed punches, weekly off and holiday work, the late-mark deduction, unknown IDs, and an
end-to-end CLI run that opens the workbook and checks the sheets and formulas.

## Limits

* One shift per employee per month (no rosters yet).
* No statutory payroll maths (PF, ESI, tax): this produces the hours and days that payroll software takes as input.

MIT licence.
