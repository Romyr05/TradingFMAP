import csv
import time
from dataclasses import dataclass, field
from datetime import date
from itertools import pairwise

import httpx2

TRIES = 5

# One fixed version of the list, so every run gives the same history. To update, read
# the changes since, put the newest commit here and run jobs.load_prices again.
VERSION = "6dbde3d1160add8a45ce407d226929854229f8c9"  # 2026-12-24
REPO = f"https://raw.githubusercontent.com/fja05680/sp500/{VERSION}/"
PERIODS_URL = REPO + "S%26P%20500%20Ticker%20Intervals.csv"
CHANGES_URL = REPO + "inputs/sp500_changes.csv"

# The source is a day late: prices show the new company under IR from 2 March 2020.
RENAME_DATES = {("IR", "TT"): date(2020, 3, 2)}

# Renames the source lacks: date, old ticker, new ticker.
# Under Armour's Class C shares took the ticker UA when Class A became UAA.
# Willis Towers Watson changed its ticker.
MISSING_RENAMES = [("2016-12-07", "UA.C", "UA"), ("2022-01-10", "WLTW", "WTW")]

# Companies that left the index and came back: ticker, day they came back.
# Listed by hand, because a returning ticker can also be another company, as with SNDK.
REJOINED = [
    ("EQT", "2022-10-03"),
    ("PCG", "2022-10-03"),
    ("FSLR", "2022-12-19"),
    ("ILMN", "2026-09-21"),
]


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

    def memberships(self) -> list[tuple[date, date | None]]:
        """(start, end) of each time in the index. A rename doesn't end one."""
        starts, ends = [self.periods[0].start], []
        for before, after in pairwise(self.periods):
            if before.end != after.start:
                ends.append(before.end)
                starts.append(after.start)
        return list(zip(starts, [*ends, self.periods[-1].end], strict=True))


def download(url: str) -> list[dict]:
    """One CSV file, tried again if the network or GitHub has a brief problem."""
    for attempt in range(1, TRIES + 1):
        try:
            response = httpx2.get(url, timeout=60).raise_for_status()
            return list(csv.DictReader(response.text.splitlines()))
        except httpx2.TransportError:
            if attempt == TRIES:
                raise
        except httpx2.HTTPStatusError as error:
            status = error.response.status_code
            temporary = status == 429 or status >= 500
            if attempt == TRIES or not temporary:
                raise
        time.sleep(2**attempt)


def companies(
    period_rows: list[dict], change_rows: list[dict], since: date
) -> list[Company]:
    """Members since a date, with the periods of a renamed or returning company joined."""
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

    for after in periods:
        if (after.ticker, str(after.start)) in REJOINED:
            earlier[id(after)] = max(
                (p for p in periods if p.ticker == after.ticker and p is not after),
                key=lambda p: p.start,
            )

    found = {}
    for period in sorted(periods, key=lambda p: p.start):
        first = period
        while id(first) in earlier:
            first = earlier[id(first)]
        found.setdefault(id(first), Company()).periods.append(period)
    return list(found.values())
