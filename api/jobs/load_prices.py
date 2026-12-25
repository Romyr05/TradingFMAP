"""Download S&P 500 members and their prices since 2016 into the database.

Run with `uv run python -m jobs.load_prices`. Running it again updates, never
duplicates.
"""

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from itertools import zip_longest
from math import log

import pandas as pd
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from db import engine
from models import (
    CorporateAction,
    DailyPrice,
    IndexMember,
    SecNumber,
    Security,
    Ticker,
)
from returns import daily_returns
from sources import alpaca, corrections, members, sec

START = date(2016, 1, 1)
BEFORE = timedelta(days=400)  # the 12-month trend needs prices from before joining
AFTER = timedelta(days=45)  # a stock may be held until the next monthly trade
DAY = timedelta(days=1)
WEEK = timedelta(days=7)
MONTH = timedelta(days=30)
JUMP = 0.2  # overnight move worth a look
FEWEST = 0.9  # share of the saved actions a new download must have


def save_companies(session: Session, companies: list[members.Company]) -> list[int]:
    """Save each company and return its security ID, in the same order.

    The member list decides who is who. A security it no longer has is deleted, such as
    the second half of a company that is now one. Its prices load again with the first.
    """
    saved = {
        (t.ticker, t.start_date): t.security_id for t in session.scalars(select(Ticker))
    }
    session.execute(delete(Ticker))
    session.execute(delete(IndexMember))
    session.execute(delete(SecNumber))
    numbers = sec.numbers(companies)
    ids = []
    for company, company_numbers in zip(companies, numbers, strict=True):
        keys = [(period.ticker, period.start) for period in company.periods]
        name = company.periods[-1].name
        security_id = next((saved[key] for key in keys if key in saved), None)
        if security_id is None:
            security = Security(name=name)
            session.add(security)
            session.flush()
            security_id = security.id
        else:
            session.get(Security, security_id).name = name
        for period in company.periods:
            session.add(
                Ticker(
                    security_id=security_id,
                    ticker=period.ticker,
                    start_date=period.start,
                    end_date=period.end,
                )
            )
        for start, end in company.memberships():
            session.add(
                IndexMember(security_id=security_id, start_date=start, end_date=end)
            )
        for cik, end in company_numbers:
            session.add(SecNumber(security_id=security_id, cik=cik, end_date=end))
        if not company_numbers:
            print(f"No SEC number: {company.periods[0].ticker}, {name}")
        ids.append(security_id)
    if len(set(ids)) < len(ids):
        raise SystemExit("One saved company is now two. Load into an empty database")

    for left, joined in sec.maybe_same(companies, numbers):
        print(f"Same SEC number, maybe one company: {left} left, {joined} joined")

    gone = set(saved.values()) - set(ids)
    if gone:
        print(f"Deleting {len(gone)} securities the member list no longer has")
        for model in (DailyPrice, CorporateAction):
            session.execute(delete(model).where(model.security_id.in_(gone)))
        session.execute(delete(Security).where(Security.id.in_(gone)))
    return ids


def price_windows(
    companies: list[members.Company],
    ids: list[int],
    today: date,
    before: timedelta = timedelta(0),
) -> dict[str, list[tuple[date, date, int]]]:
    """For each ticker: (first day, last day, security) it stands for.

    `before` starts each company's first window that much earlier.
    """
    starts = defaultdict(list)
    for company in companies:
        for period in company.periods:
            starts[period.ticker].append(period.start)

    windows = defaultdict(list)
    for company, security_id in zip(companies, ids, strict=True):
        for period, following in zip_longest(company.periods, company.periods[1:]):
            last = period.end - DAY if period.end else today
            # The ticker is free until the next member with it starts
            later = [start for start in starts[period.ticker] if start > period.start]
            free = min([today, *(start - DAY for start in later)])
            if following and following.ticker == period.ticker:
                last = free  # left and came back, and kept trading in between
            elif not following and period.end:
                last = min(last + AFTER, free)
            first = period.start
            if period is company.periods[0]:
                first -= before
            windows[period.ticker].append((max(first, START), last, security_id))
    return windows


def save_prices(rows: list[tuple]) -> None:
    connection = engine.raw_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "CREATE TEMP TABLE new (LIKE daily_prices) ON COMMIT DROP",
            )
            with cursor.copy("COPY new FROM STDIN") as copy:
                for row in rows:
                    copy.write_row(row)
            cursor.execute(
                "INSERT INTO daily_prices SELECT * FROM new "
                "ON CONFLICT (security_id, date) DO UPDATE SET "
                "open = excluded.open, high = excluded.high, low = excluded.low, "
                "close = excluded.close, volume = excluded.volume"
            )
        connection.commit()
    finally:
        connection.close()


def price_row(security_id: int, bar: dict) -> tuple:
    day = bar["t"][:10]
    return security_id, day, bar["o"], bar["h"], bar["l"], bar["c"], int(bar["v"])


def load_prices(client, companies, ids, windows, today: date) -> None:
    def member_days(year: int) -> list[tuple]:
        first, last = date(year, 1, 1), min(date(year, 12, 31), today)
        return [
            price_row(security_id, bar)
            for ticker, bar in alpaca.official_bars(
                client, sorted(windows), first, last
            )
            for start, end, security_id in windows[ticker]
            # Alpaca fills some days without trades with the last price
            if bar["v"] and start <= date.fromisoformat(bar["t"][:10]) <= end
        ]

    def days_before_joining(item) -> list[tuple]:
        company, security_id = item
        joined = company.periods[0].start
        first, last = max(joined - BEFORE, START), joined - timedelta(days=1)
        if first > last:
            return []
        ticker = company.periods[0].ticker
        found = [
            bar
            for _, bar in alpaca.official_bars(client, [ticker], first, last, joined)
        ]
        others = [
            (start, end)
            for start, end, other in windows[ticker]
            if other != security_id
        ]
        if any(start <= last and end >= first for start, end in others):
            # Another member had this ticker. Its prices are not this company's
            theirs = [
                bar
                for _, bar in alpaca.official_bars(client, [ticker], first, last)
                if any(a <= date.fromisoformat(bar["t"][:10]) <= b for a, b in others)
            ]
            found = [bar for bar in found if bar not in theirs]
        return [price_row(security_id, bar) for bar in found if bar["v"]]

    with ThreadPoolExecutor(alpaca.WORKERS) as pool:
        for rows in pool.map(member_days, range(START.year, today.year + 1)):
            save_prices(rows)
        before = pool.map(days_before_joining, zip(companies, ids, strict=True))
        save_prices([row for rows in before for row in rows])


def load_actions(client, windows, today: date) -> list[dict]:
    """Splits, dividends and spin-offs, matched to securities. Not saved yet."""

    def download(year: int) -> list[tuple[str, dict]]:
        first, last = date(year, 1, 1), min(date(year, 12, 31), today)
        return list(alpaca.corporate_actions(client, sorted(windows), first, last))

    actions = {}
    with ThreadPoolExecutor(alpaca.WORKERS) as pool:
        years = range(START.year, today.year + 1)
        found = [action for year in pool.map(download, years) for action in year]
    for group, action in found + corrections.actions():
        ticker = action.get("symbol") or action["source_symbol"]
        day = date.fromisoformat(action["ex_date"])
        # A rename and a split often share a day, so allow a week after
        matches = [
            window
            for window in windows.get(ticker, [])
            if window[0] <= day <= window[1] + WEEK
        ]
        if not matches or day > today:
            continue
        # On the day a ticker changes owner, the action belongs to the earlier one.
        # After that day, to the new one
        _, _, security_id = min(
            matches, key=lambda window: (day > window[1] + DAY, window[0])
        )
        row = {
            "id": action["id"],
            "security_id": security_id,
            "type": "split",
            "ex_date": day,
            "ratio": None,
            "cash": None,
            "other_ticker": None,
        }
        if group == "cash_dividends":
            row |= {"type": "dividend", "cash": action["rate"]}
        elif group == "stock_dividends":
            row["ratio"] = action["rate"]
        elif group == "spin_offs":
            row |= {
                "type": "spin_off",
                "ratio": action["new_rate"] / action["source_rate"],
                "other_ticker": action["new_symbol"],
            }
        else:
            row["ratio"] = action["new_rate"] / action["old_rate"]
        # Alpaca lists some actions twice under different IDs
        same = tuple(value for name, value in row.items() if name != "id")
        actions.setdefault(same, row)

    for row in actions.values():
        if row["type"] == "spin_off":
            # ".WI" marks shares traded before the spin-off is complete
            day, ticker = row["ex_date"], row["other_ticker"].removesuffix(".WI")
            last = min(day + MONTH, today)
            bars = alpaca.official_bars(client, [ticker], day, last)
            # Alpaca fills some days without trades with a repeated price
            opened = next((bar["o"] for _, bar in bars if bar["v"]), None)
            price = opened or corrections.FOREIGN_PRICES.get(ticker)
            row["cash"] = row["ratio"] * price if price else None
    return list(actions.values())


def split_fits_price(split: dict, prices: pd.DataFrame, cash: float = 0) -> bool:
    """False if the price moved as if the split never happened.

    `cash` is the value of dividends and spin-offs on the same day.
    """
    position = prices.index.searchsorted(split["ex_date"])
    if not 0 < position < len(prices):
        return True
    opened, last_close = (
        prices["open"].iloc[position],
        prices["close"].iloc[position - 1],
    )
    # Logs make 20 times too small as wrong as 20 times too big
    with_split = abs(log((opened * split["ratio"] + cash) / last_close))
    without = abs(log((opened + cash) / last_close))
    return with_split <= without + 0.05


def check_and_save_actions(actions: list[dict], names: dict[int, str]) -> None:
    """Save actions the prices support, and print anything that needs a look."""
    prices = pd.read_sql(
        "SELECT security_id, date, open, close FROM daily_prices ORDER BY date", engine
    )
    by_security = defaultdict(list)
    for row in actions:
        by_security[row["security_id"]].append(row)

    accepted, jumps = [], []
    for security_id, own in prices.groupby("security_id"):
        own = own.set_index("date")[["open", "close"]]
        kept = []
        for row in by_security[security_id]:
            cash = sum(
                other["cash"] or 0
                for other in by_security[security_id]
                if other["ex_date"] == row["ex_date"]
            )
            if row["type"] == "split" and not split_fits_price(row, own, cash):
                print(f"Rejected split: {names[security_id]}, {row['ex_date']}")
            else:
                kept.append(row)
        accepted += kept
        columns = ["ex_date", "type", "ratio", "cash"]
        moves = daily_returns(own, pd.DataFrame(kept, columns=columns))["overnight"]
        for day, move in moves[moves.abs() > JUMP].items():
            jumps.append((names[security_id], day, move))

    for row in accepted:
        if row["type"] == "spin_off" and row["cash"] is None:
            print(f"No price for spin-off {row['other_ticker']}, {row['ex_date']}")
    print(f"{len(jumps)} overnight moves above {JUMP:.0%}:")
    for name, day, move in sorted(jumps, key=lambda jump: jump[2]):
        print(f"  {day} {name[:32]:32} {move:+.0%}")

    with Session(engine) as session:
        saved = session.scalar(select(func.count()).select_from(CorporateAction))
        if len(accepted) < FEWEST * saved:
            raise SystemExit(
                f"Only {len(accepted)} actions, but {saved} are saved. Kept the saved ones"
            )
        session.execute(delete(CorporateAction))
        session.execute(insert(CorporateAction), accepted)
        session.commit()


def main() -> None:
    today = alpaca.last_day()
    companies = members.companies(
        members.download(members.PERIODS_URL),
        members.download(members.CHANGES_URL),
        START,
    )
    with Session(engine) as session:
        ids = save_companies(session, companies)
        session.commit()
    names = {i: c.periods[-1].name for i, c in zip(ids, companies, strict=True)}
    windows = price_windows(companies, ids, today)
    with alpaca.connect() as client:
        load_prices(client, companies, ids, windows, today)
        # Same days as the prices, which start before a company joins
        action_windows = price_windows(companies, ids, today, BEFORE)
        actions = load_actions(client, action_windows, today)
    check_and_save_actions(actions, names)


if __name__ == "__main__":
    main()
