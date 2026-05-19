import { expect, test, type APIRequestContext } from "@playwright/test";

async function login(request: APIRequestContext) {
  const response = await request.post("/api/auth/login", {
    data: { username: "user", password: "password" },
  });
  expect(response.ok()).toBeTruthy();
}

async function wipeCards(request: APIRequestContext) {
  const board = (await (await request.get("/api/board")).json()) as {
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

test("AI sidebar adds a card via chat (mocked OpenAI response)", async ({
  page,
  context,
}) => {
  const initialBoard = (await (
    await context.request.get("/api/board")
  ).json()) as {
    id: string;
    name: string;
    columns: Array<{ id: string; title: string; cardIds: string[] }>;
    cards: Record<string, unknown>;
  };
  const backlog = initialBoard.columns[0];

  await page.route("**/api/chat", async (route) => {
    if (route.request().method() !== "POST") {
      await route.continue();
      return;
    }
    const responseBoard = {
      ...initialBoard,
      columns: initialBoard.columns.map((col) =>
        col.id === backlog.id ? { ...col, cardIds: ["99"] } : col,
      ),
      cards: {
        "99": { id: "99", title: "Demo card", details: "Added by the AI" },
      },
    };
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        reply: "Added 'Demo card' to Backlog.",
        board: responseBoard,
      }),
    });
  });

  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Kanban Studio" })).toBeVisible();

  await page.getByRole("button", { name: /open ai/i }).click();
  const message = page.getByLabel("Message");
  await message.fill("add a card called Demo to Backlog");
  await page.getByRole("button", { name: /^send$/i }).click();

  await expect(page.getByText("Added 'Demo card' to Backlog.")).toBeVisible();

  const backlogColumn = page.getByTestId(`column-${backlog.id}`);
  await expect(backlogColumn.getByText("Demo card")).toBeVisible();
});
