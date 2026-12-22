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

## Check

```sh
cd web && pnpm format:check && pnpm lint && pnpm typecheck && pnpm test && pnpm build
cd api && uv run ruff format --check && uv run ruff check && uv run pytest
```
