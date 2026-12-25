# API

FastAPI in `api/routes/`. Every endpoint is read-only (GET) and returns saved results.

| Endpoint | Returns | PRD |
|---|---|---|
| `/health` | Exists today | - |
| `/rankings/latest` | Newest saved ranking with factor points | R1, R2 |
| `/rankings/{date}` | One day's ranking, or its missed or failed status | R7 |
| `/stocks/{ticker}` | Financials with filed dates, prices, latest score | R3 |
| `/stocks/{ticker}/break-even?amount=500` | Rise needed to cover costs | R4 |
| `/backtest` | Summary numbers, value lines, groups, comparisons | R5, R6 |
| `/track-record` | All live days with results, plus the simulated portfolio | R7, R8 |

- Break-even is calculated here, not on the website, using the backtest's fee function.
- `amount` must be above 0. Bad input gives 422, and an unknown ticker or date gives 404.
- Every ranking response includes its market date, saved time and rule version.
- Before the first ranking exists, `/rankings/latest` returns 404 and the page says so.
- No login, because the app is reachable only from the owner's computer. Adding other
  users needs login and a data licence check first.

Tests cover one good and one bad request per endpoint.
