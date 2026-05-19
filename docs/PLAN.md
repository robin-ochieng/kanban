# Project Plan

10-part plan to build the Project Management MVP described in `AGENTS.md`. Each part has substeps as a checklist, success criteria, and tests. Work on parts in order; do not start a later part until the previous one's success criteria are met.

## Architectural decisions

These were resolved up front to remove ambiguity from the parts below.

- **Storage**: SQLite with proper relational tables. Part 5 documents the schema; example JSON of API responses appears in the doc.
- **Auth**: Real `users` table from day 1. Seed one user `user` with bcrypt-hashed `password`. Backend validates against the DB. Part 4 ships with a hardcoded check; Part 6 replaces it with the DB lookup.
- **Frontend serve**: Static export. `output: 'export'` in `next.config.ts`, `next build` produces `out/`, FastAPI mounts it at `/`. No SSR.
- **Dev workflow**: Always run inside Docker. Scripts in `scripts/` are the only entrypoint.
- **AI chat history**: Persisted in DB in a `conversations` table.
- **AI delivery**: One-shot JSON response (no streaming).
- **Card schema**: Minimal — `{id, title, details}` plus `column_id` and `position` in the DB.

---

## Part 1: Plan

Enrich this document with substeps, tests, and success criteria per part. Create `frontend/AGENTS.md` describing the existing frontend code. Get user approval before starting Part 2.

- [x] Review `AGENTS.md` and the original sketch of `docs/PLAN.md`
- [x] Resolve ambiguities (storage, auth, serve strategy, dev workflow, AI delivery, card schema)
- [x] Enrich `docs/PLAN.md` with detailed checklists, success criteria, tests
- [x] Write `frontend/AGENTS.md`
- [ ] User signs off on the enriched plan

**Success**: User approves the enriched plan and the frontend `AGENTS.md`. No code yet.

**Tests**: N/A (planning).

---

## Part 2: Scaffolding (Docker + FastAPI + scripts + hello world)

Stand up the Docker container, FastAPI backend, and start/stop scripts. Backend serves a placeholder HTML page that calls a health endpoint, proving the whole stack works locally.

- [ ] `backend/pyproject.toml` declares FastAPI, uvicorn, pydantic, python-dotenv; managed via `uv`
- [ ] `backend/app/main.py`: FastAPI app with `GET /api/health` → `{"status":"ok"}`, plus `StaticFiles` mount at `/` serving `backend/static/`
- [ ] `backend/static/index.html`: placeholder page that fetches `/api/health` via JS and shows the result
- [ ] `Dockerfile` at project root: `python:3.12-slim` base, installs `uv`, copies backend, exposes 8000, runs `uv run uvicorn app.main:app --host 0.0.0.0 --port 8000`
- [ ] `.dockerignore` excludes `node_modules`, `.next`, `out`, `.git`, `__pycache__`, `.venv`, `test-results`
- [ ] `scripts/start.sh` (Mac/Linux) and `scripts/start.ps1` (Windows): `docker build` then `docker run --rm --name pm-app -p 8000:8000 --env-file .env pm-app`
- [ ] `scripts/stop.sh` and `scripts/stop.ps1`: `docker stop pm-app`
- [ ] Update `scripts/AGENTS.md` and `backend/AGENTS.md` with descriptions of the new files

**Success**: `scripts/start.ps1` (or `.sh`) brings the container up; `http://localhost:8000/` shows the placeholder page with "API status: ok" rendered after the JS fetch; `scripts/stop.ps1` cleanly stops it.

**Tests**:
- Backend `pytest`: `GET /api/health` returns 200 with `{"status":"ok"}`
- Manual smoke: run start script, hit `/`, run stop script

---

## Part 3: Frontend served from FastAPI

Statically build the existing Next.js frontend and have FastAPI serve it at `/`. The demo Kanban board should appear at root.

- [ ] Set `output: 'export'` in `frontend/next.config.ts`
- [ ] Add a Node build stage to the `Dockerfile` (`node:20-alpine`): runs `npm ci && npm run build`; the resulting `frontend/out/` is copied into the Python stage at `backend/static/`
- [ ] Delete the placeholder `backend/static/index.html` (the Next.js export replaces it)
- [ ] Confirm `KanbanBoard` renders correctly under static export (no server-only features in use)
- [ ] Update `frontend/AGENTS.md` to note the static export config
- [ ] Point `playwright.config.ts` `baseURL` to `http://localhost:8000`

**Success**: One `docker build` + `docker run` (via the start script) produces a container that serves the Kanban demo at `/`. Drag/drop works. `/api/health` still answers.

**Tests**:
- `npm run test:unit` passes (existing vitest tests untouched)
- `npm run test:e2e` passes against the running container

---

## Part 4: Sign-in (hardcoded credentials, session cookie)

Add a login screen guarding the board. Credentials are checked in-memory in this part; Part 6 swaps to DB-backed once the users table exists.

- [ ] Backend deps: `passlib[bcrypt]` (for later DB hashing) and `itsdangerous` or starlette `SessionMiddleware` for signed session cookies
- [ ] Hardcoded check in this part: username `user`, password `password`
- [ ] `POST /api/auth/login` → sets HttpOnly session cookie on success; 401 on failure
- [ ] `POST /api/auth/logout` → clears the cookie
- [ ] `GET /api/auth/me` → 200 `{username}` if signed in, else 401
- [ ] FastAPI dependency `require_user` that 401s any protected route without a session
- [ ] Frontend: `/login` route with a form posting to `/api/auth/login`
- [ ] Frontend: app shell checks `/api/auth/me` on mount; redirects to `/login` on 401
- [ ] Frontend: logout button in the header that posts `/api/auth/logout`

**Success**: Hitting `/` while signed-out redirects to login. Wrong creds show an inline error. Correct creds reveal the board. Logout returns to login. Session cookie is `HttpOnly`.

**Tests**:
- Backend pytest: login success, login fail (wrong username, wrong password), `me` with/without cookie, logout clears cookie
- Frontend vitest: login form renders, submits, shows error on failure
- Playwright e2e: full login → board → logout flow

---

## Part 5: Database modeling (design doc, no code)

Propose the relational schema and get sign-off before writing any DB code in Part 6.

- [ ] Write `docs/DATABASE.md` with the schema:
  - `users(id, username UNIQUE, password_hash, created_at)`
  - `boards(id, user_id FK, name, created_at)`
  - `columns(id, board_id FK, title, position)`
  - `cards(id, column_id FK, title, details, position, created_at, updated_at)`
  - `conversations(id, user_id FK, role CHECK IN ('user','assistant'), content, created_at)`
- [ ] Document ORM choice. Recommendation: `SQLModel` (FastAPI-native, minimal boilerplate)
- [ ] Include example JSON of `GET /api/board` response (this satisfies the "save as JSON" line from the original PLAN sketch: the doc documents API shape in JSON, while storage is SQLite)
- [ ] Document init/seeding: on startup, `CREATE TABLE IF NOT EXISTS …`; if no users exist, seed `user` with bcrypt-hashed `password` and an empty default board with the five demo columns (Backlog, Discovery, In Progress, Review, Done)
- [ ] User reviews `docs/DATABASE.md` and signs off

**Success**: `docs/DATABASE.md` exists and is approved by the user. No DB code yet.

**Tests**: N/A (design doc).

---

## Part 6: Backend API for the Kanban

Implement the schema from Part 5 with SQLModel, replace the hardcoded auth check with a DB lookup, and add CRUD routes for the board.

- [ ] Add `sqlmodel` to backend deps
- [ ] `backend/app/db.py`: engine pointed at `pm.db` (created if missing), session dependency, `init_db()` that creates tables and seeds the default user + default board
- [ ] `backend/app/models.py`: SQLModel classes matching the schema (`User`, `Board`, `Column`, `Card`, `Conversation`)
- [ ] Replace Part 4's hardcoded login check with a DB lookup + `bcrypt.verify`
- [ ] Routes (all behind `require_user`):
  - `GET /api/board` → `{columns: [...], cards: {id: {...}}}` matching the frontend `BoardData` shape
  - `PUT /api/board/columns/{id}` → rename column (body: `{title}`)
  - `POST /api/board/cards` → create card (body: `{column_id, title, details}`)
  - `PUT /api/board/cards/{id}` → update title / details / column_id / position
  - `DELETE /api/board/cards/{id}` → delete card
- [ ] Hook `init_db()` into FastAPI startup

**Success**: `pm.db` is created automatically on first run. Login still works (now DB-backed). All board CRUD operations work via `curl`.

**Tests**: pytest with a per-test temp SQLite (in-memory or tmp file):
- Happy path for every route
- Auth-required check (401 without cookie)
- Invalid-id check (404)

---

## Part 7: Wire frontend to backend

Replace the frontend's demo `initialData` with real API calls, persisting every change.

- [ ] `frontend/src/lib/api.ts`: typed fetch helpers — `getBoard()`, `renameColumn(id, title)`, `createCard(...)`, `updateCard(...)`, `deleteCard(...)`, `moveCard(...)`
- [ ] `KanbanBoard.tsx`: replace `initialData` with `getBoard()` on mount; show a brief loading state
- [ ] Wire every mutation (column rename, add / edit / delete card, drag-drop) to the matching API call; refetch on success (no optimistic UI for MVP — keep it simple)
- [ ] Error display: a single dismissable banner when any API call fails
- [ ] Update vitest tests to mock `fetch`
- [ ] Update playwright e2e to assert persistence across reload

**Success**: Any change made on the board survives a full page reload. Drag-drop persists. No console errors.

**Tests**:
- Vitest unit: each helper in `api.ts`
- Vitest integration: `KanbanBoard` with mocked fetch (loads, mutates, errors)
- Playwright e2e: add card → reload → card still there; drag card to new column → reload → still in new column

---

## Part 8: AI connectivity sanity check

Prove the OpenAI call works end-to-end inside Docker with a trivial "2+2" test before building the chat feature.

- [ ] Add `openai` package to backend deps
- [ ] `backend/app/ai.py`: factory for an OpenAI client (SDK reads `OPENAI_API_KEY` from env by default), default model `gpt-4.1`
- [ ] Temporary `GET /api/ai/health` (dev-only, behind `require_user`): sends `"What is 2+2?"`, returns the model's reply verbatim
- [ ] Confirm `.env` is loaded inside the container (`docker run --env-file .env` already handles this)

**Success**: signed-in `curl http://localhost:8000/api/ai/health` returns a reply containing `4`.

**Tests**:
- pytest with the `openai` client mocked: assert the request shape (model, messages)
- Manual integration run against the real OpenAI API (not in CI)

---

## Part 9: AI with full Kanban context + Structured Outputs

Extend the AI endpoint so it always receives the current board JSON and conversation history, and can respond with structured operations that mutate the board.

- [ ] Pydantic models for structured output:
  - `KanbanOp` — discriminated union: `add_card`, `update_card`, `delete_card`, `move_card`, `rename_column`
  - `AIResponse = {reply: str, ops: list[KanbanOp]}` (empty list means no board change)
- [ ] `POST /api/chat`:
  - Body: `{message: str}`
  - Loads conversation history for the current user from `conversations` table
  - Loads current board (same shape as `GET /api/board`)
  - System prompt explains the board, lists available ops, requires structured output
  - Calls OpenAI with `response_format` set to `AIResponse`
  - Validates with Pydantic; if invalid, returns `{reply: "Sorry, I couldn't process that.", board: <unchanged>}` and logs the failure
  - Applies all ops inside a single DB transaction (rolls back on any error)
  - Persists the user message and assistant reply in `conversations`
  - Returns `{reply, board}` (board is the post-mutation state)
- [ ] Remove `/api/ai/health` or gate it behind a debug flag

**Success**: `POST /api/chat {"message":"add a card called 'Test' to Backlog"}` returns a reply AND the board contains the new card. Asking "what's on my board?" returns a reply with no ops and no board change. History is used (e.g., follow-up "delete it" works without re-naming the card).

**Tests**: pytest with mocked OpenAI responses covering each op kind, invalid ops (e.g., move to non-existent column), and pure Q&A (no ops). Assert DB state after each.

---

## Part 10: AI sidebar widget

Add a chat sidebar so the user can talk to the AI from inside the app. AI-driven board changes update the UI automatically.

- [ ] Backend: `GET /api/chat/history` returns messages for the current user, oldest first
- [ ] Frontend components:
  - `AIChatSidebar` — collapse / expand on right edge
  - `MessageList` — scrollable history
  - `MessageBubble` — distinct styling for user vs assistant
  - `ChatInput` — textarea + submit, Enter sends, Shift+Enter newline
  - `ThinkingIndicator` — shown while waiting for the reply
- [ ] On mount: `GET /api/chat/history` populates the message list
- [ ] On submit: `POST /api/chat`; show "AI is thinking..." until the reply lands
- [ ] On reply: append the user + assistant messages to the list; replace local board state with the `board` returned from `/api/chat`
- [ ] Apply the palette: purple `#753991` for submit, blue `#209dd7` for accents, dark navy `#032147` for headings, gray `#888888` for labels, yellow `#ecad0a` for the sidebar accent line

**Success**: Sidebar opens and closes smoothly. Conversation persists across reload. "Create a card called Foo in Backlog" causes the card to appear on the board within ~1 second of the AI reply.

**Tests**:
- Vitest: render messages, submit form, loading state shows then clears
- Playwright e2e: send "add a card called Demo to Backlog", assert the card appears on the board
- Backend pytest: `/api/chat/history` returns messages in correct chronological order
