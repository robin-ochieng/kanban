from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.auth import hash_password
from app.db import get_session
from app.main import app
from app.models import Board, Column, User


@pytest.fixture()
def session() -> Iterator[Session]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)

    with Session(engine) as session:
        user = User(
            username="user",
            password_hash=hash_password("password"),
        )
        session.add(user)
        session.commit()
        session.refresh(user)

        board = Board(user_id=user.id, name="My Board")
        session.add(board)
        session.commit()
        session.refresh(board)

        for index, title in enumerate(
            ["Backlog", "Discovery", "In Progress", "Review", "Done"]
        ):
            session.add(
                Column(board_id=board.id, title=title, position=index)
            )
        session.commit()

        yield session


@pytest.fixture()
def client(session: Session) -> Iterator[TestClient]:
    def override_get_session() -> Iterator[Session]:
        yield session

    app.dependency_overrides[get_session] = override_get_session
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


@pytest.fixture()
def auth_client(client: TestClient) -> TestClient:
    response = client.post(
        "/api/auth/login",
        json={"username": "user", "password": "password"},
    )
    assert response.status_code == 200
    return client
