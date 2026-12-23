# Jobs

## Daily job

Run with `python -m jobs.daily`. In order:

1. Record any earlier trading days with no ranking as `missed`.
2. Download new prices, splits and dividends.
3. Download financials for members with new SEC filings.
4. Check the data: today's prices exist for nearly all members, with no impossible values.
5. Calculate and save the ranking.
6. Update the simulated portfolio.
7. Fill in results for rankings that are now 1 week, 1 month or 3 months old.

Running it twice on the same day is safe: the second run finds the saved ranking and
skips it. If a step fails, the job stops, saves no ranking and records the error.

## When a ranking counts as live

It must be saved after that day's close and before the next market open, in New
York time. After that the day is `missed` and is never filled in.

## Schedule

Windows Task Scheduler starts the job in WSL, with "run as soon as possible after a
missed start" turned on. If the laptop wakes before the next market open, the day
still counts. Airflow or a queue is not needed for one job a day.

## Tables

| Table | Main columns |
|---|---|
| `ranking_runs` | id, market_date, saved_at, rule_version, status (`saved`, `missed`, `failed`), error |
| `ranking_items` | run_id, security_id, rank, score, factors (raw value and points for each) |
| `ranking_results` | run_id, horizon, group, return, S&P 500 return |
| `portfolio_trades` | date, security_id, shares, price, fee, slippage |
| `portfolio_values` | date, value, S&P 500 value |

The database itself blocks edits and deletes on saved rankings with a trigger, so a
bug in our code can't change history. A `failed` day may still become `saved` if a
retry succeeds before the next open.

## Tests

- A second run on the same day changes nothing
- A late run is marked missed
- Updating or deleting a saved ranking raises a database error
- Holidays and weekends are not marked missed
