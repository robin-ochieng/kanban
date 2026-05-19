import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  createCard,
  deleteCard,
  getBoard,
  getChatHistory,
  getMe,
  HttpError,
  login,
  logout,
  moveCard,
  renameColumn,
  sendChat,
  updateCard,
} from "@/lib/api";

const fetchMock = vi.fn();

beforeEach(() => {
  vi.stubGlobal("fetch", fetchMock);
  fetchMock.mockReset();
});

afterEach(() => {
  vi.unstubAllGlobals();
});

const jsonResponse = (status: number, body: unknown): Response =>
  new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });

describe("auth helpers", () => {
  it("getMe returns the user on 200", async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse(200, { username: "alice" }));
    await expect(getMe()).resolves.toEqual({ username: "alice" });
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/auth/me",
      expect.objectContaining({ credentials: "same-origin" }),
    );
  });

  it("getMe returns null on 401", async () => {
    fetchMock.mockResolvedValueOnce(new Response("", { status: 401 }));
    await expect(getMe()).resolves.toBeNull();
  });

  it("login posts credentials and returns user", async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse(200, { username: "user" }));
    await expect(login("user", "pw")).resolves.toEqual({ username: "user" });
    expect(fetchMock.mock.calls[0]).toMatchObject([
      "/api/auth/login",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({ username: "user", password: "pw" }),
      }),
    ]);
  });

  it("login rethrows 401 as a friendly error", async () => {
    fetchMock.mockResolvedValueOnce(new Response("", { status: 401 }));
    await expect(login("user", "wrong")).rejects.toThrow(
      /invalid username or password/i,
    );
  });

  it("logout calls POST /api/auth/logout", async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse(200, { ok: true }));
    await logout();
    expect(fetchMock.mock.calls[0][0]).toBe("/api/auth/logout");
    expect(fetchMock.mock.calls[0][1]).toMatchObject({ method: "POST" });
  });
});

describe("board helpers", () => {
  const boardPayload = {
    id: "1",
    name: "My Board",
    columns: [
      { id: "1", title: "Backlog", cardIds: ["10"] },
      { id: "2", title: "Done", cardIds: [] },
    ],
    cards: { "10": { id: "10", title: "Task", details: "Details" } },
  };

  it("getBoard returns columns and cards", async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse(200, boardPayload));
    const board = await getBoard();
    expect(board.columns).toEqual(boardPayload.columns);
    expect(board.cards).toEqual(boardPayload.cards);
  });

  it("renameColumn sends PUT with title", async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse(200, { id: "1", title: "X" }));
    await renameColumn("1", "X");
    const [path, init] = fetchMock.mock.calls[0];
    expect(path).toBe("/api/board/columns/1");
    expect(init).toMatchObject({
      method: "PUT",
      body: JSON.stringify({ title: "X" }),
    });
  });

  it("createCard returns the created card", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse(201, { id: "42", title: "Hello", details: "World" }),
    );
    const card = await createCard("1", "Hello", "World");
    expect(card).toEqual({ id: "42", title: "Hello", details: "World" });
    const init = fetchMock.mock.calls[0][1];
    expect(init).toMatchObject({
      method: "POST",
      body: JSON.stringify({ column_id: "1", title: "Hello", details: "World" }),
    });
  });

  it("updateCard sends PUT with provided fields", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse(200, { id: "42", title: "T", details: "D" }),
    );
    await updateCard("42", { title: "Renamed" });
    const [path, init] = fetchMock.mock.calls[0];
    expect(path).toBe("/api/board/cards/42");
    expect(init).toMatchObject({
      method: "PUT",
      body: JSON.stringify({ title: "Renamed" }),
    });
  });

  it("moveCard sends column_id and position", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse(200, { id: "42", title: "T", details: "D" }),
    );
    await moveCard("42", "3", 2);
    const init = fetchMock.mock.calls[0][1];
    expect(init).toMatchObject({
      method: "PUT",
      body: JSON.stringify({ column_id: "3", position: 2 }),
    });
  });

  it("deleteCard handles 204 with no body", async () => {
    fetchMock.mockResolvedValueOnce(new Response(null, { status: 204 }));
    await expect(deleteCard("42")).resolves.toBeUndefined();
    expect(fetchMock.mock.calls[0][1]).toMatchObject({ method: "DELETE" });
  });

  it("propagates HttpError on non-OK responses", async () => {
    fetchMock.mockResolvedValueOnce(new Response("not found", { status: 404 }));
    await expect(getBoard()).rejects.toBeInstanceOf(HttpError);
  });
});

describe("chat helpers", () => {
  it("getChatHistory returns the messages array", async () => {
    const history = [
      { role: "user", content: "hi" },
      { role: "assistant", content: "hello" },
    ];
    fetchMock.mockResolvedValueOnce(jsonResponse(200, history));
    await expect(getChatHistory()).resolves.toEqual(history);
    expect(fetchMock.mock.calls[0][0]).toBe("/api/chat/history");
  });

  it("sendChat posts the message and strips id/name from the board", async () => {
    const response = {
      reply: "Done!",
      board: {
        id: "1",
        name: "My Board",
        columns: [{ id: "1", title: "Backlog", cardIds: ["10"] }],
        cards: { "10": { id: "10", title: "T", details: "D" } },
      },
    };
    fetchMock.mockResolvedValueOnce(jsonResponse(200, response));

    const result = await sendChat("add a card");
    expect(result.reply).toBe("Done!");
    expect(result.board).toEqual({
      columns: response.board.columns,
      cards: response.board.cards,
    });
    const init = fetchMock.mock.calls[0][1];
    expect(init).toMatchObject({
      method: "POST",
      body: JSON.stringify({ message: "add a card" }),
    });
  });
});
