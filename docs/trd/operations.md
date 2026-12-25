# Operations

## Running

Local only for now, using the existing `compose.yaml`. All ports are bound to
`127.0.0.1`, so nothing is reachable from other devices. Docker Desktop's WSL
integration must be turned on.

`api/Dockerfile` copies only `main.py` and `db.py`. It must copy the new folders too
when they are added, or the container will fail to start.

## Secrets

- `api/.env` holds `DATABASE_URL`, `ALPACA_KEY_ID` and `ALPACA_SECRET_KEY`. Git already
  ignores it. `.env.example` lists the names without real values.
- Use Alpaca **paper** keys only. Version 1 contains no code that places orders.
- The SEC asks automated clients to identify themselves. We send a generic app name,
  with no personal details, and this worked in a first test.

## New packages, each added when needed

| Package | For | Issue |
|---|---|---|
| `httpx2` | Downloads. Already installed for tests, so it only moves to the main list | #4 |
| `pandas` | Calculations on tables | #5 |
| `alembic` | Tracks database changes, so live rankings survive them | #2 |
| `bt`, `alphalens-reloaded` | Checking our results. Development only | #23 |

We haven't checked that `bt` and `alphalens-reloaded` work with our Python and pandas.

## Tests and CI

CI already runs formatting, linting, types, tests and Docker builds. Two changes:

- Calculation tests use small made-up tables, with no network or database.
- Tests that save data need real PostgreSQL. CI has one. Locally they are skipped unless
  `TEST_DATABASE_URL` is set. They use their own schema, never the app's tables.

## Backup

Prices and financials can be downloaded again, but live rankings can't. From issue #16
the daily job also writes a database backup (`pg_dump`) outside the Docker volume.
`docker compose down -v` deletes the database, so never run it without a backup.
