import os

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://test@127.0.0.1:1/test")

from datetime import date

import pandas as pd
import pytest

from returns import daily_returns
from sources import alpaca, corrections
from sources.members import companies


def day(number: int) -> date:
    return date(2020, 1, number)


def prices(**by_day: tuple[float, float]) -> pd.DataFrame:
    """prices(d1=(open, close), ...)"""
    index = [day(int(name[1:])) for name in by_day]
    return pd.DataFrame(by_day.values(), index=index, columns=["open", "close"])


def actions(*rows: tuple) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["ex_date", "type", "ratio", "cash"])


def test_split_creates_no_gain_or_loss():
    result = daily_returns(
        prices(d1=(400, 400), d2=(100, 100)), actions((day(2), "split", 4, None))
    )
    assert result["total"].iloc[1] == pytest.approx(0)


def test_reverse_split_creates_no_gain_or_loss():
    result = daily_returns(
        prices(d1=(10, 10), d2=(80, 80)), actions((day(2), "split", 1 / 8, None))
    )
    assert result["total"].iloc[1] == pytest.approx(0)


def test_dividend_counts_as_gain():
    result = daily_returns(
        prices(d1=(100, 100), d2=(99, 99)), actions((day(2), "dividend", None, 1))
    )
    assert result["total"].iloc[1] == pytest.approx(0)


def test_spin_off_value_counts_but_its_ratio_does_not():
    # 0.5 new shares worth 40 each = 20 per old share
    result = daily_returns(
        prices(d1=(100, 100), d2=(80, 80)), actions((day(2), "spin_off", 0.5, 20))
    )
    assert result["overnight"].iloc[1] == pytest.approx(0)


def test_action_on_a_day_without_prices_moves_to_the_next_day():
    result = daily_returns(
        prices(d1=(400, 400), d5=(100, 100)), actions((day(3), "split", 4, None))
    )
    assert result["total"].iloc[1] == pytest.approx(0)


def test_close_comes_from_the_largest_closing_auction(monkeypatch):
    auctions = {
        "X": [
            {"d": "2020-01-02", "c": [{"p": 15, "s": 900}, {"p": 18, "s": 5}]},
            {"d": "2020-01-03"},
        ]
    }
    monkeypatch.setattr("sources.alpaca.pages", lambda *_: [{"auctions": auctions}])
    days = [("X", {"t": f"2020-01-0{number}T05:00:00Z", "c": 18}) for number in (2, 3)]
    monkeypatch.setattr("sources.alpaca.bars", lambda *_: iter(days))
    found = alpaca.official_bars(None, ["X"], day(2), day(3))
    assert [bar["c"] for _, bar in found] == [15, 18]


def test_corrections_are_unique_and_include_dividends():
    found = {action["id"]: action for _, action in corrections.actions()}
    assert len(found) == len(corrections.actions())
    assert found["manual-WLTW-2021-12-30-cash"]["rate"] == 0.80
    assert "manual-BMS-2019-06-11-cash" not in found  # that merger paid no cash


def test_rename_missing_from_the_source_is_joined():
    periods = [
        period("UA.C", "2016-04-08", "2016-12-07"),
        period("UA", "2014-05-01", "2016-12-07"),
        period("UA", "2016-12-07", "2022-06-21"),
        period("UAA", "2016-12-07", "2022-06-21"),
    ]
    found = companies(periods, [rename("2016-12-07", "UA", "UAA")], date(2016, 1, 1))
    assert [[p.ticker for p in c.periods] for c in found] == [
        ["UA", "UAA"],
        ["UA.C", "UA"],
    ]


def period(ticker: str, start: str, end: str) -> dict:
    return {"ticker": ticker, "company": ticker, "start_date": start, "end_date": end}


def rename(when: str, old: str, new: str) -> dict:
    return {
        "date": when,
        "action": "add",
        "reason": "rename",
        "related": old,
        "ticker": new,
    }


def test_rename_joins_one_company_and_reused_ticker_starts_another():
    periods = [
        # OLD was renamed NEW in 2020, and another company took OLD the same day
        period("OLD", "2010-01-01", ""),
        period("NEW", "2020-01-10", ""),
        period("GONE", "2000-01-01", "2015-01-01"),
    ]
    found = companies(periods, [rename("2020-01-10", "OLD", "NEW")], date(2016, 1, 1))
    tickers = [[(p.ticker, p.start, p.end) for p in c.periods] for c in found]
    assert tickers == [
        [("OLD", date(2010, 1, 1), day(10)), ("NEW", day(10), None)],
        [("OLD", day(10), None)],
    ]
