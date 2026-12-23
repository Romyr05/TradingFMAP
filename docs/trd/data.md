# Data

## Sources

| Data | Source | Notes |
|---|---|---|
| Daily prices, splits, dividends | Alpaca free plan | From 2016, 200 requests a minute. Paper keys only |
| Financials | SEC company facts | No key. At most 10 requests a second |
| Industry code (SIC) | SEC submissions | Current code only, not historical |
| S&P 500 members by date | `fja05680/sp500` on GitHub | MIT licence. Hobby dataset, so compare with a second list |

**Milestone 1 result:** passed. 3 of 277 past members (1.1%) lacked full prices, against
a 5% limit. Those three have at least 95% of their days. EODHD (paid) stays the backup.


## Tables

| Table | Main columns | Purpose |
|---|---|---|
| `securities` | id, cik, name, sic | One row per share class |
| `tickers` | security_id, ticker, start_date, end_date | Tickers get renamed and reused, so a ticker is never an ID |
| `index_members` | security_id, start_date, end_date | Who was in the S&P 500, and when |
| `daily_prices` | security_id, date, open, high, low, close, volume | Real prices as traded, **not** adjusted |
| `corporate_actions` | security_id, ex_date, type, value | Splits and dividends |
| `financial_facts` | cik, concept, period_start, period_end, value, unit, form, filed_date, accession | Every reported value, original and restated |

The tables for rankings are in [jobs.md](jobs.md), and for test results in
[backtest.md](backtest.md).

## Rules

- **What was known on a date:** use facts with `filed_date` *before* that date,
  not on it, because filings often arrive after the market closes.
- **Restated values:** never overwrite. For each period, use the newest value filed
  before the date. The earliest filing is the original value.
- **Repeated values:** later reports repeat old numbers with a new filed date. All
  rows are kept, so a value counts as known from its first filing.
- **Missing filed date:** reject the row and log it. This replaces the brief's
  45/90-day wait: in Milestone 1, none of the 25 companies checked had a missing date.
- **Splits and dividends:** store real prices and adjust when calculating, using only
  actions up to the date being tested. Pre-adjusted prices would change old rows later.
- **Yearly totals:** companies rarely report Q4 alone. Past year = last full year
  + this year so far − the same months last year.
- **Different labels:** companies use different SEC labels for items such as sales. We
  keep one ordered list of accepted labels per item and report companies matching none.
- **Total liabilities:** some companies, such as Amazon and Walmart, don't report the
  total. When it is missing, use total assets − total equity.

## Risks

- Delisted companies are missing from the SEC's ticker list, so some need matching by hand.
- Splits and dividends go back to 2016 for the four companies checked, not yet for all.
- Ask Alpaca for prices with `asof=-`, which means "exactly this ticker". Its default
  follows renames and lost years of prices for Dow, Alcoa and others. The `tickers`
  table must link renames instead, because the 12-month trend needs prices from before.
- The repository is on GitHub, so downloaded market data must never be committed.
