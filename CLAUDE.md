# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A single-container Kanban MVP: NextJS frontend (static export) + Python FastAPI backend + SQLite, talking to OpenAI `gpt-4.1` via Structured Outputs so an AI sidebar can mutate the board. See `AGENTS.md` for the original requirements and `docs/PLAN.md` for the 10-part build plan; both directories also have their own `AGENTS.md` files.

## Run

Everything runs in Docker — there is no local dev path for the backend. Build + run from project root:

```
.\scripts\start.ps1   # Windows
./scripts/start.sh    # Mac/Linux
```

`start.*` does `docker build -t pm-app .` then `docker run --rm --name pm-app -p 8000:8000 --env-file .env pm-app`. App at `http://localhost:8000/`. Stop with `scripts/stop.*` or Ctrl-C (the container uses `--rm`).

Required `.env` keys at project root: `OPENAI_API_KEY` (and optionally `SECRET_KEY` for session signing).

Seed login: `user` / `password` (created on first DB boot by `init_db()` in `backend/app/db.py`).

Frontend-only dev (no backend changes): `cd frontend && npm run dev` — UI hot-reloads but API calls go to whatever is at port 8000.

## Tests

Backend (from `backend/`): `uv run pytest` — fully in-process, uses an in-memory SQLite seeded by `tests/conftest.py`. Single test: `uv run pytest tests/test_board.py::test_create_card`.

Frontend (from `frontend/`):
- `npm run test:unit` — vitest (jsdom). Single file: `npm run test:unit -- src/lib/api.test.ts`.
- `npm run test:e2e` — Playwright; **requires the Docker container running** on port 8000. `baseURL` is `http://localhost:8000` and there is no `webServer` block, so start the container in another terminal first.
- `npm run test:all` — unit then e2e.

## Architecture

### One container, two stages

`Dockerfile` has a `node:20-alpine` stage that runs `npm ci && npm run build` (Next.js with `output: "export"`) and a `python:3.12-slim` stage that `uv sync`s the backend and copies the static export into `/app/static/`. FastAPI mounts that directory at `/` after the API routes are registered, so there is exactly one server on port 8000 serving both API and UI.

### Backend layout (`backend/app/`)

- `main.py` — app, `SessionMiddleware`, auth routes, lifespan calling `init_db()`. API routes are declared **before** the `StaticFiles` mount at `/` so they take precedence.
- `db.py` — engine + `get_session` + `init_db()`. SQLite FKs are enabled per-connection via a SQLAlchemy `connect` listener (`PRAGMA foreign_keys=ON`). On first boot seeds user `user`, an empty `My Board`, and 5 columns (Backlog, Discovery, In Progress, Review, Done).
- `models.py` — SQLModel classes (`User`, `Board`, `Column`, `Card`, `Conversation`) with `cascade_delete=True` + `ondelete="CASCADE"`. Columns have `UNIQUE(board_id, position)`; cards intentionally do **not** (would conflict with multi-row reorders).
- `auth.py` — bcrypt directly (not passlib — passlib has bcrypt 5.x compat issues). `require_user` reads `request.session["user"]`.
- `board.py` — `/api/board` CRUD. `_move_card` re-compacts positions in both source and destination columns; `_serialize_board` returns the exact `BoardData` shape the frontend expects, with **ids serialized as strings** (DB PKs are ints; the frontend uses opaque string ids).
- `chat.py` — `/api/chat` and `/api/chat/history`. Defines `KanbanOp` as a discriminated union (`add_card | update_card | delete_card | move_card | rename_column`) and `AIResponse = {reply, ops}`. Calls `ai.parse_chat(messages, AIResponse)`, then applies every op via `apply_op` inside one transaction — any `OpError` rolls back AND skips persisting the conversation, returning the unchanged board with a "Sorry…" reply. Reuses `_move_card`, `_serialize_board`, `_user_board`, `_current_user` from `board.py`.
- `ai.py` — `OpenAI` client factory + `parse_chat(messages, response_format)` wrapping `client.chat.completions.parse(..., response_format=PydanticModel)`. Tests monkeypatch `app.ai.parse_chat`.

### Frontend layout (`frontend/src/`)

- `app/page.tsx` → `<AppShell />` calls `getMe()` and renders `<LoginForm />` or `<KanbanBoard />`.
- `components/KanbanBoard.tsx` — loads via `getBoard()`; every mutation calls the matching `api.ts` helper then refetches. Drag-end is the one exception: applies `moveCardLocal` (pure helper from `lib/kanban.ts`) immediately so the card doesn't snap back, then PUTs and refetches; failure path is corrected by the refetch.
- `components/AIChatSidebar.tsx` — mounted by `KanbanBoard` with `onBoardChange={setBoard}`. `/api/chat` returns the post-mutation board, so the sidebar swaps it in directly instead of triggering a refetch.
- `lib/api.ts` — typed fetch wrappers; `HttpError` class; handles 204 on DELETE.
- `lib/kanban.ts` — `BoardData`/`Card`/`Column` types + `moveCard` pure helper.

### ID convention at the API boundary

DB primary keys are integers. The frontend treats card/column ids as opaque strings (React keys, DnD identifiers). Every API response serializes ids with `str(...)`; payloads accept strings and `int(...)` them inside the route. Don't break this contract.

### Data persistence

The start scripts mount the named docker volume `pm-data` at `/app/data` and pass `DATABASE_URL=sqlite:////app/data/pm.db`, so the database survives container rebuilds. To wipe the board, `docker volume rm pm-data` (after stopping the container). The fallback `DATABASE_URL` in `backend/app/db.py` is `sqlite:////app/pm.db` (no volume) — only hit if the start scripts are bypassed.

## Conventions (from AGENTS.md)

- No emojis anywhere — code, commits, docs, UI.
- Latest library versions; idiomatic for today.
- Keep it simple — no defensive programming, no speculative features, no abstractions you don't need yet. README/docs stay minimal.
- Root-cause first when something breaks — prove with evidence before fixing. Don't guess.

### Palette (`frontend/src/app/globals.css`)

`--accent-yellow #ecad0a` · `--primary-blue #209dd7` · `--secondary-purple #753991` (submit buttons, user message bubbles) · `--navy-dark #032147` (headings) · `--gray-text #888888` (labels).
