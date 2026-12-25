"""SEC company numbers (CIK), which the financials are looked up by.

A number survives renames, but a company gets a new one when it moves under a new parent
company, as Disney did in 2019. Share classes such as GOOG and GOOGL have the same one.

The list was matched on 2026-12-25 by ticker and name, then checked against the dates of
each number's reports. To add a company, search for it on sec.gov/edgar/search.
"""

import csv
from collections import defaultdict
from datetime import date
from itertools import combinations
from pathlib import Path

from sources.members import Company

FILE = Path(__file__).with_name("sec_numbers.csv")


def numbers(companies: list[Company]) -> list[list[tuple[int, date | None]]]:
    """Each company's (number, end), oldest first and in the same order as `companies`.

    `end` is the first day reports under that number are no longer this company's.
    """
    listed = defaultdict(list)
    with FILE.open() as file:
        for row in csv.DictReader(file):
            end = date.fromisoformat(row["end_date"]) if row["end_date"] else None
            key = row["ticker"], date.fromisoformat(row["joined"])
            listed[key].append((int(row["cik"]), end))
    # The first ticker and day never change, unlike the latest ones
    return [listed[c.periods[0].ticker, c.periods[0].start] for c in companies]


def maybe_same(
    companies: list[Company], found: list[list[tuple[int, date | None]]]
) -> list[tuple[str, str]]:
    """Tickers of companies with the same number, one joining after the other left.

    They may be one company that came back. Share classes are members together.
    """
    pairs = []
    ordered = sorted(
        zip(companies, found, strict=True), key=lambda pair: pair[0].periods[0].start
    )
    for (first, a), (second, b) in combinations(ordered, 2):
        left = first.periods[-1].end
        same = {cik for cik, _ in a} & {cik for cik, _ in b}
        if same and left and left <= second.periods[0].start:
            pairs.append((first.periods[-1].ticker, second.periods[0].ticker))
    return pairs
