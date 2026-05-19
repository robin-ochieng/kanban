import type { BoardData, Card } from "@/lib/kanban";

export type AuthMe = { username: string };

export class HttpError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    credentials: "same-origin",
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init,
  });
  if (!res.ok) {
    throw new HttpError(res.status, await res.text());
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export async function getMe(): Promise<AuthMe | null> {
  try {
    return await request<AuthMe>("/api/auth/me");
  } catch (err) {
    if (err instanceof HttpError && err.status === 401) return null;
    throw err;
  }
}

export async function login(username: string, password: string): Promise<AuthMe> {
  try {
    return await request<AuthMe>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    });
  } catch (err) {
    if (err instanceof HttpError && err.status === 401) {
      throw new Error("Invalid username or password");
    }
    throw err;
  }
}

export async function logout(): Promise<void> {
  await request<{ ok: boolean }>("/api/auth/logout", { method: "POST" });
}

type BoardResponse = {
  id: string;
  name: string;
  columns: Array<{ id: string; title: string; cardIds: string[] }>;
  cards: Record<string, Card>;
};

export async function getBoard(): Promise<BoardData> {
  const response = await request<BoardResponse>("/api/board");
  return {
    columns: response.columns,
    cards: response.cards,
  };
}

export async function renameColumn(id: string, title: string): Promise<void> {
  await request<{ id: string; title: string }>(`/api/board/columns/${id}`, {
    method: "PUT",
    body: JSON.stringify({ title }),
  });
}

export async function createCard(
  columnId: string,
  title: string,
  details = "",
): Promise<Card> {
  return await request<Card>("/api/board/cards", {
    method: "POST",
    body: JSON.stringify({ column_id: columnId, title, details }),
  });
}

export async function updateCard(
  id: string,
  updates: { title?: string; details?: string },
): Promise<void> {
  await request<Card>(`/api/board/cards/${id}`, {
    method: "PUT",
    body: JSON.stringify(updates),
  });
}

export async function moveCard(
  id: string,
  columnId: string,
  position: number,
): Promise<void> {
  await request<Card>(`/api/board/cards/${id}`, {
    method: "PUT",
    body: JSON.stringify({ column_id: columnId, position }),
  });
}

export async function deleteCard(id: string): Promise<void> {
  await request<void>(`/api/board/cards/${id}`, { method: "DELETE" });
}

export type ChatMessage = { role: "user" | "assistant"; content: string };

type ChatResponse = {
  reply: string;
  board: BoardResponse;
};

export async function getChatHistory(): Promise<ChatMessage[]> {
  return await request<ChatMessage[]>("/api/chat/history");
}

export async function sendChat(
  message: string,
): Promise<{ reply: string; board: BoardData }> {
  const response = await request<ChatResponse>("/api/chat", {
    method: "POST",
    body: JSON.stringify({ message }),
  });
  return {
    reply: response.reply,
    board: {
      columns: response.board.columns,
      cards: response.board.cards,
    },
  };
}
