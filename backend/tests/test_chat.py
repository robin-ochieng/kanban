from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app import ai
from app.chat import (
    AddCardOp,
    AIResponse,
    DeleteCardOp,
    MoveCardOp,
    RenameColumnOp,
    UpdateCardOp,
)
from app.models import Card, Column, Conversation


@pytest.fixture()
def mock_ai(monkeypatch):
    mock = MagicMock()
    monkeypatch.setattr(ai, "parse_chat", mock)
    return mock


def _column_ids(auth_client: TestClient) -> dict[str, str]:
    board = auth_client.get("/api/board").json()
    return {c["title"]: c["id"] for c in board["columns"]}


def test_chat_requires_auth(client: TestClient):
    assert client.post("/api/chat", json={"message": "hi"}).status_code == 401


def test_chat_pure_question_returns_reply_no_ops(
    auth_client: TestClient, mock_ai: MagicMock, session: Session
):
    mock_ai.return_value = AIResponse(reply="Your board has 5 columns.", ops=[])

    response = auth_client.post(
        "/api/chat", json={"message": "what's on my board?"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["reply"] == "Your board has 5 columns."
    assert body["board"]["cards"] == {}

    saved = session.exec(select(Conversation)).all()
    assert [(c.role, c.content) for c in saved] == [
        ("user", "what's on my board?"),
        ("assistant", "Your board has 5 columns."),
    ]


def test_chat_add_card_op(
    auth_client: TestClient, mock_ai: MagicMock, session: Session
):
    columns = _column_ids(auth_client)
    mock_ai.return_value = AIResponse(
        reply="Added 'Hello' to Backlog.",
        ops=[
            AddCardOp(column_id=columns["Backlog"], title="Hello", details="World")
        ],
    )

    body = auth_client.post(
        "/api/chat", json={"message": "add a card called Hello to Backlog"}
    ).json()
    assert "Hello" in {c["title"] for c in body["board"]["cards"].values()}

    cards = session.exec(select(Card)).all()
    assert len(cards) == 1
    assert cards[0].title == "Hello"


def test_chat_update_card_op(
    auth_client: TestClient, mock_ai: MagicMock, session: Session
):
    columns = _column_ids(auth_client)
    created = auth_client.post(
        "/api/board/cards",
        json={"column_id": columns["Backlog"], "title": "Old", "details": "x"},
    ).json()

    mock_ai.return_value = AIResponse(
        reply="Renamed the card.",
        ops=[
            UpdateCardOp(card_id=created["id"], title="New title", details="x"),
        ],
    )
    body = auth_client.post("/api/chat", json={"message": "rename it"}).json()
    assert body["board"]["cards"][created["id"]]["title"] == "New title"

    refreshed = session.get(Card, int(created["id"]))
    assert refreshed.title == "New title"


def test_chat_delete_card_op_recompacts(
    auth_client: TestClient, mock_ai: MagicMock, session: Session
):
    columns = _column_ids(auth_client)
    a = auth_client.post(
        "/api/board/cards",
        json={"column_id": columns["Backlog"], "title": "A"},
    ).json()
    b = auth_client.post(
        "/api/board/cards",
        json={"column_id": columns["Backlog"], "title": "B"},
    ).json()
    c = auth_client.post(
        "/api/board/cards",
        json={"column_id": columns["Backlog"], "title": "C"},
    ).json()

    mock_ai.return_value = AIResponse(
        reply="Deleted B.", ops=[DeleteCardOp(card_id=b["id"])]
    )
    body = auth_client.post("/api/chat", json={"message": "delete B"}).json()
    backlog = next(
        col for col in body["board"]["columns"] if col["title"] == "Backlog"
    )
    assert backlog["cardIds"] == [a["id"], c["id"]]

    remaining = session.exec(
        select(Card).where(Card.column_id == int(columns["Backlog"]))
        .order_by(Card.position)
    ).all()
    assert [card.position for card in remaining] == [0, 1]


def test_chat_move_card_op(
    auth_client: TestClient, mock_ai: MagicMock, session: Session
):
    columns = _column_ids(auth_client)
    card = auth_client.post(
        "/api/board/cards",
        json={"column_id": columns["Backlog"], "title": "Mover"},
    ).json()

    mock_ai.return_value = AIResponse(
        reply="Moved.",
        ops=[
            MoveCardOp(
                card_id=card["id"],
                column_id=columns["Review"],
                position=0,
            )
        ],
    )
    body = auth_client.post("/api/chat", json={"message": "move it"}).json()
    review = next(
        col for col in body["board"]["columns"] if col["title"] == "Review"
    )
    assert review["cardIds"] == [card["id"]]


def test_chat_rename_column_op(
    auth_client: TestClient, mock_ai: MagicMock, session: Session
):
    columns = _column_ids(auth_client)
    mock_ai.return_value = AIResponse(
        reply="Renamed Backlog to Inbox.",
        ops=[RenameColumnOp(column_id=columns["Backlog"], title="Inbox")],
    )
    body = auth_client.post(
        "/api/chat", json={"message": "rename Backlog to Inbox"}
    ).json()
    assert body["board"]["columns"][0]["title"] == "Inbox"


def test_chat_invalid_op_rolls_back(
    auth_client: TestClient, mock_ai: MagicMock, session: Session
):
    columns = _column_ids(auth_client)
    mock_ai.return_value = AIResponse(
        reply="Added a card.",
        ops=[
            AddCardOp(
                column_id=columns["Backlog"], title="Good", details=""
            ),
            MoveCardOp(card_id="9999", column_id=columns["Done"], position=0),
        ],
    )
    response = auth_client.post(
        "/api/chat", json={"message": "do impossible"}
    )
    body = response.json()
    assert response.status_code == 200
    assert "Sorry" in body["reply"]

    cards = session.exec(select(Card)).all()
    assert cards == []
    conversations = session.exec(select(Conversation)).all()
    assert conversations == []


def test_chat_history_is_sent_to_ai(
    auth_client: TestClient, mock_ai: MagicMock
):
    mock_ai.return_value = AIResponse(reply="ok", ops=[])

    auth_client.post("/api/chat", json={"message": "first"})
    auth_client.post("/api/chat", json={"message": "second"})
    auth_client.post("/api/chat", json={"message": "third"})

    third_call_messages = mock_ai.call_args_list[2].args[0]
    assert third_call_messages[0]["role"] == "system"
    roles_and_content = [
        (m["role"], m["content"]) for m in third_call_messages[1:]
    ]
    assert ("user", "first") in roles_and_content
    assert ("assistant", "ok") in roles_and_content
    assert ("user", "second") in roles_and_content
    assert roles_and_content[-1] == ("user", "third")


def test_chat_ai_failure_returns_unchanged(
    auth_client: TestClient, mock_ai: MagicMock, session: Session
):
    mock_ai.side_effect = RuntimeError("openai down")
    body = auth_client.post("/api/chat", json={"message": "hi"}).json()
    assert "Sorry" in body["reply"]
    assert session.exec(select(Conversation)).all() == []


def test_chat_history_requires_auth(client: TestClient):
    assert client.get("/api/chat/history").status_code == 401


def test_chat_history_returns_messages_in_chronological_order(
    auth_client: TestClient, mock_ai: MagicMock
):
    mock_ai.return_value = AIResponse(reply="first reply", ops=[])
    auth_client.post("/api/chat", json={"message": "first"})
    mock_ai.return_value = AIResponse(reply="second reply", ops=[])
    auth_client.post("/api/chat", json={"message": "second"})

    response = auth_client.get("/api/chat/history")
    assert response.status_code == 200
    assert response.json() == [
        {"role": "user", "content": "first"},
        {"role": "assistant", "content": "first reply"},
        {"role": "user", "content": "second"},
        {"role": "assistant", "content": "second reply"},
    ]
