#!/usr/bin/env python3
"""
TradingTimeCalc.py

Compute candle intervals that divide a trading session evenly.
- Times are 24-hour HH:MM.
- If end time <= start time, it's treated as crossing midnight (end on next day).
- Jupyter/Spyder-friendly: ignores hidden '-f <kernel.json>' arg.
- Loops until you answer "no" to the repeat prompt.
- After main calculation, optionally generate candle timestamps:
    user picks a timeframe (interval in minutes) and a group size (N candles),
    and every Nth candle's closing time is printed from start to end.
"""

from __future__ import annotations
import argparse
from datetime import datetime, timedelta
from typing import List, Tuple, Optional

FMT = "%H:%M"


def parse_time(t: str) -> datetime:
    try:
        return datetime.strptime(t, FMT)
    except ValueError as e:
        raise argparse.ArgumentTypeError(f"Invalid time '{t}'. Use HH:MM (24-hour).") from e


def minutes_between(start: datetime, end: datetime) -> int:
    base = datetime(2000, 1, 1, start.hour, start.minute)
    stop = datetime(2000, 1, 1, end.hour, end.minute)
    if stop <= base:
        stop += timedelta(days=1)
    return int((stop - base).total_seconds() // 60)


def divisors(n: int) -> List[int]:
    small, large = [], []
    i = 1
    while i * i <= n:
        if n % i == 0:
            small.append(i)
            if i != n // i:
                large.append(n // i)
        i += 1
    return sorted(small + large)


def classify_checks(total: int, checks: List[int]) -> Tuple[List[Tuple[int, int]], List[Tuple[int, float]]]:
    evens, unevens = [], []
    for c in checks:
        if c <= 0:
            continue
        if total % c == 0:
            evens.append((c, total // c))
        else:
            unevens.append((c, total / c))
    evens.sort(key=lambda x: x[0])
    unevens.sort(key=lambda x: x[0])
    return evens, unevens


def format_minutes(m: int) -> str:
    h = m // 60
    mm = m % 60
    return f"{h}h {mm:02d}m" if h else f"{mm}m"


def print_table(headers, rows):
    widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(str(cell)))

    def line():
        return "+" + "+".join("-" * (w + 2) for w in widths) + "+"

    def fmt_row(rowvals):
        return "| " + " | ".join(f"{str(val):<{widths[i]}}" for i, val in enumerate(rowvals)) + " |"

    print(line())
    print(fmt_row(headers))
    print(line())
    for r in rows:
        print(fmt_row(r))
    print(line())


def generate_candle_timestamps(
    start_dt: datetime,
    end_dt: datetime,
    total_minutes: int,
    timeframe_min: int,
    group_size: int,
    num_days: int = 1,
):
    """
    Print timestamps at every `group_size` candles of `timeframe_min` minutes each.

    - Day 1  : covers the original session (start_dt → end_dt).
    - Day 2+ : each subsequent day is an identical session window shifted by 24 h.
    - num_days: total number of trading days to show (1 = same day only).

    When a group step is larger than one session, the mark falls in a future
    session and is shown with the correct day offset and wall-clock time.
    """
    step_minutes  = timeframe_min * group_size       # minutes per group
    total_candles = total_minutes // timeframe_min   # full candles per session
    remainder     = total_minutes % timeframe_min    # leftover minutes

    print(f"\n📊 Candle Timestamp Generator")
    print(f"   Timeframe  : {timeframe_min} min")
    print(f"   Group size : {group_size} candle(s) per mark")
    print(f"   Step       : every {step_minutes} min  ({format_minutes(step_minutes)})")
    print(f"   Session    : {total_candles} full candle(s) per day", end="")
    if remainder:
        print(f" + {remainder} min leftover (not marked)")
    else:
        print()
    print(f"   Days shown : {num_days}")

    # Anchor Day-1 to a fixed Monday
    DAY0 = datetime(2000, 1, 3)   # Monday 2000-01-03
    session_start = DAY0 + timedelta(hours=start_dt.hour, minutes=start_dt.minute)
    session_len   = timedelta(minutes=total_minutes)

    # Build per-day session windows: (day_number, window_open, window_close)
    session_windows = []
    for d in range(num_days):
        w_start = session_start + timedelta(days=d)
        w_end   = w_start + session_len
        session_windows.append((d + 1, w_start, w_end))

    last_session_end = session_windows[-1][2]

    marks = []
    group_num = 1
    mark_time = session_start + timedelta(minutes=step_minutes)   # first mark

    while mark_time <= last_session_end:
        # Check if this mark falls inside any trading session window
        for day_num, w_start, w_end in session_windows:
            if w_start <= mark_time <= w_end:
                marks.append([group_num, group_num * group_size,
                               f"Day {day_num}", mark_time.strftime(FMT)])
                break
        group_num += 1
        mark_time += timedelta(minutes=step_minutes)

    if not marks:
        print("\n⚠️  No complete groups fit even across the extended days.")
        return

    print()
    print_table(
        ["Group #", f"Candle # (×{group_size})", "Trading Day", "Time (HH:MM)"],
        marks,
    )
    print(f"\n   Total marks printed: {len(marks)}")


def _ask_multiday_extension(
    start_dt: datetime,
    end_dt: datetime,
    total_minutes: int,
    timeframe_min: int,
    group_size: int,
) -> None:
    """
    Called when no marks fit within a single session.
    Asks the user whether to extend to next day or specify a number of days,
    then calls generate_candle_timestamps with the chosen day count.
    """
    step_minutes = timeframe_min * group_size
    print(f"\n⚠️  With {timeframe_min}-min candles in groups of {group_size}, "
          f"each mark occurs every {step_minutes} min ({format_minutes(step_minutes)}).")
    print(f"   The session is only {total_minutes} min long — "
          f"no mark falls within the same trading session.")
    print()
    print("   Options:")
    print("   1. Show for next 1 day  (Day 1 + Day 2)")
    print("   2. Enter number of days manually")
    print("   3. Cancel / go back")
    print()

    while True:
        choice = input("Your choice (1 / 2 / 3): ").strip()
        if choice == "1":
            num_days = 2
            break
        elif choice == "2":
            while True:
                raw = input("   Enter number of days to show: ").strip()
                try:
                    num_days = int(raw)
                    if num_days >= 1:
                        break
                    print("   ⚠️  Must be at least 1.")
                except ValueError:
                    print("   ⚠️  Please enter a whole number.")
            break
        elif choice == "3":
            print("   ↩ Cancelled.")
            return
        else:
            print("   ⚠️  Please enter 1, 2, or 3.")

    generate_candle_timestamps(
        start_dt, end_dt, total_minutes, timeframe_min, group_size, num_days
    )


def _filtered_argv(argv: Optional[List[str]]):
    import sys
    if argv is not None:
        args = argv
    else:
        args = sys.argv[1:]
    cleaned = []
    skip_next = False
    for a in args:
        if skip_next:
            skip_next = False
            continue
        if a == "-f":
            skip_next = True
            continue
        cleaned.append(a)
    return cleaned


def pick_timeframe_interactive(divisor_list: List[int]) -> int:
    """
    Show the user a numbered menu of available exact-divisor timeframes and
    let them pick one.  Also accepts a free-form integer entry.
    """
    print("\n📋 Available exact-divisor timeframes (minutes):")
    for idx, ivl in enumerate(divisor_list, start=1):
        print(f"   {idx:>3}. {ivl} min")
    print()

    while True:
        raw = input("Select timeframe — enter list number OR type a minute value directly: ").strip()
        if not raw:
            continue
        try:
            val = int(raw)
        except ValueError:
            print("   ⚠️  Please enter a whole number.")
            continue

        # If the value matches an index in the list
        if 1 <= val <= len(divisor_list):
            chosen = divisor_list[val - 1]
            print(f"   ✔ Selected timeframe: {chosen} min")
            return chosen

        # Otherwise treat it as a direct minute value
        if val > 0:
            print(f"   ✔ Using custom timeframe: {val} min")
            return val

        print("   ⚠️  Value must be > 0.")


def run_candle_timestamp_feature(start_dt: datetime, end_dt: datetime,
                                  total: int, divisor_list: List[int]):
    """Interactive sub-loop for the candle-timestamp feature."""
    while True:
        timeframe_min = pick_timeframe_interactive(divisor_list)

        while True:
            raw = input("Enter number of candles per group (N): ").strip()
            try:
                group_size = int(raw)
                if group_size <= 0:
                    raise ValueError
                break
            except ValueError:
                print("   ⚠️  Please enter a positive integer.")

        step_minutes  = timeframe_min * group_size
        total_candles = total // timeframe_min

        # Check if ANY mark fits in one session
        if step_minutes > total or total_candles == 0:
            # No mark fits within the session → offer multi-day extension
            _ask_multiday_extension(start_dt, end_dt, total, timeframe_min, group_size)
        else:
            generate_candle_timestamps(start_dt, end_dt, total, timeframe_min, group_size, num_days=1)

        again = input("\nGenerate timestamps with different settings? (yes/no): ").strip().lower()
        if again not in ("yes", "y"):
            break


def run_once(argv: Optional[List[str]] = None):
    argv = _filtered_argv(argv)
    parser = argparse.ArgumentParser(
        description="Compute candle intervals that evenly divide a trading session."
    )
    parser.add_argument("--start", type=str, help="Start time HH:MM (24h)")
    parser.add_argument("--end",   type=str, help="End time HH:MM (24h)")
    parser.add_argument(
        "--check", type=str,
        help="Comma-separated list of intervals (minutes) to test for even division"
    )
    args = parser.parse_args(argv)

    if args.start is None:
        args.start = input("Enter start time (HH:MM): ").strip()
    if args.end is None:
        args.end = input("Enter end time (HH:MM): ").strip()

    start_dt = parse_time(args.start)
    end_dt   = parse_time(args.end)
    total    = minutes_between(start_dt, end_dt)

    print(f"\nSession: {args.start} → {args.end}  (Total: {total} minutes = {format_minutes(total)})")

    d = divisors(total)
    rows = [[ivl, total // ivl] for ivl in d]
    print("\n✅ Intervals that divide the session exactly (all divisors):")
    print_table(["Interval (min)", "# Candles"], rows)

    if args.check:
        try:
            checks = [int(x.strip()) for x in args.check.split(",") if x.strip()]
        except ValueError:
            raise SystemExit("Error: --check must be a comma-separated list of integers.")
        evens, unevens = classify_checks(total, checks)
        if evens:
            print("\n✅ From your check list: divides evenly")
            print_table(["Interval (min)", "# Candles"], [[c, cnt] for c, cnt in evens])
        if unevens:
            print("\n❌ From your check list: does NOT divide evenly")
            print_table(["Interval (min)", "Candles (fractional)"], [[c, f"{cnt:.4f}"] for c, cnt in unevens])

    # ── NEW: Candle Timestamp Feature ──────────────────────────────────────────
    print()
    want_ts = input("Do you want to generate candle timestamps? (yes/no): ").strip().lower()
    if want_ts in ("yes", "y"):
        run_candle_timestamp_feature(start_dt, end_dt, total, d)
    # ──────────────────────────────────────────────────────────────────────────


def main(argv: Optional[List[str]] = None):
    while True:
        run_once(argv)
        again = input("\nDo you want to calculate again? (yes/no): ").strip().lower()
        if again not in ("yes", "y"):
            print("Exiting... Goodbye!")
            break
        argv = []


if __name__ == '__main__':
    main()
