from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import CheckConstraint, UniqueConstraint
from sqlmodel import Field, Relationship, SQLModel


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class User(SQLModel, table=True):
    __tablename__ = "users"

    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(unique=True, index=True, max_length=64)
    password_hash: str
    created_at: datetime = Field(default_factory=utc_now)

    boards: list["Board"] = Relationship(
        back_populates="user",
        cascade_delete=True,
    )
    conversations: list["Conversation"] = Relationship(
        back_populates="user",
        cascade_delete=True,
    )


class Board(SQLModel, table=True):
    __tablename__ = "boards"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", ondelete="CASCADE", index=True)
    name: str
    created_at: datetime = Field(default_factory=utc_now)

    user: Optional[User] = Relationship(back_populates="boards")
    columns: list["Column"] = Relationship(
        back_populates="board",
        cascade_delete=True,
    )


class Column(SQLModel, table=True):
    __tablename__ = "columns"
    __table_args__ = (
        UniqueConstraint("board_id", "position", name="uq_column_position"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    board_id: int = Field(foreign_key="boards.id", ondelete="CASCADE", index=True)
    title: str
    position: int

    board: Optional[Board] = Relationship(back_populates="columns")
    cards: list["Card"] = Relationship(
        back_populates="column",
        cascade_delete=True,
    )


class Card(SQLModel, table=True):
    __tablename__ = "cards"

    id: Optional[int] = Field(default=None, primary_key=True)
    column_id: int = Field(foreign_key="columns.id", ondelete="CASCADE", index=True)
    title: str
    details: str = Field(default="")
    position: int
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    column: Optional[Column] = Relationship(back_populates="cards")


class Conversation(SQLModel, table=True):
    __tablename__ = "conversations"
    __table_args__ = (
        CheckConstraint(
            "role IN ('user','assistant')", name="ck_conversation_role"
        ),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", ondelete="CASCADE", index=True)
    role: str
    content: str
    created_at: datetime = Field(default_factory=utc_now)

    user: Optional[User] = Relationship(back_populates="conversations")
