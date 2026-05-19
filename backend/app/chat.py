import json
import logging
from typing import Annotated, Literal, Union

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app import ai
from app.auth import require_user
from app.board import (
    _current_user,
    _move_card,
    _serialize_board,
    _user_board,
)
from app.db import get_session
from app.models import Board, Card, Column, Conversation, User

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/chat", tags=["chat"])


class AddCardOp(BaseModel):
    type: Literal["add_card"] = "add_card"
    column_id: str
    title: str
    details: str = ""


class UpdateCardOp(BaseModel):
    type: Literal["update_card"] = "update_card"
    card_id: str
    title: str
    details: str


class DeleteCardOp(BaseModel):
    type: Literal["delete_card"] = "delete_card"
    card_id: str


class MoveCardOp(BaseModel):
    type: Literal["move_card"] = "move_card"
    card_id: str
    column_id: str
    position: int


class RenameColumnOp(BaseModel):
    type: Literal["rename_column"] = "rename_column"
    column_id: str
    title: str


KanbanOp = Annotated[
    Union[AddCardOp, UpdateCardOp, DeleteCardOp, MoveCardOp, RenameColumnOp],
    Field(discriminator="type"),
]


class AIResponse(BaseModel):
    reply: str
    ops: list[KanbanOp] = Field(default_factory=list)


class ChatRequest(BaseModel):
    message: str


class OpError(Exception):
    pass


def _get_column_for_board(
    session: Session, board: Board, column_id_str: str
) -> Column:
    try:
        column_id = int(column_id_str)
    except ValueError as exc:
        raise OpError(f"Invalid column id: {column_id_str}") from exc
    column = session.get(Column, column_id)
    if column is None or column.board_id != board.id:
        raise OpError(f"Unknown column: {column_id_str}")
    return column


def _get_card_for_board(
    session: Session, board: Board, card_id_str: str
) -> Card:
    try:
        card_id = int(card_id_str)
    except ValueError as exc:
        raise OpError(f"Invalid card id: {card_id_str}") from exc
    card = session.get(Card, card_id)
    if card is None:
        raise OpError(f"Unknown card: {card_id_str}")
    column = session.get(Column, card.column_id)
    if column is None or column.board_id != board.id:
        raise OpError(f"Unknown card: {card_id_str}")
    return card


def apply_op(session: Session, board: Board, op) -> None:
    if isinstance(op, AddCardOp):
        column = _get_column_for_board(session, board, op.column_id)
        existing = session.exec(
            select(Card).where(Card.column_id == column.id)
        ).all()
        session.add(
            Card(
                column_id=column.id,
                title=op.title,
                details=op.details,
                position=len(existing),
            )
        )
    elif isinstance(op, UpdateCardOp):
        card = _get_card_for_board(session, board, op.card_id)
        card.title = op.title
        card.details = op.details
        session.add(card)
    elif isinstance(op, DeleteCardOp):
        card = _get_card_for_board(session, board, op.card_id)
        siblings = list(
            session.exec(
                select(Card)
                .where(Card.column_id == card.column_id, Card.id != card.id)
                .order_by(Card.position)
            ).all()
        )
        session.delete(card)
        for index, sibling in enumerate(siblings):
            sibling.position = index
            session.add(sibling)
    elif isinstance(op, MoveCardOp):
        card = _get_card_for_board(session, board, op.card_id)
        target_column = _get_column_for_board(session, board, op.column_id)
        _move_card(session, card, target_column.id, op.position)
    elif isinstance(op, RenameColumnOp):
        column = _get_column_for_board(session, board, op.column_id)
        column.title = op.title
        session.add(column)
    else:
        raise OpError(f"Unknown op type: {type(op).__name__}")


SYSTEM_PROMPT_TEMPLATE = """You are a helpful assistant for a single-board Kanban app.

The user's board (current JSON state):
{board_json}

You can respond with two fields:
- `reply` (string, required): the human-readable answer
- `ops` (array, optional): zero or more operations to apply to the board

Available op types:
- add_card: column_id, title, details
- update_card: card_id, title, details (both required; reuse current values for fields you do not want to change)
- delete_card: card_id
- move_card: card_id, column_id (target), position (0-based, 0 = top)
- rename_column: column_id, title

When the user asks a question that needs no change, return an empty ops list. When the user asks for a change, generate the matching ops. Always use the ids shown in the JSON above; never invent ids."""


def _build_system_prompt(board_json: dict) -> str:
    return SYSTEM_PROMPT_TEMPLATE.format(
        board_json=json.dumps(board_json, indent=2)
    )


def _load_history(session: Session, user: User) -> list[dict]:
    rows = session.exec(
        select(Conversation)
        .where(Conversation.user_id == user.id)
        .order_by(Conversation.created_at)
    ).all()
    return [{"role": row.role, "content": row.content} for row in rows]


@router.get("/history")
def chat_history(
    username: str = Depends(require_user),
    session: Session = Depends(get_session),
) -> list[dict]:
    user = _current_user(session, username)
    return _load_history(session, user)


@router.post("")
def chat(
    payload: ChatRequest,
    username: str = Depends(require_user),
    session: Session = Depends(get_session),
) -> dict:
    user = _current_user(session, username)
    board = _user_board(session, user)
    board_json = _serialize_board(session, board)

    messages: list[dict] = [
        {"role": "system", "content": _build_system_prompt(board_json)}
    ]
    messages.extend(_load_history(session, user))
    messages.append({"role": "user", "content": payload.message})

    try:
        ai_response = ai.parse_chat(messages, AIResponse)
    except Exception:
        logger.exception("OpenAI call failed")
        return {
            "reply": "Sorry, I couldn't process that.",
            "board": board_json,
        }

    try:
        for op in ai_response.ops:
            apply_op(session, board, op)
        session.add(
            Conversation(
                user_id=user.id, role="user", content=payload.message
            )
        )
        session.add(
            Conversation(
                user_id=user.id,
                role="assistant",
                content=ai_response.reply,
            )
        )
        session.commit()
    except OpError as exc:
        session.rollback()
        logger.info("Rejecting AI ops: %s", exc)
        return {
            "reply": f"Sorry, I couldn't apply that change: {exc}",
            "board": board_json,
        }

    return {
        "reply": ai_response.reply,
        "board": _serialize_board(session, board),
    }
