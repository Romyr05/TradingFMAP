from datetime import date

import httpx2
import pytest

from check_data import coverage, members_since, price_days, years_missing
from sources import alpaca


def day(number: int) -> date:
    return date(2020, 1, number)


def test_members_since_cuts_periods_to_the_window():
    rows = [
        {"ticker": "OLD", "start_date": "2000-01-01", "end_date": "2010-01-01"},
        {"ticker": "GONE", "start_date": "2000-01-01", "end_date": "2020-01-10"},
        {"ticker": "HERE", "start_date": "2020-01-05", "end_date": ""},
    ]
    assert members_since(rows, day(1), day(20)) == [
        ("GONE", day(1), day(9)),  # end_date itself is not a member day
        ("HERE", day(5), day(20)),
    ]


def test_coverage_counts_only_trading_days_in_the_period():
    trading_days = [day(1), day(2), day(3), day(6)]
    assert coverage({day(2), day(6)}, trading_days, day(2), day(3)) == 0.5
    assert coverage(set(), trading_days, day(2), day(3)) == 0
    assert coverage(set(), trading_days, day(4), day(5)) is None


def test_price_days_reads_every_page(monkeypatch):
    monkeypatch.setattr(alpaca.time, "sleep", lambda seconds: None)

    def respond(request):
        assert request.url.params["asof"] == "-"
        second = request.url.params.get("page_token") == "next"
        bar = {"t": "2020-01-03T05:00:00Z" if second else "2020-01-02T05:00:00Z"}
        body = {"bars": {"FB": [bar]}, "next_page_token": None if second else "next"}
        return httpx2.Response(200, json=body)

    client = httpx2.Client(
        base_url="https://example.test", transport=httpx2.MockTransport(respond)
    )
    assert price_days(client, ["FB"], day(2), day(3)) == {"FB": {day(2), day(3)}}


def test_price_days_stops_on_an_error():
    transport = httpx2.MockTransport(lambda request: httpx2.Response(403, text="no"))
    client = httpx2.Client(base_url="https://example.test", transport=transport)
    with pytest.raises(SystemExit, match="403"):
        price_days(client, ["FB"], day(2), day(3))


def test_years_missing_derives_liabilities_from_equity():
    def values(*ends):
        return {"units": {"USD": [{"end": end} for end in ends]}}

    facts = {
        "Assets": values("2020-12-31", "2021-12-31"),
        "StockholdersEquity": values("2020-12-31"),
    }
    missing = years_missing(facts)
    assert missing["liabilities"] == [2021]
    assert missing["sales"] == [2020, 2021]
    assert "assets" not in missing


def test_get_retries_brief_problems(monkeypatch):
    monkeypatch.setattr(alpaca.time, "sleep", lambda seconds: None)
    answers = iter([httpx2.ConnectTimeout("slow"), httpx2.Response(429), None])

    def respond(request):
        answer = next(answers)
        if isinstance(answer, Exception):
            raise answer
        return answer or httpx2.Response(200, json={"ok": True})

    client = httpx2.Client(
        base_url="https://example.test", transport=httpx2.MockTransport(respond)
    )
    assert alpaca.get(client, "/", {}) == {"ok": True}
