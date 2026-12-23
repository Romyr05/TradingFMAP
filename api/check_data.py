"""Milestone 1: is the free data good enough? Run with `uv run python check_data.py`.

Prints coverage only, never prices. Saves nothing.
"""

import csv
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import httpx2

from sources import alpaca
from sources.members import PERIODS_URL

START = date(2016, 1, 1)  # Alpaca's history begins in 2016
COVERED = 0.98  # share of trading days needed to count a member as covered
MAX_MISSING = 0.05  # agreed go/no-go limit

# SEC company numbers. The first group no longer trades under this name.
COMPANIES = {
    "ATVI": 718877,
    "TWTR": 1418091,
    "CELG": 816284,
    "TWX": 1105705,
    "XLNX": 743988,
    "CERN": 804753,
    "ALXN": 899866,
    "KSU": 54480,
    "AGN": 1578845,
    "RTN": 1047122,
    "WBA": 1618921,
    "AAPL": 320193,
    "AMZN": 1018724,
    "BRK.B": 1067983,
    "DIS": 1744489,
    "GE": 40545,
    "GOOGL": 1652044,
    "HD": 354950,
    "KO": 21344,
    "MCD": 63908,
    "META": 1326801,
    "TSLA": 1318605,
    "V": 1403161,
    "WMT": 104169,
    "XOM": 34088,
}
LABELS = {
    "sales": [
        "Revenues",
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "RevenueFromContractWithCustomerIncludingAssessedTax",
        "SalesRevenueNet",
        "SalesRevenueGoodsNet",
    ],
    "profit": ["NetIncomeLoss", "ProfitLoss"],
    "assets": ["Assets"],
    "liabilities": ["Liabilities"],
    "equity": [
        "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
        "StockholdersEquity",
    ],
    "profit per share": ["EarningsPerShareDiluted", "EarningsPerShareBasicAndDiluted"],
    "debt": [
        "LongTermDebt",
        "LongTermDebtNoncurrent",
        "LongTermDebtAndCapitalLeaseObligations",
    ],
}


def members_since(rows: list[dict], start: date, today: date) -> list[tuple]:
    """Membership periods as (ticker, first day, last day), cut to start..today."""
    periods = []
    for row in rows:
        first = max(date.fromisoformat(row["start_date"]), start)
        # end_date is the first day the ticker was no longer a member
        ended = row["end_date"]
        last = date.fromisoformat(ended) - timedelta(days=1) if ended else today
        if first <= last:
            periods.append((row["ticker"], first, last))
    return periods


def coverage(have: set[date], trading_days: list[date], first: date, last: date):
    """Share of trading days in the period that have a price. None if there are none."""
    wanted = [day for day in trading_days if first <= day <= last]
    return sum(day in have for day in wanted) / len(wanted) if wanted else None


def price_days(
    client: httpx2.Client, tickers: list[str], first: date, last: date
) -> dict[str, set[date]]:
    """Days with a price, under the exact ticker used on that day (`asof` of "-")."""
    days = defaultdict(set)
    for ticker, bar in alpaca.bars(client, tickers, first, last):
        days[ticker].add(date.fromisoformat(bar["t"][:10]))
    return days


def years_missing(facts: dict) -> dict[str, list[int]]:
    """For each item, the years with total assets but no value for that item."""
    years = {
        item: {
            int(fact["end"][:4])
            for label in labels
            for facts_in_unit in facts.get(label, {}).get("units", {}).values()
            for fact in facts_in_unit
            if fact["end"] >= "2016"
        }
        for item, labels in LABELS.items()
    }
    # Liabilities = assets - equity, when a company doesn't report the total
    years["liabilities"] |= years["assets"] & years["equity"]
    return {
        item: sorted(years["assets"] - found)
        for item, found in years.items()
        if years["assets"] - found
    }


def check_prices(client: httpx2.Client, periods: list[tuple], today: date) -> None:
    trading_days = sorted(price_days(client, ["SPY"], START, today)["SPY"])
    print(f"Trading days found: {len(trading_days)}, first {trading_days[0]}")

    tickers = sorted({period[0] for period in periods})
    years = range(START.year, today.year + 1)
    days = defaultdict(set)
    with ThreadPoolExecutor(alpaca.WORKERS) as pool:
        for found in pool.map(
            lambda year: price_days(
                client, tickers, date(year, 1, 1), min(date(year, 12, 31), today)
            ),
            years,
        ):
            for ticker, found_days in found.items():
                days[ticker] |= found_days
    results = [
        (ticker, first, last, share)
        for ticker, first, last in periods
        if (share := coverage(days[ticker], trading_days, first, last)) is not None
    ]

    for name, rows in [
        ("All members", results),
        ("Past members", [row for row in results if row[2] < today]),
    ]:
        gaps = [row for row in rows if row[3] < COVERED]
        missing = len(gaps) / len(rows)
        verdict = "OK" if missing <= MAX_MISSING else "TOO MANY"
        print(
            f"{name}: {len(gaps)} of {len(rows)} lack prices ({missing:.1%})", verdict
        )
    for ticker, start, end, share in sorted(results, key=lambda row: row[3]):
        if share < COVERED:
            print(f"  {ticker:6} {start} to {end}: {share:.0%} of days")


def check_corporate_actions(client: httpx2.Client, today: date) -> None:
    params = {
        "symbols": "AAPL,GE,KO,TSLA",
        "types": "forward_split,reverse_split,cash_dividend",
        "start": START.isoformat(),
        "end": today.isoformat(),
        "limit": 1000,
    }
    found = defaultdict(list)
    for page in alpaca.pages(client, "/v1/corporate-actions", params):
        for kind, actions in page["corporate_actions"].items():
            for action in actions:
                found[action["symbol"], kind].append(action["ex_date"])
    print("Splits and dividends (Apple split on 2020-08-31, GE on 2021-08-02):")
    for (ticker, kind), dates in sorted(found.items()):
        shown = ", ".join(dates) if "split" in kind else f"first {min(dates)}"
        print(f"  {ticker:5} {kind}: {len(dates)}, {shown}")


def check_financials(client: httpx2.Client) -> None:
    for ticker, cik in COMPANIES.items():
        url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010}.json"
        response = client.get(url).raise_for_status()
        body = response.json()
        facts = body["facts"]["us-gaap"]
        no_filed_date = sum(
            not fact.get("filed")
            for item in facts.values()
            for facts_in_unit in item["units"].values()
            for fact in facts_in_unit
        )
        gaps = "; ".join(
            f"{item} {years[0]}-{years[-1]} ({len(years)})"
            for item, years in years_missing(facts).items()
        )
        print(
            f"  {ticker:6} {body['entityName'][:28]:28} "
            f"no filed date: {no_filed_date}, missing: {gaps or 'nothing'}"
        )
        time.sleep(0.15)


def main() -> None:
    # Yesterday, because the free plan can't read the last 15 minutes
    today = date.today() - timedelta(days=1)
    with httpx2.Client(
        headers={"User-Agent": "tradevision-research/0.1"}, timeout=30
    ) as client:
        print("== S&P 500 members")
        text = client.get(PERIODS_URL).raise_for_status().text
        periods = members_since(list(csv.DictReader(text.splitlines())), START, today)
        past = sum(period[2] < today for period in periods)
        print(f"{len(periods)} membership periods since {START}, {past} ended")
        print("== SEC financials")
        check_financials(client)

    print("== Alpaca prices")
    with alpaca.connect() as client:
        check_prices(client, periods, today)
        check_corporate_actions(client, today)


if __name__ == "__main__":
    main()
