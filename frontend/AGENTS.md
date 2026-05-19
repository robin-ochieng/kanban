# Frontend

Next.js single-page app showing a Kanban board behind a sign-in, with an AI chat sidebar that can mutate the board via structured outputs. Built as a static export and served by FastAPI in the Docker container.

## Stack

- Next.js 16 (App Router), React 19, TypeScript, Tailwind v4
- `@dnd-kit/core`, `@dnd-kit/sortable`, `@dnd-kit/utilities` for drag-and-drop
- Tests: `vitest` + `@testing-library/react` for units, `@playwright/test` for end-to-end

## Entry points

- `src/app/layout.tsx` — root layout (Manrope + Space Grotesk via `next/font/google`)
- `src/app/page.tsx` — renders `<AppShell />`

## Components

- `src/components/AppShell.tsx` — calls `getMe()` on mount; renders `<LoginForm />` when signed out, `<KanbanBoard />` when signed in. Owns the logout flow.
- `src/components/LoginForm.tsx` — sign-in form. Calls `login()` from `api.ts`. Shows an inline error on 401.
- `src/components/KanbanBoard.tsx` — loads the board via `getBoard()` on mount, shows a loading state, and renders an error banner for any failed API call (dismissable). Every mutation (rename column, add/delete card, drag) calls the matching `api.ts` helper and refetches the board on success. Drag-end performs an immediate local move (using the pure `moveCardLocal` helper from `src/lib/kanban.ts`) so the card doesn't snap back during the round-trip; if the backend call fails, the refetch corrects the UI. Mounts `<AIChatSidebar onBoardChange={setBoard} />` so AI mutations swap the board in directly (no refetch needed — the chat endpoint returns the post-mutation board).
- `src/components/KanbanColumn.tsx` — uses a local `draftTitle` state for the rename input, committing on blur (or Enter) so we PUT once per edit instead of once per keystroke. Escape reverts.
- `src/components/KanbanCard.tsx`, `KanbanCardPreview.tsx`, `NewCardForm.tsx` — unchanged from the demo.
- `src/components/AIChatSidebar.tsx` — collapsed by default (floating "Ask AI" button bottom-right); when opened, slides in a 400px panel from the right with a yellow accent border. Contains: header with Close, scrollable message list (user messages right-aligned purple, assistant messages left-aligned surface), "AI is thinking..." indicator while waiting, textarea + Send button (Enter submits, Shift+Enter newline), inline error banner on failure. On mount loads `getChatHistory()`. On submit calls `sendChat()`, appends the user message immediately, then the assistant reply when it lands, and invokes `onBoardChange(board)` so the parent board view refreshes.

## API layer

`src/lib/api.ts` wraps `fetch` with a small `request()` helper and an `HttpError` class. Handles 204 (no body) for DELETE responses. Exports:

- `getMe()` / `login()` / `logout()` — auth helpers
- `getBoard()` — returns `BoardData` matching the frontend's shape
- `renameColumn(id, title)`, `createCard(columnId, title, details?)`, `updateCard(id, ...)`, `moveCard(id, columnId, position)`, `deleteCard(id)` — board CRUD
- `ChatMessage` type, `getChatHistory()`, `sendChat(message)` — AI chat. `sendChat` strips the id/name from the returned board so the result matches the frontend `BoardData` shape

## Data model

`src/lib/kanban.ts` exports:

- Types: `Card` (`{id, title, details}`), `Column` (`{id, title, cardIds[]}`), `BoardData` (`{columns[], cards: Record<string, Card>}`)
- `initialData` — the original demo seed; kept so the standalone vitest tests have a fixture, but no longer used by `KanbanBoard` (which loads from the API)
- `moveCard()` — pure helper used by both `KanbanBoard` (for the optimistic drag move) and the unit tests

## State

`KanbanBoard` is stateful in three orthogonal ways:

- `board: BoardData | null` — the source of truth, replaced by every `refetch()` or by the sidebar's `onBoardChange`
- `loading: boolean` — true until the first `getBoard()` settles
- `error: string | null` — set by any failed board API call; the banner is dismissable

`AIChatSidebar` keeps its own state: `open`, `messages`, `thinking`, `error`, `input`.

## Drag-and-drop pattern

- `DndContext` with `PointerSensor` (6px activation distance)
- Each column wraps its cards in `SortableContext` with `verticalListSortingStrategy`
- Cards use `useSortable`; columns use `useDroppable`
- A `DragOverlay` renders `KanbanCardPreview` during a drag
- On `onDragEnd`: compute the destination locally via `moveCardLocal`, set state immediately, then `api.moveCard()` and refetch

## Tests

| File | Type | What it covers |
| --- | --- | --- |
| `src/lib/kanban.test.ts` | vitest unit | `moveCard()` |
| `src/lib/api.test.ts` | vitest unit | Every `api.ts` helper with mocked `fetch` (auth + board + chat) |
| `src/components/KanbanBoard.test.tsx` | vitest component | Loads from API, rename on blur, create/delete card, error banner. `@/lib/api` mocked |
| `src/components/LoginForm.test.tsx` | vitest component | Renders, submits, shows error |
| `src/components/AIChatSidebar.test.tsx` | vitest component | Collapsed → open, history on mount, submit shows thinking then reply + invokes onBoardChange, error display |
| `tests/auth.spec.ts` | playwright e2e | Sign-in form, wrong creds, login → board → sign out |
| `tests/kanban.spec.ts` | playwright e2e | `beforeEach` logs in and wipes cards via API; board load, add card, add+reload persistence, drag+reload persistence |
| `tests/chat.spec.ts` | playwright e2e | Intercepts `POST /api/chat` with a canned response containing a new card; asserts both the reply text in the sidebar AND the card on the board. Avoids real OpenAI calls in CI |

`src/test/setup.ts` stubs `HTMLElement.prototype.scrollIntoView` so the sidebar's auto-scroll doesn't throw in jsdom.

Playwright runs against `http://localhost:8000` — the Docker container must be up first. Start it with `..\scripts\start.ps1` (or `.sh`).

## Config

- `next.config.ts` — `output: "export"`. `next build` writes a static site to `frontend/out/`. No SSR.
- `playwright.config.ts` — `baseURL: "http://localhost:8000"`. No `webServer` block.
- `vitest.config.ts` — jsdom environment, React plugin, v8 coverage
- `tsconfig.json`, `eslint.config.mjs`, `postcss.config.mjs` — standard Next.js defaults

## Scripts

- `npm run dev` — Next.js dev server (handy for quick UI iteration; the API calls hit the Docker container at port 8000 if it's running)
- `npm run build` — produces the static export at `frontend/out/`
- `npm run test:unit` — vitest
- `npm run test:e2e` — playwright (requires Docker container running)
- `npm run test:all` — unit then e2e

## How it ships

The `Dockerfile` at the project root has a `node:20-alpine` build stage that runs `npm ci && npm run build`. The resulting `frontend/out/` is copied into the Python stage at `/app/static/` and served by FastAPI's `StaticFiles` mount at `/`.

## Palette

CSS variables in `src/app/globals.css`:

- `--accent-yellow #ecad0a` — sidebar accent line, column ticks
- `--primary-blue #209dd7` — focus rings, links, key labels
- `--secondary-purple #753991` — submit buttons (Sign in, Send), user message bubbles, error tint
- `--navy-dark #032147` — headings
- `--gray-text #888888` — supporting text, labels
