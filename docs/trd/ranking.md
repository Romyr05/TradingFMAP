# Ranking

One function: give it a date and the data, and it returns 100 scored stocks plus
the reason every other company was left out.

## Steps

1. Take the S&P 500 members on the date.
2. Remove banks and lenders (SIC 6000-6199), insurers (6300-6411) and REITs (6798).
3. If a company has two share classes, keep the more traded one.
4. Remove companies missing any factor, with a loss over the past year, or with
   liabilities above 80% of assets.
5. Keep the 100 with the highest typical daily dollar volume (median of 60 trading days).
6. For each factor, order the 100 stocks and give 0 to 20 points by position.
7. Add the points, then rank. Ties go to the more traded stock.

If fewer than 100 stocks remain, the run fails with a clear error instead of
quietly ranking fewer.

## Factor details

| Factor | Calculation |
|---|---|
| Growth | Past-year sales ÷ the year before − 1 |
| Profitability | Past-year net income ÷ latest total assets |
| Debt | Short- and long-term borrowing ÷ total assets |
| Valuation | Past-year diluted profit per share ÷ closing price, both on the same split basis |
| Trend | Return from 12 months ago to 1 month ago, including dividends |

*Debt* is borrowed money. *Liabilities* is everything owed, including bills. The
filter uses liabilities and the factor uses debt.

Valuation uses profit per share because share counts are often missing from SEC
company facts for companies with several share classes.

## Tests

- A value filed on or after the test date is never used.
- Deleting all later data gives exactly the same past ranking.
- The five factor points add up to the total score.
- A stock split does not change any factor.
- Each filter removes a made-up company built to fail it.

## Known limits

- Visa and Berkshire Hathaway have no profit per share in SEC company facts, so they are
  left out for missing data. Milestone 3 counts how many others this affects.
- A missing debt value can mean "no debt" or "a label we don't know" (Twitter had debt
  under another label). Milestone 3 must settle this before debt is scored.
- The SIC code is today's code, so a company that changed industry may be misplaced.
- The 80% limit also removes some healthy companies that bought back many shares.
