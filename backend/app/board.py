from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel
from sqlmodel import Session, select

from app.auth import require_user
from app.db import get_session
from app.models import Board, Card, Column, User

router = APIRouter(prefix="/api/board", tags=["board"])


class ColumnUpdatePayload(BaseModel):
    title: str


class CardCreatePayload(BaseModel):
    column_id: str
    title: str
    details: str = ""


class CardUpdatePayload(BaseModel):
    title: Optional[str] = None
    details: Optional[str] = None
    column_id: Optional[str] = None
    position: Optional[int] = None


def _current_user(session: Session, username: str) -> User:
    user = session.exec(select(User).where(User.username == username)).first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user


def _user_board(session: Session, user: User) -> Board:
    board = session.exec(select(Board).where(Board.user_id == user.id)).first()
    if board is None:
        raise HTTPException(status_code=404, detail="Board not found")
    return board


def _serialize_card(card: Card) -> dict:
    return {
        "id": str(card.id),
        "title": card.title,
        "details": card.details,
    }


def _serialize_board(session: Session, board: Board) -> dict:
    columns = session.exec(
        select(Column)
        .where(Column.board_id == board.id)
        .order_by(Column.position)
    ).all()

    columns_data: list[dict] = []
    cards_data: dict[str, dict] = {}

    for column in columns:
        cards = session.exec(
            select(Card)
            .where(Card.column_id == column.id)
            .order_by(Card.position)
        ).all()
        columns_data.append(
            {
                "id": str(column.id),
                "title": column.title,
                "cardIds": [str(c.id) for c in cards],
            }
        )
        for card in cards:
            cards_data[str(card.id)] = _serialize_card(card)

    return {
        "id": str(board.id),
        "name": board.name,
        "columns": columns_data,
        "cards": cards_data,
    }


def _move_card(
    session: Session, card: Card, new_column_id: int, new_position: int
) -> None:
    old_column_id = card.column_id
    same_column = old_column_id == new_column_id

    target_cards = list(
        session.exec(
            select(Card)
            .where(Card.column_id == new_column_id, Card.id != card.id)
            .order_by(Card.position)
        ).all()
    )
    source_cards = (
        []
        if same_column
        else list(
            session.exec(
                select(Card)
                .where(Card.column_id == old_column_id, Card.id != card.id)
                .order_by(Card.position)
            ).all()
        )
    )

    clamped = max(0, min(new_position, len(target_cards)))
    target_cards.insert(clamped, card)

    card.column_id = new_column_id
    for index, c in enumerate(target_cards):
        c.position = index
        session.add(c)
    for index, c in enumerate(source_cards):
        c.position = index
        session.add(c)


@router.get("")
def get_board(
    username: str = Depends(require_user),
    session: Session = Depends(get_session),
) -> dict:
    user = _current_user(session, username)
    board = _user_board(session, user)
    return _serialize_board(session, board)


@router.put("/columns/{column_id}")
def rename_column(
    column_id: int,
    payload: ColumnUpdatePayload,
    username: str = Depends(require_user),
    session: Session = Depends(get_session),
) -> dict:
    user = _current_user(session, username)
    board = _user_board(session, user)

    column = session.get(Column, column_id)
    if column is None or column.board_id != board.id:
        raise HTTPException(status_code=404, detail="Column not found")

    column.title = payload.title
    session.add(column)
    session.commit()
    session.refresh(column)
    return {"id": str(column.id), "title": column.title}


@router.post("/cards", status_code=status.HTTP_201_CREATED)
def create_card(
    payload: CardCreatePayload,
    username: str = Depends(require_user),
    session: Session = Depends(get_session),
) -> dict:
    user = _current_user(session, username)
    board = _user_board(session, user)

    column = session.get(Column, int(payload.column_id))
    if column is None or column.board_id != board.id:
        raise HTTPException(status_code=404, detail="Column not found")

    existing = session.exec(
        select(Card).where(Card.column_id == column.id)
    ).all()
    card = Card(
        column_id=column.id,
        title=payload.title,
        details=payload.details,
        position=len(existing),
    )
    session.add(card)
    session.commit()
    session.refresh(card)
    return _serialize_card(card)


@router.put("/cards/{card_id}")
def update_card(
    card_id: int,
    payload: CardUpdatePayload,
    username: str = Depends(require_user),
    session: Session = Depends(get_session),
) -> dict:
    user = _current_user(session, username)
    board = _user_board(session, user)

    card = session.get(Card, card_id)
    if card is None:
        raise HTTPException(status_code=404, detail="Card not found")

    column = session.get(Column, card.column_id)
    if column is None or column.board_id != board.id:
        raise HTTPException(status_code=404, detail="Card not found")

    if payload.title is not None:
        card.title = payload.title
    if payload.details is not None:
        card.details = payload.details

    if payload.column_id is not None or payload.position is not None:
        target_column_id = (
            int(payload.column_id)
            if payload.column_id is not None
            else card.column_id
        )
        target_column = session.get(Column, target_column_id)
        if target_column is None or target_column.board_id != board.id:
            raise HTTPException(
                status_code=404, detail="Target column not found"
            )
        target_position = (
            payload.position
            if payload.position is not None
            else card.position
        )
        _move_card(session, card, target_column_id, target_position)

    card.updated_at = datetime.now(timezone.utc)
    session.add(card)
    session.commit()
    session.refresh(card)
    return _serialize_card(card)


@router.delete("/cards/{card_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_card(
    card_id: int,
    username: str = Depends(require_user),
    session: Session = Depends(get_session),
) -> Response:
    user = _current_user(session, username)
    board = _user_board(session, user)

    card = session.get(Card, card_id)
    if card is None:
        raise HTTPException(status_code=404, detail="Card not found")

    column = session.get(Column, card.column_id)
    if column is None or column.board_id != board.id:
        raise HTTPException(status_code=404, detail="Card not found")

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
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
