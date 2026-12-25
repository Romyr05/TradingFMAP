# Data

## Sources

| Data | Source | Notes |
|---|---|---|
| Daily prices, splits, dividends | Alpaca free plan | From 2016, 200 requests a minute. Paper keys only |
| Financials | SEC company facts | No key. At most 10 requests a second |
| Industry code (SIC) | SEC submissions | Current code only, not historical |
| S&P 500 members by date | `fja05680/sp500` on GitHub | MIT licence. Hobby dataset, so compare with a second list |

**Data check result:** passed. 3 of 277 past members (1.1%) lacked full prices, against
a 5% limit. Those three have at least 95% of their days. EODHD (paid) stays the backup.


## Tables

| Table | Main columns | Purpose |
|---|---|---|
| `securities` | id, name | One row per share class. Issue #6 adds the industry |
| `tickers` | security_id, ticker, start_date, end_date | Tickers get renamed and reused, so a ticker is never an ID |
| `sec_numbers` | security_id, cik, end_date | The SEC's number (CIK) for the company, to find its financials |
| `index_members` | security_id, start_date, end_date | Who was in the S&P 500, and when |
| `daily_prices` | security_id, date, open, high, low, close, volume | Real prices as traded, **not** adjusted |
| `corporate_actions` | id, security_id, type, ex_date, ratio, cash, other_ticker | Splits, dividends and spin-offs |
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
  45/90-day wait: in the data check, none of the 25 companies checked had a missing date.
- **Splits and dividends:** store real prices and adjust when calculating, using only
  actions up to the date being tested. Pre-adjusted prices would change old rows later.
- **Opening and closing price:** use the exchange's auctions, which are the official prices.
  Alpaca's daily bars have others on some hectic days, mostly in March 2020. If an auction
  price is outside the day's low and high, the daily bar's price is used.
- **Member list version:** `VERSION` in `api/sources/members.py` fixes one version, so
  every run gives the same history. When it changes, the load job updates companies,
  tickers and memberships to match, and deletes securities the list no longer has.
- **Days without trades:** skipped. Alpaca fills some with the last price and zero volume.
- **Reused tickers:** a new company never gets the old owner's prices, and a split or
  dividend belongs to one company only: the old owner up to the day the ticker changes
  hands, and the new owner after it.
- **Spin-offs:** count the new shares as cash, at their first opening price.
- **Checking splits:** a split is rejected if the price moved as if it never happened.
  Alpaca lists many spin-offs before 2021 as reverse splits, and lacks others. The real
  ones are in `api/sources/corrections.py`, with their sources.
- **Days around membership:** prices also cover 400 days before a company joins, for the
  12-month trend, and 45 days after it leaves, so a held stock can still be sold. They
  stop earlier if another member takes the ticker.
- **Companies that leave and come back:** one security with two rows in `index_members`,
  so it is not a member in between. Its prices continue through the gap. They are listed
  by hand in `api/sources/members.py`, because a returning ticker can be another company.
- **SEC numbers:** a number survives renames, but a new parent company means a new number,
  as with Disney in 2019. A report belongs to a company if it was filed before the number's
  `end_date`, and on or after the `end_date` of the company's number before it. Without
  these dates, Johnson Controls would get Tyco's old reports, and DuPont would get Dow
  Chemical's new ones. The list is `api/sources/sec_numbers.csv`.
- **Yearly totals:** companies rarely report Q4 alone. Past year = last full year
  + this year so far − the same months last year.
- **Different labels:** companies use different SEC labels for items such as sales. We
  keep one ordered list of accepted labels per item and report companies matching none.
- **Total liabilities:** some companies, such as Amazon and Walmart, don't report the
  total. When it is missing, use total assets − total equity.

- **Too little data:** the load job keeps the saved splits, dividends and spin-offs if a
  new download has fewer than 90% as many.

## Risks

- New companies made by a merger or spin-off, such as Evergy and DXC, have no reports under
  their number from before it. Their financials start with the new company.
- First Republic and Signature Bank reported to the FDIC, so the SEC has no financials.
- Daily returns were compared with Yahoo Finance for about 600 companies, and 99.99%
  matched within 1 point (`api/compare_yahoo.py`). Most others no longer trade, so
  small missing spin-offs may remain there.
- Yahoo is not always right. It gives Cencora (COR) and Ingersoll-Rand (IR) the dividends
  of the companies that used those tickers before.
- Alpaca adds new dividends late, sometimes weeks after the ex-date. It lists a few only
  under a company's next ticker.
- Ask Alpaca for prices with `asof=-`, which means "exactly this ticker". Its default
  follows renames and lost years of prices for Dow, Alcoa and others. The `tickers`
  table must link renames instead, because the 12-month trend needs prices from before.
