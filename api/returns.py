import pandas as pd


def daily_returns(prices: pd.DataFrame, actions: pd.DataFrame) -> pd.DataFrame:
    """One stock's real gain each day, after splits, dividends and spin-offs.

    prices: indexed by date, with open and close. actions: ex_date, type, ratio, cash.
    Returns `overnight` (last close to open) and `total` (last close to close).
    """
    # An action on a day without prices takes effect on the next day with prices
    position = prices.index.searchsorted(actions["ex_date"])
    actions = actions[position < len(prices)]
    day = prices.index[position[position < len(prices)]]

    splits = actions["ratio"].where(actions["type"] == "split", 1.0)
    shares = splits.groupby(day).prod().reindex(prices.index, fill_value=1.0)
    cash = actions["cash"].fillna(0).groupby(day).sum()
    cash = cash.reindex(prices.index, fill_value=0.0)

    last_close = prices["close"].shift()
    return pd.DataFrame(
        {
            "overnight": (prices["open"] * shares + cash) / last_close - 1,
            "total": (prices["close"] * shares + cash) / last_close - 1,
        }
    )
