import time
from collections.abc import Iterator
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import httpx2
from pydantic_settings import BaseSettings, SettingsConfigDict

WORKERS = 4
PAUSE = WORKERS * 60 / 200  # keeps all workers together under 200 requests a minute
TRIES = 5


class Keys(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    alpaca_key_id: str = ""
    alpaca_secret_key: str = ""


def last_day() -> date:
    """Yesterday in New York, because the free plan can't read the last 15 minutes."""
    return datetime.now(ZoneInfo("America/New_York")).date() - timedelta(days=1)


def connect() -> httpx2.Client:
    keys = Keys()
    if not (keys.alpaca_key_id and keys.alpaca_secret_key):
        raise SystemExit("Add ALPACA_KEY_ID and ALPACA_SECRET_KEY to api/.env")
    return httpx2.Client(
        base_url="https://data.alpaca.markets",
        headers={
            "APCA-API-KEY-ID": keys.alpaca_key_id,
            "APCA-API-SECRET-KEY": keys.alpaca_secret_key,
        },
        timeout=30,
    )


def get(client: httpx2.Client, path: str, params: dict) -> dict:
    """One request, tried again if the network or Alpaca has a brief problem."""
    for attempt in range(1, TRIES + 1):
        try:
            response = client.get(path, params=params)
        except httpx2.TransportError:
            if attempt == TRIES:
                raise
        else:
            if response.is_success:
                return response.json()
            temporary = response.status_code == 429 or response.status_code >= 500
            if attempt == TRIES or not temporary:
                raise SystemExit(
                    f"Alpaca error {response.status_code}: {response.text}"
                )
        time.sleep(2**attempt)


def pages(client: httpx2.Client, path: str, params: dict) -> Iterator[dict]:
    """Every page of an Alpaca result."""
    token = None
    while True:
        extra = {"page_token": token} if token else {}
        body = get(client, path, params | extra)
        yield body
        token = body.get("next_page_token")
        time.sleep(PAUSE)
        if not token:
            return


def bars(
    client: httpx2.Client, tickers: list[str], first, last, asof="-"
) -> Iterator[tuple[str, dict]]:
    """Unadjusted daily prices as (ticker, bar), from first to last inclusive.

    `asof` "-" means exactly this ticker. A date means the company that used the
    ticker on that date, including prices under its earlier tickers.
    """
    params = {
        "symbols": ",".join(tickers),
        "timeframe": "1Day",
        "start": str(first),
        "end": str(last),
        "asof": str(asof),
        "adjustment": "raw",
        "feed": "sip",
        "limit": 10000,
    }
    for page in pages(client, "/v2/stocks/bars", params):
        for ticker, found in (page["bars"] or {}).items():
            for bar in found:
                yield ticker, bar


def official_prices(
    client: httpx2.Client, tickers: list[str], first, last, asof="-"
) -> dict[tuple[str, str], dict[str, float]]:
    """The exchange's opening and closing auction prices by (ticker, day)."""
    params = {
        "symbols": ",".join(tickers),
        "start": str(first),
        "end": str(last),
        "asof": str(asof),
        "feed": "sip",
        "limit": 10000,
    }
    prices = {}
    for page in pages(client, "/v2/stocks/auctions", params):
        for ticker, days in (page["auctions"] or {}).items():
            for day in days:
                # Other exchanges hold small auctions too. The largest is official
                prices[ticker, day["d"]] = {
                    name: max(day[name], key=lambda auction: auction.get("s", 0))["p"]
                    for name in ("o", "c")
                    if day.get(name)
                }
    return prices


def official_bars(
    client: httpx2.Client, tickers: list[str], first, last, asof="-"
) -> Iterator[tuple[str, dict]]:
    """Like `bars`, with the official open and close. On hectic days, `bars` differs."""
    prices = official_prices(client, tickers, first, last, asof)
    for ticker, bar in bars(client, tickers, first, last, asof):
        official = prices.get((ticker, bar["t"][:10]), {})
        # A failed auction, as on 24 January 2023, can leave a price nobody could get
        yield (
            ticker,
            bar | {k: p for k, p in official.items() if bar["l"] <= p <= bar["h"]},
        )


def corporate_actions(
    client: httpx2.Client, tickers: list[str], first, last
) -> Iterator[tuple[str, dict]]:
    """Splits, cash dividends and spin-offs as (group, action)."""
    params = {
        "symbols": ",".join(tickers),
        "types": "forward_split,reverse_split,stock_dividend,cash_dividend,spin_off",
        "start": str(first),
        "end": str(last),
        "limit": 1000,
    }
    for page in pages(client, "/v1/corporate-actions", params):
        for group, actions in page["corporate_actions"].items():
            for action in actions:
                yield group, action
