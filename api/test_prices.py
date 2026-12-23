import os

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://test@127.0.0.1:1/test")

from datetime import date

from sources import alpaca
from sources.members import companies


def day(number: int) -> date:
    return date(2020, 1, number)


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
