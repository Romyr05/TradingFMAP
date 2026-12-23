# Tradevision: product requirements (PRD)

What we are building and why. How it works is in [TRD.md](TRD.md).

## Problem

People who are new to investing don't know which stocks to look at, and most
"top stock" lists don't show their reasons or whether they ever worked.

## Product

A web app that ranks 100 large US stocks, shows the exact reasons for each
score, and tests honestly whether the ranking works. The user makes the final
decision.

## Goals

1. A portfolio project for AI engineering roles, with a quant/ML side.
2. Help the owner learn to research and choose stocks.
3. Be usable by other retail investors later, once data licences allow it.

## Not in scope

Day trading, real-money orders, options, a custom strategy builder, a
marketplace, a general chatbot. Version 1 also has no login and no user accounts.

## Version 1 requirements

| ID | The user can... | Done when |
|---|---|---|
| R1 | See today's ranking | 100 stocks are listed with rank, total score and data date |
| R2 | See why a stock scored that way | The five factor points are shown and add up to the total score |
| R3 | Open one stock | Financials, price trend and filing dates are shown |
| R4 | See the break-even for an amount they type | It shows the price rise needed to cover fees and slippage both ways |
| R5 | See how the rules did in the past | Results are after costs, by period, next to all three comparisons |
| R6 | See whether higher ranks did better | The five groups of 20 are compared |
| R7 | Follow the live track record | Every saved ranking, missed day and later result is visible |
| R8 | Follow a fake-money portfolio | Its value is charted against the S&P 500 with dividends |
| R9 | See the limits | Known limits and "not financial advice" are on every page |

## Ranking rules (version 1)

**Which stocks:** S&P 500 members on that date → remove excluded companies →
keep the 100 most traded by dollar value → score them.

**Removed:** banks, lenders, insurers and REITs; companies with a loss over the
past year; companies whose liabilities are above 80% of assets; companies
missing data for any factor.

**Score:** five factors, 20 points each. Each compares a stock with the other 99.

| Factor | Measure | Better is |
|---|---|---|
| Growth | Sales vs a year ago | Higher |
| Profitability | Yearly profit ÷ assets | Higher |
| Debt | Debt ÷ assets | Lower |
| Valuation | Yearly profit per share ÷ share price | Higher (cheaper) |
| Trend | 12-month return, skipping the latest month | Higher |

These rules were set before seeing any results. A change creates a new rule
version. It never edits old rankings.

## How we test it

- **Development period:** 2017-2021, shown as 2017-2019 and 2020-2021.
- **Final test:** 2022 onward. Locked until the rules are frozen, then run once.
- **Portfolio:** top 20 in equal amounts, $10,000 start, rebalanced monthly.
  $1,000 is also shown, because fees hurt small accounts more.
- **Compared with:** the S&P 500 with dividends, all 100 stocks in equal amounts,
  and 1,000 random portfolios.
- **Side experiment:** the same rules with loss-making companies allowed. It is
  reported, but does not replace the main version even if it does better.
- **Live check:** each saved ranking is checked after 1 week, 1 month and
  3 months. One week is mostly luck and is labelled that way.

## Known limits to show in the app

- Price history starts in 2016, so the test is short and is weak evidence.
- Free data may lack some failed companies, which makes results look too good.
- Each group has only 20 stocks, so luck plays a large part.
- The app only runs while the owner's laptop is on. Missed days stay missed.
- Past results don't prove future results. This is not financial advice.

## Version 1 is done when

The daily job runs by itself, all required tests pass, and the app shows today's
ranking, the backtest and a growing track record. It counts as done even if the
ranking doesn't beat the market.

## Later versions

- **V2, AI research agent:** a sourced report on top stocks, including the best
  reason not to buy. Every number comes from our code. It has an evaluation set
  and is never used in backtests, because it may remember what happened.
- **V3, IBKR paper trading:** with a maximum trade size and an off switch.
- **V4, ML ranking:** kept only if it beats the simple rules in walk-forward tests.
  Private practice only, never shared. Alpaca's terms restrict training models on its
  prices, so check for permission or another data source before starting V4.

## Open questions

| Question | Answered in |
|---|---|
| Which data source allows showing prices to other users? Alpaca's terms don't | Before sharing the app |
| Which data may the V2 agent read? Alpaca restricts AI tools that keep its data | Before V2 |
