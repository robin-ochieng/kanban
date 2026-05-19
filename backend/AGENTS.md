# Backend

FastAPI app served by uvicorn inside a Docker container. Python deps managed with `uv`. SQLite + SQLModel for storage. See `../docs/DATABASE.md` for the schema design.

## Stack

- Python 3.12
- FastAPI
- uvicorn (with the `standard` extras)
- pydantic v2
- SQLModel (SQLAlchemy + pydantic) for the ORM
- bcrypt (used directly — not via passlib, which has compatibility issues with bcrypt 5.x)
- openai SDK for AI calls (reads `OPENAI_API_KEY` from env; default model `gpt-4.1`)
- starlette `SessionMiddleware` (signed cookie sessions) — pulls in `itsdangerous`
- python-dotenv (env file is passed in via `docker run --env-file`)
- pytest + httpx for tests

## Layout

- `pyproject.toml` — uv-managed. `[tool.uv] package = false` marks this as a deps-only manifest, not a buildable package
- `app/main.py` — FastAPI app, middleware, auth routes, lifespan that calls `init_db()`, static mount. Includes `board_router`. API routes are declared before the `/` static mount so they take precedence
- `app/auth.py` — `hash_password` / `verify_password` (bcrypt), `authenticate(session, username, password)` DB lookup, and the `require_user` session dependency
- `app/db.py` — engine, `get_session` dependency, `init_db()` that creates tables and seeds the default user, board, and 5 columns on first boot. SQLite FK pragma is enabled per connection via a SQLAlchemy `connect` listener
- `app/models.py` — SQLModel classes: `User`, `Board`, `Column`, `Card`, `Conversation`. Relationships use `cascade_delete=True` and `ondelete="CASCADE"`. Columns have a `UNIQUE(board_id, position)` constraint; conversations have a `CHECK role IN ('user','assistant')` constraint. Cards do not have a unique position constraint (would conflict with multi-row reorder operations)
- `app/board.py` — `APIRouter` mounted at `/api/board` with the CRUD routes and the `_move_card` reorder helper
- `app/ai.py` — OpenAI client factory (`get_client()`) and `parse_chat(messages, response_format)` wrapping `client.chat.completions.parse(..., response_format=PydanticModel)`. Tests monkeypatch `app.ai.parse_chat`
- `app/chat.py` — `APIRouter` at `/api/chat` plus the pydantic op models (`AddCardOp`, `UpdateCardOp`, `DeleteCardOp`, `MoveCardOp`, `RenameColumnOp` discriminated by `type`) and `AIResponse`. `apply_op` dispatches per op type; raises `OpError` on bad references. Move ops reuse `_move_card` from `board.py`
- `static/` — populated by the Next.js static export at Docker build time; locally only `.gitkeep` lives here
- `tests/conftest.py` — in-memory SQLite engine, seeded session, `client` and `auth_client` fixtures. Overrides `get_session` so route handlers use the test session
- `tests/test_health.py` / `test_auth.py` / `test_board.py` / `test_chat.py` — pytest

## Endpoints

Public:

- `GET /api/health` — `{"status":"ok"}`
- `POST /api/auth/login` — `{username, password}` → 200 `{username}` + HttpOnly session cookie, or 401
- `POST /api/auth/logout` — clears the cookie
- `GET /api/auth/me` — `{username}` or 401

Protected (`Depends(require_user)`):

- `GET /api/board` — full board state matching the frontend `BoardData` shape (`{id, name, columns[], cards{}}`). Ids are serialized as strings
- `PUT /api/board/columns/{column_id}` — body `{title}`. 404 if column doesn't belong to the user's board
- `POST /api/board/cards` — body `{column_id, title, details?}`. Appends to the end of the column. 201 with the new card
- `PUT /api/board/cards/{card_id}` — body `{title?, details?, column_id?, position?}`. Any combination of fields. Move/reorder triggers `_move_card`, which re-compacts both source and destination column positions
- `DELETE /api/board/cards/{card_id}` — 204. Re-compacts the column's positions afterward
- `POST /api/chat` — body `{message: str}`. Loads conversation history + current board, sends a system prompt with the board JSON to OpenAI, parses an `AIResponse` (reply + ops). Applies all ops inside a single DB transaction (rollback on any bad op); persists the user message + assistant reply only on success. Returns `{reply, board}` where `board` is the post-mutation state. If the OpenAI call fails or an op references an unknown id, returns a "Sorry…" reply with the unchanged board and saves nothing.
- `GET /api/chat/history` — returns `[{role, content}, ...]` for the current user, oldest first. Used by the frontend sidebar to rehydrate on load.

## Session config

`SessionMiddleware` with:

- `secret_key` from env var `SECRET_KEY` (defaults to a dev value)
- `same_site="lax"`
- `https_only=False` (the MVP runs on `http://localhost`)

## Database

- Default URL: `sqlite:////app/pm.db` (the Docker WORKDIR). Override with `DATABASE_URL` env var
- `init_db()` runs on FastAPI startup: `SQLModel.metadata.create_all(engine)` + seed (user `user`/bcrypt-hashed `password`, board "My Board", 5 default columns) when the users table is empty
- Foreign keys are turned on per connection via a SQLAlchemy `connect` event listener (`PRAGMA foreign_keys=ON`)
- Data does not persist across container rebuilds — `pm.db` lives inside the container with no volume mount. Adding a volume to the start scripts is a future call

## Run

Always via the scripts in `../scripts/`. See `../scripts/AGENTS.md`.

## Tests

From `backend/`:

```bash
uv run pytest
```

Every test uses an in-memory SQLite seeded with the same data as production. Auth-required routes are verified for both the happy path and 401 without a cookie. Reorder/delete tests assert positions get re-compacted.

## What changes in later parts

The MVP is feature-complete. Next steps that aren't planned but worth considering: volume-mount `pm.db` so data survives container rebuilds, swap bcrypt for argon2, add Alembic if the schema starts to evolve, switch the OpenAI client to use streaming + SSE in `/api/chat` if reply latency feels long in practice.
