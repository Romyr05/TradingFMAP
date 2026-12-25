import os

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://test@127.0.0.1:1/test")

from datetime import date, timedelta

import pandas as pd
import pytest

from jobs import load_prices
from jobs.load_prices import load_actions, price_windows, split_fits_price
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


def test_split_that_the_price_ignored_is_rejected():
    split = {"ex_date": day(2), "ratio": 1.3}
    assert not split_fits_price(split, prices(d1=(100, 100), d2=(100, 100)))
    assert split_fits_price(split, prices(d1=(130, 130), d2=(100, 100)))


def test_split_and_spin_off_on_the_same_day_are_judged_together():
    # 1 for 2 reverse split, plus new shares worth half the old price
    split = {"ex_date": day(2), "ratio": 0.5}
    same_day = prices(d1=(100, 100), d2=(100, 100))
    assert split_fits_price(split, same_day, cash=50)
    assert not split_fits_price(split, same_day)


def test_spin_off_price_lookup_stops_at_the_last_allowed_day(monkeypatch):
    spin_off = {
        "id": "1",
        "source_symbol": "OLD",
        "ex_date": "2020-01-10",
        "source_rate": 1,
        "new_rate": 0.5,
        "new_symbol": "NEW",
    }
    asked = []

    def bars(client, tickers, first, last):
        asked.append((first, last))
        # Nobody traded on the first day, so its price is only a repeat
        return iter([("NEW", {"o": 99, "v": 0}), ("NEW", {"o": 40, "v": 5})])

    def corporate_actions(client, tickers, first, last):
        return [("spin_offs", spin_off)] if first.year == 2020 else []

    monkeypatch.setattr("sources.alpaca.official_bars", bars)
    monkeypatch.setattr("sources.alpaca.corporate_actions", corporate_actions)
    windows = {"OLD": [(day(1), day(20), 1)]}
    [row] = load_actions(None, windows, day(20))
    assert asked == [(day(10), day(20))]
    assert row["cash"] == 20


@pytest.mark.parametrize("ratio", [5, 20, 50, 1 / 5, 1 / 20])
def test_upside_down_split_is_rejected(ratio):
    split_day = prices(d1=(100, 100), d2=(100 / ratio, 100 / ratio))
    assert split_fits_price({"ex_date": day(2), "ratio": ratio}, split_day)
    assert not split_fits_price({"ex_date": day(2), "ratio": 1 / ratio}, split_day)


def split_on(monkeypatch, ex_date: str) -> None:
    split = {"id": "1", "symbol": "X", "ex_date": ex_date, "old_rate": 1, "new_rate": 5}
    year = int(ex_date[:4])
    monkeypatch.setattr(
        "sources.alpaca.corporate_actions",
        lambda client, tickers, first, last: (
            [("forward_splits", split)] if first.year == year else []
        ),
    )


def test_split_before_joining_is_kept(monkeypatch):
    # Tesla split in August 2020 and joined in December
    split_on(monkeypatch, "2020-08-31")
    found = companies([period("X", "2020-12-21", "")], [], date(2016, 1, 1))
    today = date(2021, 1, 4)
    windows = price_windows(found, [1], today, timedelta(days=400))
    assert [row["ratio"] for row in load_actions(None, windows, today)] == [5]


def test_action_on_the_day_a_ticker_changes_owner_goes_to_the_earlier_one(monkeypatch):
    split_on(monkeypatch, "2020-01-10")
    windows = {"X": [(day(10), day(20), 2), (day(1), day(9), 1)]}
    assert [row["security_id"] for row in load_actions(None, windows, day(20))] == [1]


def test_action_after_a_ticker_changed_owner_goes_to_the_new_one(monkeypatch):
    split_on(monkeypatch, "2020-01-13")
    windows = {"X": [(day(1), day(9), 1), (day(10), day(20), 2)]}
    assert [row["security_id"] for row in load_actions(None, windows, day(20))] == [2]


def test_action_after_the_last_allowed_day_is_skipped(monkeypatch):
    split_on(monkeypatch, "2020-01-10")
    assert load_actions(None, {"X": [(day(1), day(9), 1)]}, day(9)) == []


def test_days_without_trades_are_not_saved(monkeypatch):
    def bars(client, tickers, first, last, asof="-"):
        price = {"o": 9, "h": 9, "l": 9, "c": 9}
        for number, volume in ((8, 0), (9, 5), (10, 0), (13, 7)):
            if first <= day(number) <= last:
                yield "X", {"t": str(day(number)), "v": volume, **price}

    saved = []
    monkeypatch.setattr("sources.alpaca.bars", bars)
    monkeypatch.setattr("sources.alpaca.official_prices", lambda *_: {})
    monkeypatch.setattr(load_prices, "save_prices", saved.extend)
    found = companies([period("X", "2020-01-10", "")], [], date(2016, 1, 1))
    windows = price_windows(found, [1], day(20))
    load_prices.load_prices(None, found, [1], windows, day(20))
    assert sorted(row[1] for row in saved) == ["2020-01-09", "2020-01-13"]


def test_new_owner_of_a_ticker_does_not_get_the_old_owners_prices(monkeypatch):
    # FOX: the early prices are the old owner's. IR: they are its own, as GDI
    def bar(number, close):
        return {"t": str(day(number)), "v": 1, "o": 9, "h": 9, "l": 9, "c": close}

    def bars(client, tickers, first, last, asof="-"):
        early = {"FOX": 50, "IR": 50 if asof == "-" else 30}
        for ticker in tickers:
            for number, close in ((9, early[ticker]), (10, 40)):
                if first <= day(number) <= last:
                    yield ticker, bar(number, close)

    saved = []
    monkeypatch.setattr("sources.alpaca.bars", bars)
    monkeypatch.setattr("sources.alpaca.official_prices", lambda *_: {})
    monkeypatch.setattr(load_prices, "save_prices", saved.extend)
    for ticker in ("FOX", "IR"):
        saved.clear()
        old = period(ticker, "2019-01-01", "2020-01-10")
        found = companies([old, period(ticker, "2020-01-10", "")], [], date(2016, 1, 1))
        windows = price_windows(found, [1, 2], day(10))
        load_prices.load_prices(None, found, [1, 2], windows, day(10))
        closes = {(row[0], row[1]): row[5] for row in saved}
        assert closes[1, "2020-01-09"] == 50
        assert closes.get((2, "2020-01-09")) == (30 if ticker == "IR" else None)


def test_open_and_close_come_from_the_largest_auctions(monkeypatch):
    auctions = {
        "X": [
            {
                "d": "2020-01-02",
                "o": [{"p": 13, "s": 27}, {"p": 10, "s": 1222}],
                "c": [{"p": 15, "s": 900}, {"p": 18, "s": 5}],
            },
            {"d": "2020-01-03"},
            # Outside the day's low and high, so not a real price
            {"d": "2020-01-06", "o": [{"p": 8, "s": 900}]},
        ]
    }
    monkeypatch.setattr("sources.alpaca.pages", lambda *_: [{"auctions": auctions}])
    bar = {"o": 13, "h": 20, "l": 9, "c": 18}
    days = [("X", {"t": f"2020-01-0{number}T05:00:00Z", **bar}) for number in (2, 3, 6)]
    monkeypatch.setattr("sources.alpaca.bars", lambda *_: iter(days))
    found = alpaca.official_bars(None, ["X"], day(2), day(6))
    assert [(bar["o"], bar["c"]) for _, bar in found] == [
        (10, 15),
        (13, 18),
        (13, 18),
    ]


def test_spin_off_without_a_us_price_uses_the_published_one(monkeypatch):
    spin_off = {
        "id": "1",
        "source_symbol": "OLD",
        "ex_date": "2020-01-10",
        "source_rate": 5,
        "new_rate": 1,
        "new_symbol": "NEW",
    }
    monkeypatch.setattr("sources.alpaca.official_bars", lambda *_: iter([]))
    monkeypatch.setattr(
        "sources.alpaca.corporate_actions",
        lambda client, tickers, first, last: (
            [("spin_offs", spin_off)] if first.year == 2020 else []
        ),
    )
    monkeypatch.setattr("sources.corrections.FOREIGN_PRICES", {"NEW": 15})
    [row] = load_actions(None, {"OLD": [(day(1), day(20), 1)]}, day(20))
    assert row["cash"] == pytest.approx(3)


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


def test_price_windows_never_overlap_for_a_reused_ticker():
    periods = [period("OLD", "2010-01-01", ""), period("NEW", "2020-01-10", "")]
    found = companies(periods, [rename("2020-01-10", "OLD", "NEW")], date(2016, 1, 1))
    windows = price_windows(found, [1, 2], day(20))
    assert windows["OLD"] == [
        (date(2016, 1, 1), day(9), 1),
        (day(10), day(20), 2),
    ]


def test_price_window_after_leaving_stops_when_another_member_takes_the_ticker():
    periods = [period("X", "2015-01-01", "2020-01-10"), period("X", "2020-01-20", "")]
    found = companies(periods, [], date(2016, 1, 1))
    for before in (timedelta(0), timedelta(days=400)):
        windows = price_windows(found, [1, 2], date(2020, 6, 1), before)
        assert windows["X"][0] == (date(2016, 1, 1), day(19), 1)


def test_company_that_left_and_came_back_is_one_company():
    periods = [
        period("PCG", "1996-01-02", "2019-01-18"),
        period("PCG", "2022-10-03", ""),
        # Two different companies with the same ticker stay apart
        period("SNDK", "2006-04-20", "2016-05-13"),
        period("SNDK", "2025-11-28", ""),
    ]
    found = companies(periods, [], date(2016, 1, 1))
    assert [[p.ticker for p in c.periods] for c in found] == [
        ["PCG", "PCG"],
        ["SNDK"],
        ["SNDK"],
    ]
    # It was not a member in between
    assert found[0].memberships() == [
        (date(1996, 1, 2), date(2019, 1, 18)),
        (date(2022, 10, 3), None),
    ]
    # But it still traded, so its prices have no gap
    windows = price_windows(found, [1, 2, 3], date(2026, 1, 5))
    assert windows["PCG"] == [
        (date(2016, 1, 1), date(2022, 10, 2), 1),
        (date(2022, 10, 3), date(2026, 1, 5), 1),
    ]


def test_rename_does_not_split_a_membership():
    periods = [
        period("OLD", "2010-01-01", "2020-01-10"),
        period("NEW", "2020-01-10", ""),
    ]
    changes = [rename("2020-01-10", "OLD", "NEW")]
    [company] = companies(periods, changes, date(2016, 1, 1))
    assert company.memberships() == [(date(2010, 1, 1), None)]
