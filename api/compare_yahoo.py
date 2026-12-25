"""Compare our daily returns with Yahoo Finance's. Saves nothing.

Run with `uv run --with yfinance python compare_yahoo.py`. Fails if too few days match,
or if a day with a split differs without a known reason. Yahoo can be wrong too, so
check a company filing before changing our data.
"""

import pandas as pd
from sqlalchemy import text

from db import engine
from returns import daily_returns

START = "2015-12-28"
CLOSE_ENOUGH = 0.01  # largest difference that counts as a match
GOAL = 0.999  # agreed share of days that must match
SAME_COMPANY = 0.95  # below this, Yahoo's ticker belongs to another company
BATCH = 60

# Split days that differ, by current ticker
KNOWN = {
    ("CB", "2016-01-15"): "Yahoo follows ACE, which bought Chubb and took its name",
    ("DHR", "2016-07-05"): "Yahoo counts the Fortive spin-off twice",
    ("HON", "2026-06-29"): "Our split and spin-off ratios match the company's filing",
}


def yahoo_returns(tickers: list[str]) -> dict[str, pd.Series]:
    import yfinance  # not a dependency: only this check needs it

    found = {}
    for first in range(0, len(tickers), BATCH):
        # Yahoo writes BRK.B as BRK-B
        names = {t.replace(".", "-"): t for t in tickers[first : first + BATCH]}
        prices = yfinance.download(
            list(names), start=START, auto_adjust=False, progress=False
        )["Adj Close"]
        for name in prices:
            returns = prices[name].dropna().pct_change()
            returns.index = returns.index.date
            found[names[name]] = returns
    return found


def compare(ours: pd.Series, yahoo: pd.Series) -> pd.DataFrame | None:
    """Both returns on shared days, or None if Yahoo has another company or no data."""
    both = pd.DataFrame({"ours": ours, "yahoo": yahoo}).dropna()
    both["differs"] = (both["ours"] - both["yahoo"]).abs() > CLOSE_ENOUGH
    if both.empty or both["differs"].mean() > 1 - SAME_COMPANY:
        return None
    return both


def split_days(prices: pd.DataFrame, actions: pd.DataFrame) -> set:
    """Days each split takes effect: the next day with prices, as in daily_returns."""
    position = prices.index.searchsorted(
        actions.loc[actions["type"] == "split", "ex_date"]
    )
    return set(prices.index[position[position < len(prices)]])


def main() -> None:
    with engine.connect() as connection:
        tickers = dict(
            connection.execute(
                text(
                    "SELECT DISTINCT ON (security_id) security_id, ticker "
                    "FROM tickers ORDER BY security_id, start_date DESC"
                )
            ).all()
        )
        yahoo = yahoo_returns(sorted(set(tickers.values())))
        days = differing = 0
        skipped, unexplained = [], []
        for security_id, ticker in tickers.items():
            own = {"security_id": security_id}
            prices = pd.read_sql(
                text(
                    "SELECT date, open, close FROM daily_prices "
                    "WHERE security_id = :security_id ORDER BY date"
                ),
                connection,
                params=own,
                index_col="date",
            )
            actions = pd.read_sql(
                text(
                    "SELECT ex_date, type, ratio, cash FROM corporate_actions "
                    "WHERE security_id = :security_id"
                ),
                connection,
                params=own,
            )
            both = compare(
                daily_returns(prices, actions)["total"],
                yahoo.get(ticker, pd.Series(dtype=float)),
            )
            if both is None:
                skipped.append(ticker)
                continue
            days += len(both)
            differing += both["differs"].sum()
            splits = split_days(prices, actions)
            for day, row in both[both["differs"]].iterrows():
                split = day in splits
                print(
                    f"{ticker:6} {day} ours {row['ours']:+.1%} "
                    f"Yahoo {row['yahoo']:+.1%}{'  split' if split else ''}"
                )
                if split and (ticker, str(day)) not in KNOWN:
                    unexplained.append(f"{ticker} {day}")

    if not days:
        raise SystemExit("Nothing to compare")
    match = 1 - differing / days
    print(f"{match:.4%} of {days} days match, for {len(tickers) - len(skipped)} stocks")
    print(f"Not compared: {len(skipped)} stocks that Yahoo lacks or mixes up")
    if unexplained:
        raise SystemExit(f"Unexplained split days: {', '.join(unexplained)}")
    if match < GOAL:
        raise SystemExit(f"Below the goal of {GOAL:.1%}")


if __name__ == "__main__":
    main()
