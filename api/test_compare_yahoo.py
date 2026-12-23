import os

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://test@127.0.0.1:1/test")

import pandas as pd

from compare_yahoo import compare


def test_compare_marks_only_days_that_differ():
    ours = pd.Series([None, *[0.01] * 98, -0.8])
    both = compare(ours, pd.Series([None, *[0.012] * 98, 0.0]))
    assert list(both.index[both["differs"]]) == [99]


def test_compare_skips_another_company_and_missing_data():
    ours = pd.Series([0.05, -0.03, 0.02])
    assert compare(ours, pd.Series([-0.01, 0.04, 0.0])) is None
    assert compare(ours, pd.Series(dtype=float)) is None
