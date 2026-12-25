# Trading

- `web/`: Next.js, TypeScript, Zod, oxlint, Prettier, Vitest
- `api/`: FastAPI, SQLAlchemy (Postgres), Ruff, pytest. Owns the database.

## Setup

Needs Node 24, pnpm, uv and Docker.

```sh
git config core.hooksPath .githooks   # once per clone: enables the pre-commit hook
cp web/.env.example web/.env.local
cp api/.env.example api/.env
(cd web && pnpm install)
(cd api && uv sync)
```

## Develop

```sh
docker compose up -d db
cd api && uv run uvicorn main:app --reload   # http://localhost:8000/docs
cd web && pnpm dev                           # http://localhost:3000
```

Run everything in containers instead: `docker compose up --build`

## Load data

Needs free Alpaca paper keys in `api/.env`. Takes about half an hour and is safe to repeat.

```sh
cd api
uv run alembic upgrade head            # create or update the tables
uv run python -m jobs.load_prices      # S&P 500 members and prices since 2016
uv run --with yfinance python compare_yahoo.py   # check the returns against Yahoo Finance
```

## Check

```sh
cd web && pnpm format:check && pnpm lint && pnpm typecheck && pnpm test && pnpm build
cd api && uv run ruff format --check && uv run ruff check && uv run pytest
```

Five tests need PostgreSQL and are skipped without it. To include them, start the database and run:

```sh
cd api && TEST_DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/trading uv run pytest
```
