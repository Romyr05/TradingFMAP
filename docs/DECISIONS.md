# Decisions

What was decided, why, and what else could have been done. Written on 2026-12-25 from the
code.

**How to read the reasons**

- **DOCUMENTED:** a file, commit, issue or pull request gives the reason. It is cited.
- **INFERRED:** nobody wrote the reason down. It is a guess from the code, so confirm it
  before you defend it.
- **⚠ WEAK:** works today, but has a real problem. All are listed under [Weak spots](#weak-spots).

## Overview

Tradevision will rank 100 large US stocks, show why, and test whether the ranking works.
**Only the price foundation is built.** The ranking, backtest, daily job, API endpoints and
real web pages are plans.

```mermaid
flowchart LR
    subgraph built["Built"]
        list["S&P 500 list<br/>(GitHub, fixed version)"] --> members["sources/members"]
        alpaca["Alpaca<br/>prices, events"] --> source["sources/alpaca"]
        numbers["SEC numbers<br/>(checked list)"] --> sec["sources/sec"]
        fixes["Hand-made fixes"] --> corrections["sources/corrections"]
        members --> job["jobs/load_prices<br/>⚠ 17: split check"]
        source --> job
        corrections --> job
        sec --> job
        job --> db[("PostgreSQL<br/>⚠ 5: tickers table")]
        db --> compare["compare_yahoo<br/>(check only)"]
        yahoo["Yahoo Finance"] --> compare
    end
    subgraph planned["Planned"]
        ranking["Ranking<br/>⚠ P4: industry code<br/>⚠ P9: runs on a laptop"]
        backtest["Backtest"]
        api["API"] -.-> web["Website"]
    end
    db -.-> ranking -.-> db
    db -.-> backtest -.-> db
    ranking -. same function .- backtest
    db -.-> api
```

Solid lines work today, and dotted lines are plans. ⚠ marks the [weak spots](#weak-spots).
`returns.py` calculates returns for both `load_prices` and `compare_yahoo`.

The API and website exist only as a health check and a placeholder page.

What `uv run python -m jobs.load_prices` does, in order:

1. **Who:** `members.companies` downloads one fixed version of the member list and joins renamed or returning
   companies. `save_companies` gives each one a permanent ID.
2. **When:** `price_windows` works out which company each ticker meant on each day.
3. **Prices:** `load_prices` downloads real prices, uses the official open and close, and saves them.
4. **Events:** `load_actions` gets splits, dividends and spin-offs, adds our corrections, and
   gives each to one company.
5. **Check:** `check_and_save_actions` rejects splits that don't fit the price, prints large
   moves, and replaces all saved events.

Returns are never stored. `returns.daily_returns` calculates them from prices and events.

## Structure

### 1. One Python project with a folder per concern

- **Decided:** downloads, jobs and the API share `api/`: `sources/`, `jobs/`, `main.py`,
  `models.py`.
- **Solves:** one set of packages and one definition of the tables.
- **Alternatives:** a separate `engine/` project gives stronger separation and a smaller API
  image, but two projects share the same tables. Separate services scale separately, but are far
  too much for one user.
- **If changed:** imports, Docker, CI and migrations must be split, and someone must own the tables.
- **Reason:** DOCUMENTED, `docs/TRD.md` "Where the code goes".

### 2. PostgreSQL in the middle, and the website only talks to the API

- **Decided:** each step reads from and writes to the database. `web/` gets an `API_URL`, never
  database access. `api/db.py`, `compose.yaml`, `web/src/env.ts`.
- **Solves:** slow downloads are separate from fast page loads, and only one part knows the tables.
- **Alternatives:** SQLite needs no server, but can't run the planned PostgreSQL triggers in the
  same way. Parquet files with DuckDB are fast for analysis, but weak for protected records.
  Next.js could read the database directly, with less code but table knowledge in two languages.
- **If changed:** the loader uses PostgreSQL-only features (`COPY`, `ON CONFLICT`), and the plan to
  lock saved rankings depends on triggers.
- **Reason:** the API boundary is DOCUMENTED (`docs/TRD.md` rules 4 and 5). PostgreSQL over SQLite is
  DOCUMENTED only for tests (`docs/trd/operations.md`). The original choice is INFERRED.

### 3. Local only, with no login

- **Decided:** every port is bound to `127.0.0.1` in `compose.yaml`. There is no authentication.
- **Solves:** nothing to host or secure, and Alpaca's terms don't allow showing its prices to others.
- **Alternatives:** cloud hosting would run every day and be easy to show, but needs login, secret
  handling, money and a data licence.
- **If changed:** login and the licence question must come first.
- **Reason:** DOCUMENTED, `docs/trd/api.md`, `docs/trd/operations.md`, `docs/PRD.md` "Open questions".

## Identity: which company is this?

### 4. Our own ID, never the ticker

- **Decided:** `securities.id` identifies a share class. `tickers` holds its names by date.
  `api/models.py`.
- **Solves:** tickers get renamed and reused. `FOX` and `IR` each meant two companies.
- **Alternatives:** the ticker as ID is simplest and mixes companies up. FIGI or CUSIP are
  professional IDs, but need another source, and CUSIP needs a licence. The SEC's CIK identifies a
  company, not a share class, so GOOG and GOOGL would collide. It also changes when a company gets a
  new parent. We store it beside our ID instead (decision 27).
- **If changed:** every table uses this ID, so all data would be reloaded.
- **Reason:** DOCUMENTED, commit `ebd7027`, issue #2, `docs/trd/data.md`.

### 5. ⚠ WEAK: `tickers` stores index membership, not real ticker use

- **Decided:** its dates come from the member list. `save_companies` in `api/jobs/load_prices.py`.
- **Solves:** one free source fills both `tickers` and `index_members`.
- **Alternatives:** store real ticker dates from another source, or rename the table to say what it
  holds.
- **Why weak:** PG&E traded as PCG from 2019 to 2022, but has no ticker row then, because it was out
  of the index. Prices are also saved 400 days before and 45 days after membership. A lookup by
  ticker and date would find nothing on those days.
- **If changed:** the loader, the merge of returning companies, and the planned stock page.
- **Reason:** INFERRED.

### 6. A hobby member list, fixed to one version

- **Decided:** `VERSION` in `api/sources/members.py` names one commit of `fja05680/sp500`. Updating is
  deliberate: read what changed, set the newer commit, run the load job again.
- **Solves:** free history that includes companies that left. Using only today's members would hide
  failures, which is called **survivorship bias**. Two runs now give the same history. Before, the
  list gained LNG and ROIV one day after our load.
- **Alternatives:** always use the newest, which is current but can change history unseen. Save every
  download in the database, which keeps all versions but needs a table. Pay for an official list.
- **If changed:** the load job rewrites companies, tickers and memberships to match the list.
- **Limits:** the list goes out of date until someone updates it. That is fine for the backtest, but
  the daily job (#14) needs new members, so decide then how to update. Nothing compares it with
  a second list yet.
- **Reason:** DOCUMENTED, comment beside `VERSION` and `docs/trd/data.md`.

### 7. Hand-written lists of renames and returning companies

- **Decided:** `RENAME_DATES`, `MISSING_RENAMES` and `REJOINED` in `api/sources/members.py`.
- **Solves:** the source lacks some renames. Code can't tell PG&E returning from a new SanDisk.
- **Alternatives:** match names, which fails on "Pacific Gas & Electric" and "PG&E". Match SEC
  numbers, which finds most returns, but Disney has two and share classes have one.
- **If changed:** a wrong match mixes two companies, and a missing one splits a company in two.
- **Limit:** the load job prints companies that share an SEC number (decision 27), but you decide.
  Undecided: `DPS`/`KDP`, `CHK`/`EXE`, `PX`/`LIN`, and `DISCA` and `DISCK`/`WBD`.
- **Reason:** DOCUMENTED, comments in the file and `docs/trd/data.md`.

### 8. One company with several membership periods

- **Decided:** a returning company keeps one ID, gets one `index_members` row per stay, and has
  prices through the gap. `Company.memberships`, `price_windows`.
- **Solves:** history stays whole, without pretending it was a member while it was out.
- **Alternatives:** a new ID per stay is simpler, but splits history. One long membership is wrong,
  and lets a backtest buy a stock that wasn't in the index.
- **If changed:** backtests could see the wrong members on a date.
- **Reason:** DOCUMENTED, `docs/trd/data.md`.

### 27. SEC numbers in their own table, with end dates

- **Decided:** `sec_numbers` links each security to one or more SEC numbers (CIK). The list is
  `api/sources/sec_numbers.csv`, read by `api/sources/sec.py`.
- **Solves:** financials (issue #6) are looked up by CIK, and a CIK survives renames.
- **Alternatives:** CIK as our ID breaks: GOOG and GOOGL share one, and Disney has two. One `cik`
  column holds only one number, so 26 securities would lose their older or newer reports. Looking
  numbers up on every load needs no list, but the SEC's ticker list lacks 121 of the 223 that left.
- **Why end dates:** Tyco's number became Johnson Controls' in 2016, and Dow Chemical still files
  reports. Without dates, two companies' financials would mix.
- **Checked:** all 726 companies have a number. 39 have more than 7 months without a report. They are
  new companies, late filers, or two banks that reported to the FDIC.
- **If changed:** only this table and the list, because prices use our own ID.
- **Limit:** a new member must be added to the list by hand. The load job prints any without a number.
- **Reason:** DOCUMENTED, `docs/trd/data.md` "SEC numbers" and the log below.

## Prices

### 9. Alpaca's free plan

- **Decided:** `api/sources/alpaca.py`, tested first with `api/check_data.py`.
- **Solves:** free daily prices since 2016, including companies that left. 1.1% of past members lacked
  full prices, against a 5% limit set in advance.
- **Alternatives:** EODHD is paid and is the named backup. Yahoo is free but unofficial and lacks most
  delisted stocks. CRSP is the academic standard, and expensive.
- **If changed:** a new `sources/` file, new corrections and a full re-check. Tables can stay.
- **Costs:** history starts in 2016, so the backtest is short, and the terms limit sharing and ML.
- **Reason:** DOCUMENTED, `docs/trd/data.md`, `docs/PRD.md`, commit `53f028e`.

### 10. Ask for exactly this ticker (`asof=-`)

- **Decided:** the default in `bars` and `official_closes`. Only prices from before joining ask for
  "the company that used this ticker on that date".
- **Solves:** Alpaca's default follows renames, and lost years of prices for Dow, Alcoa and others.
- **Alternatives:** the default is less code, but gives wrong or missing history.
- **If changed:** reused tickers get mixed up again.
- **Reason:** DOCUMENTED, `docs/trd/data.md` "Risks".

### 11. Store real prices and adjust when calculating

- **Decided:** `daily_prices` is unadjusted. `api/returns.py` applies events.
- **Solves:** adjusted prices are rewritten after every new split or dividend, so old data would
  change and contain knowledge of the future.
- **Alternatives:** adjusted prices are easier to use, but not repeatable. Storing both is
  convenient, but the two can disagree.
- **If changed:** past rankings could no longer be reproduced.
- **Watch out:** anyone charting raw prices will see false crashes on split days.
- **Reason:** DOCUMENTED, `docs/trd/data.md` "Splits and dividends".

### 12. Official open and close from the auctions

- **Decided:** `official_bars` replaces the bar's open and close with the exchange's auction prices.
  An auction price outside the day's low and high is ignored, which happened on 20 of 1.4 million rows.
- **Solves:** bars are wrong on hectic days. On 2020-03-12, 182 of 505 opens differed by more than
  0.5%. Kimco's was 38% too high, from a trade of 2,700 shares instead of the 122,272-share auction.
  The planned backtest trades at the open, so this would have changed its results.
- **Alternatives:** trust the bars, which needs about 6 times fewer requests.
- **If changed:** a full reload.
- **Limit:** the Yahoo check compares closes only, so nothing independent checks the opens.
- **Reason:** DOCUMENTED, `docs/trd/data.md`. The close is also in
  `docs/findings/issue-5-price-check.md` bug 3.

### 13. Prices from 400 days before joining to 45 days after leaving

- **Decided:** `BEFORE` and `AFTER` in `api/jobs/load_prices.py`.
- **Solves:** the 12-month trend needs earlier prices, and a held stock must still be sold after it
  leaves.
- **Alternatives:** full history for every stock is simpler to explain, but larger and has more
  reused-ticker problems. Membership days only would break the trend.
- **If changed:** a longer trend or holding period needs a reload.
- **Reason:** DOCUMENTED, comments beside the constants, issue #4, `docs/trd/data.md`.

### 14. Prices stored as floating-point numbers

- **Decided:** `Double` columns in `api/models.py`.
- **Solves:** fast, and what pandas uses.
- **Alternatives:** `NUMERIC` is exact, which matters for real money, but slower and awkward in pandas.
- **If changed:** a migration, and conversions before calculating.
- **Reason:** INFERRED. Fine for research. Think again before the paper-trading version.

## Splits, dividends and spin-offs

### 15. Every event becomes a ratio, cash, or both

- **Decided:** one `corporate_actions` table, and one formula in `api/returns.py`:
  `(price × ratio + cash) ÷ last close − 1`. A spin-off counts as cash at the new shares' first open.
- **Solves:** one formula covers every case, in both directions.
- **Alternatives:** a table per type is stricter but needs more code. Following the new shares after a
  spin-off is more realistic, but the portfolio must then hold stocks outside the 100.
- **If changed:** the formula, the split check and the Yahoo comparison all change together.
- **Reason:** DOCUMENTED as a rule in `docs/trd/data.md`. Why cash was chosen is INFERRED.

### 16. Corrections kept in code, with sources

- **Decided:** 32 fixes in `api/sources/corrections.py`, most with a company filing.
- **Solves:** Alpaca lacks some events and lists many old spin-offs as reverse splits.
- **Alternatives:** a database table is editable without a release, but loses code review. A paid
  source needs fewer fixes. Copying Yahoo is quick, but then Yahoo can't be our independent check.
- **If changed:** known errors return. Bath & Body Works would show -17% instead of +3%.
- **Limit:** two dividends have no filing.
- **Reason:** DOCUMENTED, the file's introduction, commit `7a00527`, issue #5.

### 17. ⚠ WEAK: a price check decides which splits are real

- **Decided:** `split_fits_price` rejects a split if the price moved as if it never happened.
- **Solves:** Alpaca's false splits, without checking each by hand.
- **Alternatives:** require a second source to agree, which is stronger but more work. Accept
  everything, which creates false crashes.
- **Why weak:** splits under 10% are too close to normal moves to judge: only 3 of 9 upside-down ones
  were caught. Rejections, missing spin-off prices and moves above 20% are only **printed**. That works
  while you read the output, but the planned daily job runs unattended. The only automatic stop is
  the 90% limit (decision 19), which can't notice one bad split.
- **If changed:** the known bad splits need another way to be caught.
- **Reason:** DOCUMENTED, `docs/trd/data.md`, `docs/findings/issue-5-price-check.md` bug 7.

### 18. Each event belongs to one company

- **Decided:** the old owner gets events up to the day a ticker changes hands, then the new owner does.
  `load_actions`.
- **Solves:** one spin-off was given to both Trane and Ingersoll-Rand, a false +77% day.
- **Alternatives:** match by CUSIP, a share class's own number. More precise, but we would need
  the CUSIP for every company and date.
- **If changed:** false gains on handover days.
- **Limit:** a new owner's event *on* the handover day still goes to the old owner.
- **Reason:** DOCUMENTED, `docs/trd/data.md` and findings bug 5.

## Loading and checking

### 19. Safe to repeat

- **Decided:** prices are inserted or updated (`save_prices`). Companies, tickers, memberships and
  events are replaced, inside a transaction. Events are kept if a new download has fewer than 90%
  as many (`FEWEST`).
- **Solves:** a crash or second run creates no duplicates, and a short download can't replace good
  events.
- **Alternatives:** rebuild into new tables and swap them, which is cleanest but slower. Append every
  version, which gives full history but more storage and harder queries.
- **If changed:** versioned data affects every query.
- **Limit:** updating never removes a price that a new rule would exclude. 732 rows were once deleted
  by hand. After such a change, load into an empty database.
- **Reason:** repeat safety is DOCUMENTED (issues #3 and #4, `README.md`). The 90% limit is in
  `docs/trd/data.md`; the number is a judgement.

### 20. Plain HTTP requests with retries and four workers

- **Decided:** `get`, `pages` and `WORKERS` in `api/sources/alpaca.py`.
- **Solves:** stays below 200 requests a minute and survives short failures.
- **Alternatives:** Alpaca's own package has less code to write, but one more dependency and less
  control. One request at a time is simpler, but slower.
- **If changed:** the limit is shared by all workers, so adding some needs a longer pause.
- **Reason:** the limit and retries are DOCUMENTED (code comments, issue #4). Not using Alpaca's package
  is INFERRED.

### 21. Yahoo as a second opinion, not a source

- **Decided:** `api/compare_yahoo.py` fails below a 99.9% match, or on any unexplained split day.
  `yfinance` is not a dependency.
- **Solves:** finds errors our own checks can't. The split rule exists because nine missed splits
  hid inside a 99.96% match.
- **Alternatives:** a paid second source covers delisted stocks. Hand checks are reliable but tiny.
- **If changed:** price errors would pass silently into the ranking.
- **Limit:** about 130 stocks can't be compared, mostly delisted ones. An error below 1 point is not seen.
- **Reason:** DOCUMENTED, the file's introduction, commit `46f92c0`, issue #5, findings.

### 22. Calculations take tables in and give tables back

- **Decided:** `api/returns.py` has no network or database code.
- **Solves:** easy to test, and the live job and backtest can share it.
- **Alternatives:** SQL is fast near the data but harder to test. Classes that load their own data are
  convenient, but hide what they depend on.
- **If changed:** tests need a database, and live and backtest results could drift apart.
- **Reason:** DOCUMENTED, `docs/TRD.md` rules 2 and 3.

### 23. Most tests use made-up tables, and saving is tested on PostgreSQL

- **Decided:** calculations are tested without a network or database. `api/test_load_database.py` runs the
  saving code on real PostgreSQL, in its own schema. CI has a PostgreSQL service.
- **Solves:** fast tests, and real ones for SQL that only PostgreSQL can run.
- **Alternatives:** SQLite can't run the loader's SQL. Faking the database would not have found the
  crash when two saved companies become one.
- **If changed:** loading errors are found on real data instead.
- **Limit:** locally these tests are skipped unless `TEST_DATABASE_URL` is set.
- **Reason:** DOCUMENTED, `docs/trd/operations.md`.

### 24. Alembic for table changes

- **Decided:** `api/migrations/`, run by hand with `alembic upgrade head`.
- **Solves:** tables can change without losing saved rankings, which can't be downloaded again.
- **Alternatives:** `create_all` is one line but can't change existing tables. Hand-written SQL is clear
  but has no tracking.
- **If changed:** risky once live rankings exist.
- **Reason:** DOCUMENTED, `docs/trd/operations.md`.

## Website and tools

### 25. Next.js, loading data on the server, with checked settings

- **Decided:** `web/src/env.ts` checks `API_URL`, and `web/src/instrumentation.ts` stops the server if it
  is wrong. Pages will load data on the server and check responses with Zod.
- **Solves:** a bad setting fails at once, and an API change gives a clear error.
- **Alternatives:** a plain React app is simpler but needs the API open to the browser. FastAPI
  templates mean one language, but less interactive pages. Types generated from the API avoid writing
  the response shapes twice, but add a build step.
- **If changed:** little today, because the only page is a placeholder.
- **Note:** `cacheComponents` and `partialPrefetching` are on in `web/next.config.ts` with no page using
  them. They affect how every data page must be written, so decide on them before issue #12.
- **Reason:** loading and Zod are DOCUMENTED (`docs/trd/web.md`). Choosing Next.js, and those two
  settings, is INFERRED.

### 26. Automatic checks before merging

- **Decided:** a pre-commit hook checks formatting and linting. CI repeats that, and adds types, tests and
  Docker builds. `.githooks/pre-commit`, `.github/workflows/ci.yml`.
- **Solves:** mistakes are caught early, and package versions are locked.
- **Alternatives:** CI only gives faster commits but later feedback.
- **If changed:** little breaks, but quality depends on memory.
- **Note:** CI builds the containers but doesn't start them. `api/Dockerfile` copies only `main.py` and
  `db.py`, so a missing folder would pass CI and fail on start.
- **Reason:** the setup is DOCUMENTED (`README.md`, `docs/trd/operations.md`). Tool choices are INFERRED.

## Planned, not built

These are still cheap to change.

| # | Decision | Solves | Main alternative and trade-off | If changed later | Reason |
|---|---|---|---|---|---|
| P1 | Use financials filed *before* the date, and keep every version | Stops the backtest from seeing the future (**look-ahead bias**) | Wait a fixed 45 or 90 days: simpler, less exact | Every past ranking changes | DOCUMENTED, `docs/trd/data.md` |
| P2 | Five factors, 20 points each, by position | Easy to explain, and one extreme value can't dominate | Fitted weights: may score better, but easily fits luck | New rule version | Rules set before results: DOCUMENTED, `docs/PRD.md`. These factors and equal weights: INFERRED |
| P3 | Remove banks, insurers, REITs, loss-makers and high debt, then take the 100 most traded | Comparable, easy-to-trade companies | Compare within each industry: keeps more, but groups are small | New rule version | Rules DOCUMENTED, `docs/PRD.md`. Reasons INFERRED |
| P4 | ⚠ WEAK: filter past dates by *today's* industry code | The only free one | Historical codes, from old filings or a paid source | Past stock lists change | DOCUMENTED as a limit, `docs/trd/ranking.md` |
| P5 | Live ranking and backtest share one function | The tested rules are the ones used | Two versions: more freedom, but they drift apart | The backtest proves less | DOCUMENTED, `docs/TRD.md` rule 3 |
| P6 | Rank at the close, trade at the next open, monthly | You can't trade on a price before knowing it | Trade at the same close: common, but unrealistic | All results change | DOCUMENTED, `docs/trd/backtest.md`. Monthly: INFERRED |
| P7 | 2022 onward is locked and run once | Stops tuning the rules to the answer | Walk-forward testing: uses more data, harder to explain | Can't be undone once seen | DOCUMENTED, `docs/PRD.md`, issue #26 |
| P8 | The database blocks edits to saved rankings | Our own bugs can't rewrite history | Rules in code: easier, but easy to bypass. Publishing a hash: proves it to others | Track record is less believable | DOCUMENTED, `docs/trd/jobs.md` |
| P9 | ⚠ WEAK: the daily job runs on a laptop | Free, no hosting | A small cloud server: reliable, but costs money and needs security | Missed days can never be filled | DOCUMENTED as a limit, `docs/PRD.md`, `docs/trd/jobs.md` |
| P10 | Live record before the backtest | Every day not recorded is lost | Backtest first: learn sooner if the idea works | Fewer live days | DOCUMENTED, `docs/TRD.md` "Milestones" |
| P11 | The API only returns saved results | Fast pages, and what you see is what was recorded | Calculate on request: flexible, but results can differ from the record | More load and more risk | DOCUMENTED, `docs/TRD.md` rule 4. Break-even is calculated on request |

## Weak spots

Fixed on 2026-12-25: opening prices (12), no tests of saving (23), too few events (19) and
a member list that changes between runs (6).

Left for later. All four were checked against the code, documents and issues on 2026-12-25, and are still true:

| Problem | Decision | Fix it before | Why not now |
|---|---|---|---|
| Problems are only printed | 17 | The daily job (#14) | You read the output of every load today |
| `tickers` doesn't mean what its name says | 5 | The stock page (#27) | Nothing looks up a ticker by date yet |
| Today's industry code used for past dates | P4 | Trusting the backtest (#20) | No industry code is stored yet |
| The laptop must wake between the close and the next open, or the day is lost | P9 | The first live day (#15) | There is no daily job yet |

## Where the documents and code disagree

- `docs/TRD.md` "What exists today" lists only the health check, and not the loader, tables or checks.
- `docs/TRD.md` rule 1 says only `sources` downloads. `api/check_data.py` (SEC) and
  `api/compare_yahoo.py` (Yahoo) do too.

## Log

New decisions go here: date, options, choice and reason.

| Date | Decision | Options considered | Reason |
|---|---|---|---|
| 2026-12-25 | Fix the member list to one version | Newest every time; fixed version; save each download | Same history on every run. One line, easy to undo |
| 2026-12-25 | Store the official open as well as the close | Bar open; auction open | Owner's choice. The backtest trades at the open |
| 2026-12-25 | The member list decides which securities exist | One-off merge script; load job updates them | The next list update needs the same step |
| 2026-12-25 | Store SEC numbers in a separate table | CIK as the ID; a `cik` column; a separate table | Owner's choice. Handles companies with two numbers and share classes with one |
| 2026-12-25 | Give each SEC number an end date | Number only; number and end date | Without it, Johnson Controls gets Tyco's reports |
