"""The load job's saving, on real PostgreSQL. Skipped unless TEST_DATABASE_URL is set.

Works in its own schema, so it never touches the tables of the app.
"""

import os

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://test@127.0.0.1:1/test")

from datetime import date

import pytest
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import Session

from jobs import load_prices
from models import (
    Base,
    CorporateAction,
    DailyPrice,
    IndexMember,
    SecNumber,
    Security,
    Ticker,
)
from sources.members import Company, Period

URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL is not set")

OLD = Period("OLD", "Old name", date(2010, 1, 1), date(2020, 1, 10))
NEW = Period("NEW", "New name", date(2020, 1, 10), None)


@pytest.fixture
def engine(monkeypatch):
    schema = "test_load"
    engine = create_engine(URL, connect_args={"options": f"-csearch_path={schema}"})
    with engine.begin() as connection:
        connection.execute(text(f"DROP SCHEMA IF EXISTS {schema} CASCADE"))
        connection.execute(text(f"CREATE SCHEMA {schema}"))
    Base.metadata.create_all(engine)
    monkeypatch.setattr(load_prices, "engine", engine)
    yield engine
    with engine.begin() as connection:
        connection.execute(text(f"DROP SCHEMA {schema} CASCADE"))
    engine.dispose()


def save(engine, *companies: list[Period]) -> list[int]:
    with Session(engine) as session:
        ids = load_prices.save_companies(session, [Company(list(c)) for c in companies])
        session.commit()
    return ids


def count(engine, model) -> int:
    with Session(engine) as session:
        return session.scalar(select(func.count()).select_from(model))


def dividend(security_id: int, number: int) -> dict:
    return {
        "id": str(number),
        "security_id": security_id,
        "type": "dividend",
        "ex_date": date(2020, 1, 2),
        "ratio": None,
        "cash": 0.01,
        "other_ticker": None,
    }


def test_loading_twice_changes_nothing(engine):
    row = (1, "2020-01-02", 1, 1, 1, 1, 1)
    for close in (1, 2):
        assert save(engine, [OLD], [NEW]) == [1, 2]
        load_prices.save_prices([(*row[:5], close, 1)])
    assert [count(engine, m) for m in (Security, Ticker, IndexMember)] == [2, 2, 2]
    with Session(engine) as session:
        assert session.scalars(select(DailyPrice.close)).all() == [2]


def test_two_saved_companies_can_become_one(engine):
    first, second = save(engine, [OLD], [NEW])
    load_prices.save_prices([(second, "2020-01-13", 1, 1, 1, 1, 1)])
    assert save(engine, [OLD, NEW]) == [first]
    assert [count(engine, m) for m in (Security, Ticker, DailyPrice)] == [1, 2, 0]
    with Session(engine) as session:
        assert session.get(Security, first).name == "New name"


def test_corrected_date_replaces_the_old_membership(engine):
    save(engine, [OLD])
    save(engine, [Period("OLD", "Old name", date(2010, 1, 1), date(2020, 2, 1))])
    with Session(engine) as session:
        assert session.scalars(select(IndexMember.end_date)).all() == [date(2020, 2, 1)]


def test_one_saved_company_cannot_silently_become_two(engine):
    save(engine, [OLD, NEW])
    with pytest.raises(SystemExit, match="now two"):
        save(engine, [OLD], [NEW])
    assert count(engine, Security) == 1


def test_too_few_actions_never_replace_the_saved_ones(engine):
    [security_id] = save(engine, [OLD])
    load_prices.save_prices([(security_id, "2020-01-02", 1, 1, 1, 1, 1)])
    actions = [dividend(security_id, number) for number in range(10)]
    load_prices.check_and_save_actions(actions, {security_id: "Old"})
    with pytest.raises(SystemExit, match="Only 5 actions"):
        load_prices.check_and_save_actions(actions[:5], {security_id: "Old"})
    assert count(engine, CorporateAction) == 10
    load_prices.check_and_save_actions(actions[:9], {security_id: "Old"})
    assert count(engine, CorporateAction) == 9


def test_sec_numbers_are_replaced_and_deleted_with_their_company(engine, monkeypatch):
    def numbers_are(*found):
        monkeypatch.setattr(load_prices.sec, "numbers", lambda _: list(found))

    numbers_are([(1, date(2015, 1, 1)), (2, None)], [(2, None)])
    save(engine, [OLD], [NEW])
    assert count(engine, SecNumber) == 3
    numbers_are([(3, None)])
    save(engine, [OLD, NEW])
    with Session(engine) as session:
        assert session.scalars(select(SecNumber.cik)).all() == [3]
