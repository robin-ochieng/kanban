import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { KanbanBoard } from "@/components/KanbanBoard";
import type { BoardData } from "@/lib/kanban";

vi.mock("@/lib/api", () => ({
  getBoard: vi.fn(),
  renameColumn: vi.fn(),
  createCard: vi.fn(),
  updateCard: vi.fn(),
  deleteCard: vi.fn(),
  moveCard: vi.fn(),
  getChatHistory: vi.fn(),
  sendChat: vi.fn(),
}));

import * as api from "@/lib/api";
const mockedApi = vi.mocked(api);

const seededBoard = (): BoardData => ({
  columns: [
    { id: "1", title: "Backlog", cardIds: [] },
    { id: "2", title: "Discovery", cardIds: [] },
    { id: "3", title: "In Progress", cardIds: [] },
    { id: "4", title: "Review", cardIds: [] },
    { id: "5", title: "Done", cardIds: [] },
  ],
  cards: {},
});

const findFirstColumn = async () => {
  const columns = await screen.findAllByTestId(/column-/i);
  return columns[0];
};

describe("KanbanBoard", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockedApi.getBoard.mockResolvedValue(seededBoard());
    mockedApi.renameColumn.mockResolvedValue(undefined);
    mockedApi.createCard.mockResolvedValue({
      id: "new-card",
      title: "New card",
      details: "Notes",
    });
    mockedApi.deleteCard.mockResolvedValue(undefined);
    mockedApi.moveCard.mockResolvedValue(undefined);
    mockedApi.getChatHistory.mockResolvedValue([]);
  });

  it("loads the board and renders five columns", async () => {
    render(<KanbanBoard />);
    await waitFor(() =>
      expect(screen.getAllByTestId(/column-/i)).toHaveLength(5),
    );
    expect(mockedApi.getBoard).toHaveBeenCalledTimes(1);
  });

  it("commits a column rename on blur and refetches", async () => {
    render(<KanbanBoard />);
    const column = await findFirstColumn();
    const input = within(column).getByLabelText("Column title");

    await userEvent.clear(input);
    await userEvent.type(input, "Inbox");
    input.blur();

    await waitFor(() =>
      expect(mockedApi.renameColumn).toHaveBeenCalledWith("1", "Inbox"),
    );
    await waitFor(() => expect(mockedApi.getBoard).toHaveBeenCalledTimes(2));
  });

  it("creates a card and refetches the board", async () => {
    const updated: BoardData = {
      ...seededBoard(),
      columns: [
        { id: "1", title: "Backlog", cardIds: ["new-card"] },
        { id: "2", title: "Discovery", cardIds: [] },
        { id: "3", title: "In Progress", cardIds: [] },
        { id: "4", title: "Review", cardIds: [] },
        { id: "5", title: "Done", cardIds: [] },
      ],
      cards: {
        "new-card": { id: "new-card", title: "New card", details: "Notes" },
      },
    };
    mockedApi.getBoard.mockResolvedValueOnce(seededBoard());
    mockedApi.getBoard.mockResolvedValueOnce(updated);

    render(<KanbanBoard />);
    const column = await findFirstColumn();

    await userEvent.click(
      within(column).getByRole("button", { name: /add a card/i }),
    );
    await userEvent.type(
      within(column).getByPlaceholderText(/card title/i),
      "New card",
    );
    await userEvent.type(
      within(column).getByPlaceholderText(/details/i),
      "Notes",
    );
    await userEvent.click(
      within(column).getByRole("button", { name: /add card/i }),
    );

    expect(mockedApi.createCard).toHaveBeenCalledWith("1", "New card", "Notes");
    await waitFor(() =>
      expect(within(column).getByText("New card")).toBeInTheDocument(),
    );
  });

  it("deletes a card via the API", async () => {
    const seeded: BoardData = {
      ...seededBoard(),
      columns: [
        { id: "1", title: "Backlog", cardIds: ["c1"] },
        { id: "2", title: "Discovery", cardIds: [] },
        { id: "3", title: "In Progress", cardIds: [] },
        { id: "4", title: "Review", cardIds: [] },
        { id: "5", title: "Done", cardIds: [] },
      ],
      cards: { c1: { id: "c1", title: "Will delete", details: "..." } },
    };
    mockedApi.getBoard.mockResolvedValueOnce(seeded);
    mockedApi.getBoard.mockResolvedValueOnce(seededBoard());

    render(<KanbanBoard />);
    const column = await findFirstColumn();
    await waitFor(() =>
      expect(within(column).getByText("Will delete")).toBeInTheDocument(),
    );

    await userEvent.click(
      within(column).getByRole("button", { name: /delete will delete/i }),
    );

    expect(mockedApi.deleteCard).toHaveBeenCalledWith("c1");
    await waitFor(() =>
      expect(within(column).queryByText("Will delete")).not.toBeInTheDocument(),
    );
  });

  it("shows a dismissable error banner when the API fails", async () => {
    mockedApi.getBoard.mockReset();
    mockedApi.getBoard.mockRejectedValueOnce(new Error("Network down"));

    render(<KanbanBoard />);
    expect(await screen.findByText(/network down/i)).toBeInTheDocument();
  });
});
