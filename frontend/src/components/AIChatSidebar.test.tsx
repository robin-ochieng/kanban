import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AIChatSidebar } from "@/components/AIChatSidebar";
import type { BoardData } from "@/lib/kanban";

vi.mock("@/lib/api", () => ({
  getChatHistory: vi.fn(),
  sendChat: vi.fn(),
}));

import * as api from "@/lib/api";
const mockedApi = vi.mocked(api);

const emptyBoard: BoardData = { columns: [], cards: {} };

describe("AIChatSidebar", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockedApi.getChatHistory.mockResolvedValue([]);
  });

  it("starts collapsed and opens on click", async () => {
    render(<AIChatSidebar onBoardChange={() => {}} />);
    const opener = screen.getByRole("button", { name: /open ai/i });
    await userEvent.click(opener);
    expect(
      screen.getByRole("complementary", { name: /ai assistant/i }),
    ).toBeInTheDocument();
  });

  it("loads history on mount and renders the messages", async () => {
    mockedApi.getChatHistory.mockResolvedValue([
      { role: "user", content: "Hi there" },
      { role: "assistant", content: "Hello!" },
    ]);

    render(<AIChatSidebar onBoardChange={() => {}} />);
    await userEvent.click(screen.getByRole("button", { name: /open ai/i }));

    await waitFor(() =>
      expect(screen.getByText("Hi there")).toBeInTheDocument(),
    );
    expect(screen.getByText("Hello!")).toBeInTheDocument();
  });

  it("submits, shows the thinking indicator, then appends the reply and updates the board", async () => {
    let resolveChat: (value: { reply: string; board: BoardData }) => void =
      () => {};
    mockedApi.sendChat.mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveChat = resolve;
        }),
    );

    const onBoardChange = vi.fn();
    render(<AIChatSidebar onBoardChange={onBoardChange} />);
    await userEvent.click(screen.getByRole("button", { name: /open ai/i }));

    await userEvent.type(
      screen.getByLabelText(/message/i),
      "add a card called Foo",
    );
    await userEvent.click(screen.getByRole("button", { name: /send/i }));

    expect(screen.getByText("add a card called Foo")).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent(/thinking/i);

    resolveChat({ reply: "Added it.", board: emptyBoard });

    await waitFor(() =>
      expect(screen.getByText("Added it.")).toBeInTheDocument(),
    );
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    expect(onBoardChange).toHaveBeenCalledWith(emptyBoard);
    expect(mockedApi.sendChat).toHaveBeenCalledWith("add a card called Foo");
  });

  it("shows an error when sendChat fails", async () => {
    mockedApi.sendChat.mockRejectedValue(new Error("network down"));
    render(<AIChatSidebar onBoardChange={() => {}} />);
    await userEvent.click(screen.getByRole("button", { name: /open ai/i }));

    await userEvent.type(screen.getByLabelText(/message/i), "hi");
    await userEvent.click(screen.getByRole("button", { name: /send/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/network down/i);
  });
});
