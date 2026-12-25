# Web

Next.js in `web/src/app/`. Pages load data on the server from `API_URL`, and Zod checks
each response so a changed API fails clearly.

| Page | Shows | PRD |
|---|---|---|
| `/` | Ranking table with a score breakdown per stock, data date | R1, R2 |
| `/stocks/[ticker]` | Financials, price chart, filing dates, break-even with an amount box | R3, R4 |
| `/backtest` | Results by period, comparisons, five groups | R5, R6 |
| `/track-record` | Saved, missed and failed days, later results, portfolio vs S&P 500 | R7, R8 |

- The shared layout shows the navigation and known limits on every page (R9).
- Trading terms such as Sharpe ratio get a one-line explanation where they appear.
- Each page handles three cases: no data yet, API unavailable, and old data.
- Gains and losses use a sign as well as colour, and charts have a text summary.
- The chart library is chosen in issue #25, the first page with charts.

This Next.js version differs from older ones. Read the guides in
`web/node_modules/next/dist/docs/` first, as `web/AGENTS.md` says.
