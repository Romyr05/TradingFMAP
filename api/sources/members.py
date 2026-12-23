import csv
from dataclasses import dataclass, field
from datetime import date

import httpx2

REPO = "https://raw.githubusercontent.com/fja05680/sp500/master/"
PERIODS_URL = REPO + "S%26P%20500%20Ticker%20Intervals.csv"
CHANGES_URL = REPO + "inputs/sp500_changes.csv"

# The source is a day late: prices show the new company under IR from 2 March 2020.
RENAME_DATES = {("IR", "TT"): date(2020, 3, 2)}

# Renames the source lacks: date, old ticker, new ticker.
# Under Armour's Class C shares took the ticker UA when Class A became UAA.
# Willis Towers Watson changed its ticker.
MISSING_RENAMES = [("2016-12-07", "UA.C", "UA"), ("2022-01-10", "WLTW", "WTW")]


@dataclass
class Period:
    """Time in the index under one ticker. `end` is the first day after it."""

    ticker: str
    name: str
    start: date
    end: date | None


@dataclass
class Company:
    periods: list[Period] = field(default_factory=list)


def download(url: str) -> list[dict]:
    response = httpx2.get(url, timeout=60).raise_for_status()
    return list(csv.DictReader(response.text.splitlines()))


def companies(
    period_rows: list[dict], change_rows: list[dict], since: date
) -> list[Company]:
    """Members since a date, with the periods before and after a rename joined."""
    periods = []
    for row in period_rows:
        end = date.fromisoformat(row["end_date"]) if row["end_date"] else None
        if end is None or end > since:
            start = date.fromisoformat(row["start_date"])
            periods.append(Period(row["ticker"], row["company"], start, end))

    renames = [
        (row["date"], row["related"], row["ticker"])
        for row in change_rows
        if (row["action"], row["reason"]) == ("add", "rename")
    ]
    tickers = {period.ticker for period in periods}
    renames += [rename for rename in MISSING_RENAMES if tickers >= set(rename[1:])]

    earlier = {}  # position of a period -> position of the one it continues
    for day, old, new in renames:
        when = date.fromisoformat(day)
        if when < since:
            continue
        after = next(p for p in periods if p.ticker == new and p.start == when)
        when = after.start = RENAME_DATES.get((old, new), when)
        before = next(
            p
            for p in periods
            if p.ticker == old and p.start < when and (p.end is None or p.end >= when)
        )
        if before.end != after.start:
            # Another company took the old ticker the same day, as with IR
            periods.append(Period(old, before.name, when, before.end))
            before.end = when
        earlier[id(after)] = before

    found = {}
    for period in sorted(periods, key=lambda p: p.start):
        first = period
        while id(first) in earlier:
            first = earlier[id(first)]
        found.setdefault(id(first), Company()).periods.append(period)
    return list(found.values())
