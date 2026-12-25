# Backtest

Replays the ranking on past dates with pretend money.

## Monthly cycle

1. Rank after the close on the first trading day of the month.
2. Trade at the next trading day's open.
3. Reset the top 20 to equal amounts and hold until next month.

The live portfolio uses the same cycle. If that day's live ranking was missed, it
uses the first one saved that month.

- **Dividends:** added to cash on the ex-date.
- **Delisted while held:** turned into cash at the last traded price. For a bankruptcy
  this may be too generous, so each case is listed in the report.

## Costs

Fee per order = $0.005 × shares, at least $1, but never more than 1% of the trade.

| Order | Value | Fee |
|---|---|---|
| 1,000 shares at $20 | $20,000 | $5.00 |
| 100 shares at $50 | $5,000 | $1.00 (minimum) |
| 10 shares at $5 | $50 | $0.50 (1% cap) |

These rows are also test cases. Slippage is 0.05% per side, and 0.10% and 0.25% are
tested too. Fractional shares are allowed. IBKR may charge less on them, so we use
the normal minimum to be careful. Small regulatory fees are left out.

**Break-even** = (buy fee + sell fee + slippage both ways) ÷ amount invested. For
$500 in a $100 stock: ($1 + $1 + $0.50) ÷ $500 = 0.5%.

## Comparisons

- S&P 500 with dividends, using the SPY fund
- All 100 ranked stocks in equal amounts, which shows whether *ranking* adds
  anything beyond the filters
- 1,000 random sets of 20 from the same 100, with the same costs and a fixed seed

## Reported numbers

| Number | Plain meaning |
|---|---|
| Return | How much it grew per year |
| Volatility | How bumpy the ride was |
| Sharpe ratio | Return earned per unit of bumpiness |
| Worst drop | Largest fall from a peak |
| Turnover | How much was bought and sold |

For the five groups we also report the gap between group 1 and group 5, and how
closely rank matched later returns. `alphalens-reloaded` checks our group results.

## Final test lock

The backtest refuses dates from 2022-01-01 unless run with `--final`. A final run
is recorded with its rule version, and a second one for that version is refused.
This prevents accidents. It can't stop someone changing rules after seeing results.

## Tables

- `backtest_runs`: rule version, settings, period, whether it was final, summary numbers
- `backtest_values`: run_id, series (portfolio, group or comparison), date, value

## Tests

- Fee examples above
- A split causes no gain or loss
- Trades never use the ranking day's own prices
- A simple strategy roughly matches `bt`, with the allowed difference set before comparing
