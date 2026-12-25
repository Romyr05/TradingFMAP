# Tradevision: technical requirements (TRD)

How we build what [PRD.md](PRD.md) asks for. Nothing here exists yet unless it is
listed under "What exists today".

| Concern | File | Answers |
|---|---|---|
| Data | [trd/data.md](trd/data.md) | Where data comes from, how it is stored, what was known when |
| Ranking | [trd/ranking.md](trd/ranking.md) | How a score is calculated |
| Backtest | [trd/backtest.md](trd/backtest.md) | How past results, fees and comparisons work |
| Jobs | [trd/jobs.md](trd/jobs.md) | What runs daily, and what happens when it fails |
| API | [trd/api.md](trd/api.md) | What the website can ask for |
| Web | [trd/web.md](trd/web.md) | Pages and what each one shows |
| Operations | [trd/operations.md](trd/operations.md) | Docker, secrets, tests, CI |

## How it fits together

```text
Alpaca (prices) ─┐
SEC (financials) ┼─> sources ─> PostgreSQL ─> ranking ─> PostgreSQL ─> API ─> Web
S&P 500 list ────┘                  └──────> backtest ──────┘
```

## Where the code goes

One Python project in `api/`, with a folder per concern:

```text
api/
  main.py, db.py    exist today
  models.py         database tables
  sources/          downloads from Alpaca, SEC and the member list
  ranking/          filters and scores
  backtest/         simulated trading, fees, comparisons
  jobs/             commands that run the steps in order
  routes/           read-only web endpoints
web/src/app/        pages
```

Folders are created in the milestone that needs them, not in advance.

| Option | For | Against |
|---|---|---|
| **A. Folders inside `api/` (chosen)** | One set of packages, one Docker image, matches the README ("api owns the database") | The API image also carries pandas |
| B. Separate `engine/` project | Stronger separation, smaller API image | Two projects sharing the same tables, more setup |
| C. Separate services | Can scale separately | Far too much for one user |

## Rules that keep concerns separate

1. `sources` is the only code that downloads anything.
2. `ranking` and `backtest` calculations take tables in and give tables back. No
   network or database calls, so they are easy to test.
3. The live job and the backtest call **the same** ranking function.
4. `routes` only reads saved results. It never calculates a score.
5. The website only talks to the API, never to the database.

## What exists today

- `api/`: FastAPI with a database connection, `/health` and 2 tests
- `web/`: Next.js with a placeholder page, a checked `API_URL` and 2 tests
- `compose.yaml` (database, API, web), CI and a pre-commit hook

## Milestones

The core flow comes first: raw data to a ranking on a web page. Features build on it.
Each milestone's tasks and their order are GitHub issues.

| # | Milestone | Issues | Finished when |
|---|---|---|---|
| 1 | [Foundations](https://github.com/Romyr05/TradingFMAP/milestone/1) | #1-#5 | Trusted prices and S&P 500 history are in the database |
| 2 | [Core flow](https://github.com/Romyr05/TradingFMAP/milestone/2) | #6-#12 | One real ranking goes from raw data to the web page |
| 3 | [Live track record](https://github.com/Romyr05/TradingFMAP/milestone/3) | #13-#18 | Rankings are saved daily by themselves and cannot be changed |
| 4 | [Backtest](https://github.com/Romyr05/TradingFMAP/milestone/4) | #19-#26 | Past results are tested, and 2022 onward has been run once |
| 5 | [MVP](https://github.com/Romyr05/TradingFMAP/milestone/5) | #27-#31 | Version 1 is done, as defined in the PRD |

The live track record comes before the backtest because missed days are never filled in.

## How we work

- One issue = one branch = one pull request, made of small commits.
- Start an issue only when the issues blocking it are closed.
- Each pull request passes CI and works by itself, so it can be reviewed and reverted alone.
- Database changes are shown before they are applied.
