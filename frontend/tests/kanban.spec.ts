import { expect, test, type APIRequestContext } from "@playwright/test";

async function login(request: APIRequestContext) {
  const response = await request.post("/api/auth/login", {
    data: { username: "user", password: "password" },
  });
  expect(response.ok()).toBeTruthy();
}

async function wipeCards(request: APIRequestContext) {
  const boardRes = await request.get("/api/board");
  const board = (await boardRes.json()) as {
    cards: Record<string, unknown>;
  };
  for (const cardId of Object.keys(board.cards)) {
    await request.delete(`/api/board/cards/${cardId}`);
  }
}

test.beforeEach(async ({ context }) => {
  await login(context.request);
  await wipeCards(context.request);
});

test("loads the kanban board", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Kanban Studio" })).toBeVisible();
  await expect(page.locator('[data-testid^="column-"]')).toHaveCount(5);
});

test("adds a card to a column", async ({ page }) => {
  await page.goto("/");
  const firstColumn = page.locator('[data-testid^="column-"]').first();
  await firstColumn.getByRole("button", { name: /add a card/i }).click();
  await firstColumn.getByPlaceholder("Card title").fill("Playwright card");
  await firstColumn.getByPlaceholder("Details").fill("Added via e2e.");
  await firstColumn.getByRole("button", { name: /add card/i }).click();
  await expect(firstColumn.getByText("Playwright card")).toBeVisible();
});

test("new card persists across a full reload", async ({ page }) => {
  await page.goto("/");
  const firstColumn = page.locator('[data-testid^="column-"]').first();
  await firstColumn.getByRole("button", { name: /add a card/i }).click();
  await firstColumn.getByPlaceholder("Card title").fill("Persistent card");
  await firstColumn.getByPlaceholder("Details").fill("Survives reload.");
  await firstColumn.getByRole("button", { name: /add card/i }).click();
  await expect(firstColumn.getByText("Persistent card")).toBeVisible();

  await page.reload();
  await expect(
    page.locator('[data-testid^="column-"]').first().getByText("Persistent card"),
  ).toBeVisible();
});

test("dragging a card between columns persists across reload", async ({
  page,
  context,
}) => {
  const boardRes = await context.request.get("/api/board");
  const board = (await boardRes.json()) as {
    columns: Array<{ id: string; title: string }>;
  };
  const backlog = board.columns[0];
  const review = board.columns.find((c) => c.title === "Review") ?? board.columns[3];

  const created = await context.request.post("/api/board/cards", {
    data: { column_id: backlog.id, title: "Drag me", details: "..." },
  });
  expect(created.ok()).toBeTruthy();

  await page.goto("/");
  const card = page.getByText("Drag me");
  await expect(card).toBeVisible();
  const targetColumn = page.getByTestId(`column-${review.id}`);

  const cardBox = await card.boundingBox();
  const columnBox = await targetColumn.boundingBox();
  if (!cardBox || !columnBox) {
    throw new Error("Unable to resolve drag coordinates.");
  }

  await page.mouse.move(
    cardBox.x + cardBox.width / 2,
    cardBox.y + cardBox.height / 2,
  );
  await page.mouse.down();
  await page.mouse.move(
    columnBox.x + columnBox.width / 2,
    columnBox.y + 120,
    { steps: 12 },
  );
  await page.mouse.up();

  await expect(targetColumn.getByText("Drag me")).toBeVisible();

  await page.reload();
  await expect(
    page.getByTestId(`column-${review.id}`).getByText("Drag me"),
  ).toBeVisible();
});
