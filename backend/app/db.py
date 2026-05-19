import os
from collections.abc import Iterator

from sqlalchemy import event
from sqlmodel import Session, SQLModel, create_engine, select

from app.models import Board, Column, User

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:////app/pm.db")

connect_args = (
    {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
)
engine = create_engine(DATABASE_URL, connect_args=connect_args)


@event.listens_for(engine, "connect")
def _enable_sqlite_fk(dbapi_connection, _connection_record):
    if DATABASE_URL.startswith("sqlite"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def get_session() -> Iterator[Session]:
    with Session(engine) as session:
        yield session


DEFAULT_COLUMNS = ["Backlog", "Discovery", "In Progress", "Review", "Done"]
SEED_USERNAME = "user"
SEED_PASSWORD = "password"


def init_db() -> None:
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        existing = session.exec(select(User)).first()
        if existing is None:
            _seed(session)


def _seed(session: Session) -> None:
    from app.auth import hash_password

    user = User(
        username=SEED_USERNAME,
        password_hash=hash_password(SEED_PASSWORD),
    )
    session.add(user)
    session.commit()
    session.refresh(user)

    board = Board(user_id=user.id, name="My Board")
    session.add(board)
    session.commit()
    session.refresh(board)

    for index, title in enumerate(DEFAULT_COLUMNS):
        session.add(Column(board_id=board.id, title=title, position=index))
    session.commit()
