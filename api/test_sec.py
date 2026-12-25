from datetime import date

from sources import sec
from sources.members import Company, Period


def company(ticker: str, start: str, end: str = "") -> Company:
    last = date.fromisoformat(end) if end else None
    return Company([Period(ticker, ticker, date.fromisoformat(start), last)])


def test_new_parent_company_means_a_second_number():
    disney, unknown = company("DIS", "1996-01-02"), company("NOPE", "2020-01-01")
    assert sec.numbers([disney, unknown]) == [
        [(1001039, date(2019, 5, 8)), (1744489, None)],
        [],
    ]


def test_reused_ticker_has_each_companys_own_number():
    old, new = company("SNDK", "2006-04-20"), company("SNDK", "2025-11-28")
    assert sec.numbers([old, new]) == [[(1000180, None)], [(2023554, None)]]


def test_only_companies_that_were_never_members_together_may_be_the_same():
    companies = [
        company("BACK", "2020-01-01"),
        company("LEFT", "2010-01-01", "2015-01-01"),
        # Share classes
        company("A", "2010-01-01"),
        company("B", "2012-01-01"),
    ]
    found = [[(1, None)], [(1, None)], [(2, None)], [(2, None)]]
    assert sec.maybe_same(companies, found) == [("LEFT", "BACK")]
