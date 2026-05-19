# Database design

SQLite with a relational schema, accessed via SQLModel. One file (`pm.db`) created on first run inside the container at `/app/pm.db`.

## Why SQLite + SQLModel

- **SQLite**: zero-ops, single file, ships with Python's stdlib. Fits the MVP scope (single user, single board, low write volume).
- **SQLModel**: FastAPI-native ORM by FastAPI's author. Pydantic + SQLAlchemy in one class definition, so request/response shapes and DB rows share a model. No separate Pydantic schemas to maintain.

If we outgrow SQLite later, SQLModel sits on SQLAlchemy, so moving to Postgres is a connection-string change plus a real migration tool (Alembic). Not a concern today.

## Schema

```
users
  id              INTEGER PRIMARY KEY
  username        TEXT    UNIQUE NOT NULL
  password_hash   TEXT    NOT NULL                  -- bcrypt
  created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP

boards
  id              INTEGER PRIMARY KEY
  user_id         INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE
  name            TEXT    NOT NULL
  created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP

columns
  id              INTEGER PRIMARY KEY
  board_id        INTEGER NOT NULL REFERENCES boards(id) ON DELETE CASCADE
  title           TEXT    NOT NULL
  position        INTEGER NOT NULL                  -- 0-based, contiguous per board
  UNIQUE (board_id, position)

cards
  id              INTEGER PRIMARY KEY
  column_id       INTEGER NOT NULL REFERENCES columns(id) ON DELETE CASCADE
  title           TEXT    NOT NULL
  details         TEXT    NOT NULL DEFAULT ''
  position        INTEGER NOT NULL                  -- 0-based, contiguous per column
  created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
  updated_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP

conversations
  id              INTEGER PRIMARY KEY
  user_id         INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE
  role            TEXT    NOT NULL CHECK (role IN ('user','assistant'))
  content         TEXT    NOT NULL
  created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
```

### Relationships

```
users 1 ── n boards 1 ── n columns 1 ── n cards
users 1 ── n conversations
```

### Notes

- **Cascade deletes**: removing a board removes its columns and their cards; removing a user removes their boards and conversations. SQLite needs `PRAGMA foreign_keys = ON` per connection — we'll set this via a SQLAlchemy `connect` event listener in `app/db.py`.
- **`position`**: dense 0-based integers, unique per parent. Reorder = updating a small set of rows inside a transaction. Fractional/lexicographic ranks aren't worth the complexity for an MVP-sized board.
- **Indexes**: `users.username` (UNIQUE), `(board_id, position)` and `(column_id, position)` are the natural indexes for fetching a board. We'll add `conversations(user_id, created_at)` for history queries in Part 9.
- **No `updated_at` on columns**: columns are renamed but otherwise inert — we don't need it for the MVP.
- **No `boards.is_default`**: the MVP has exactly one board per user; the first row is "it." Multi-board picker is out of scope.

## ID strategy at the API boundary

DB primary keys are integers. The frontend treats card and column ids as opaque strings (e.g., `card.id` is used as a React key and a DnD identifier). The API serializes ids as strings, so the frontend doesn't change:

```json
{ "id": "12", "title": "Backlog", "cardIds": ["41", "42"] }
```

This avoids inventing a parallel string-slug column. The existing frontend `Card`/`Column` types (`{id: string, ...}`) stay correct.

## Example: GET /api/board response

Matches the frontend `BoardData` shape (`src/lib/kanban.ts`):

```json
{
  "id": "1",
  "name": "My Board",
  "columns": [
    { "id": "1", "title": "Backlog",     "cardIds": ["1", "2"] },
    { "id": "2", "title": "Discovery",   "cardIds": [] },
    { "id": "3", "title": "In Progress", "cardIds": ["3"] },
    { "id": "4", "title": "Review",      "cardIds": [] },
    { "id": "5", "title": "Done",        "cardIds": [] }
  ],
  "cards": {
    "1": { "id": "1", "title": "Draft kickoff brief",  "details": "Outline scope and owners." },
    "2": { "id": "2", "title": "Interview three users", "details": "Schedule for next week." },
    "3": { "id": "3", "title": "Spike auth options",   "details": "Compare cookie vs JWT." }
  }
}
```

The `cards` dict is keyed by id (matches the frontend's `Record<string, Card>`). The `columns[i].cardIds` array preserves order — that's the source of truth for card position within a column.

## Initialization and seeding

On FastAPI startup (in Part 6's `app/db.py`):

1. Connect to `sqlite:///pm.db` (created if missing).
2. Enable `PRAGMA foreign_keys = ON` via a SQLAlchemy `connect` event listener.
3. `SQLModel.metadata.create_all(engine)` — creates any missing tables. Safe to call every boot.
4. **Seed if empty** — `SELECT COUNT(*) FROM users == 0`:
   - Insert user `username='user', password_hash=bcrypt.hash('password')`.
   - Insert a board `name='My Board', user_id=<seed_user_id>`.
   - Insert the five default columns at positions 0..4: `Backlog, Discovery, In Progress, Review, Done`.
   - No seed cards. The board starts empty.

This means a fresh install gives you the same first-run experience as the demo, but persistence kicks in from card #1.

## Migrations

None for the MVP. `create_all` covers the only schema change (initial creation). If columns are added later, we either:
- Drop `pm.db` and reseed (local dev only), or
- Introduce Alembic when the first real migration is needed.

Either is fine — but no migration framework gets installed up front.

## Database location

- **Inside the container**: `/app/pm.db`. Currently not mounted, so data is wiped when the container is rebuilt (acceptable for MVP; persistence within a container's lifetime works).
- **Persistence across rebuilds**: add a Docker volume mount in `scripts/start.*` once the schema feels stable — out of scope for Part 5.

## Trade-offs we explicitly accepted

- Single board per user (no `boards.is_default`).
- Integer auto-increment PKs over UUIDs (simpler, smaller, no real downside for a local app).
- Dense positions over fractional ranks (cheaper to reason about; reorders are O(n) within a column).
- No migrations framework (`create_all` is enough until the first breaking change).
- Bcrypt over Argon2 (already pinned via `passlib[bcrypt]` in Part 4; sufficient for an MVP whose only user is a demo seed).
