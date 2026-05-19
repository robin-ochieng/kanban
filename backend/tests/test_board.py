from fastapi.testclient import TestClient


def test_get_board_returns_seeded_columns(auth_client: TestClient):
    r = auth_client.get("/api/board")
    assert r.status_code == 200
    data = r.json()
    assert data["name"] == "My Board"
    titles = [c["title"] for c in data["columns"]]
    assert titles == ["Backlog", "Discovery", "In Progress", "Review", "Done"]
    assert all(c["cardIds"] == [] for c in data["columns"])
    assert data["cards"] == {}


def test_get_board_requires_auth(client: TestClient):
    assert client.get("/api/board").status_code == 401


def test_rename_column(auth_client: TestClient):
    board = auth_client.get("/api/board").json()
    column_id = board["columns"][0]["id"]
    r = auth_client.put(
        f"/api/board/columns/{column_id}", json={"title": "Inbox"}
    )
    assert r.status_code == 200
    assert r.json() == {"id": column_id, "title": "Inbox"}

    refreshed = auth_client.get("/api/board").json()
    assert refreshed["columns"][0]["title"] == "Inbox"


def test_rename_unknown_column_returns_404(auth_client: TestClient):
    r = auth_client.put("/api/board/columns/9999", json={"title": "Nope"})
    assert r.status_code == 404


def test_create_card_appends_to_column(auth_client: TestClient):
    board = auth_client.get("/api/board").json()
    column_id = board["columns"][0]["id"]
    r = auth_client.post(
        "/api/board/cards",
        json={
            "column_id": column_id,
            "title": "First card",
            "details": "Some details",
        },
    )
    assert r.status_code == 201
    card = r.json()
    assert card["title"] == "First card"
    assert card["details"] == "Some details"

    refreshed = auth_client.get("/api/board").json()
    assert card["id"] in refreshed["cards"]
    assert refreshed["columns"][0]["cardIds"] == [card["id"]]


def test_create_card_in_unknown_column_returns_404(auth_client: TestClient):
    r = auth_client.post(
        "/api/board/cards", json={"column_id": "9999", "title": "Doomed"}
    )
    assert r.status_code == 404


def test_update_card_title_and_details(auth_client: TestClient):
    board = auth_client.get("/api/board").json()
    column_id = board["columns"][0]["id"]
    create = auth_client.post(
        "/api/board/cards", json={"column_id": column_id, "title": "X"}
    ).json()

    r = auth_client.put(
        f"/api/board/cards/{create['id']}",
        json={"title": "Renamed", "details": "New details"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["title"] == "Renamed"
    assert body["details"] == "New details"


def test_move_card_between_columns(auth_client: TestClient):
    board = auth_client.get("/api/board").json()
    backlog = board["columns"][0]["id"]
    discovery = board["columns"][1]["id"]

    card = auth_client.post(
        "/api/board/cards",
        json={"column_id": backlog, "title": "Moving card"},
    ).json()

    r = auth_client.put(
        f"/api/board/cards/{card['id']}",
        json={"column_id": discovery, "position": 0},
    )
    assert r.status_code == 200

    refreshed = auth_client.get("/api/board").json()
    assert card["id"] not in refreshed["columns"][0]["cardIds"]
    assert refreshed["columns"][1]["cardIds"] == [card["id"]]


def test_reorder_within_column(auth_client: TestClient):
    board = auth_client.get("/api/board").json()
    col_id = board["columns"][0]["id"]
    a = auth_client.post(
        "/api/board/cards", json={"column_id": col_id, "title": "A"}
    ).json()
    b = auth_client.post(
        "/api/board/cards", json={"column_id": col_id, "title": "B"}
    ).json()
    c = auth_client.post(
        "/api/board/cards", json={"column_id": col_id, "title": "C"}
    ).json()

    auth_client.put(f"/api/board/cards/{c['id']}", json={"position": 0})

    refreshed = auth_client.get("/api/board").json()
    assert refreshed["columns"][0]["cardIds"] == [c["id"], a["id"], b["id"]]


def test_update_card_in_unknown_column_returns_404(auth_client: TestClient):
    board = auth_client.get("/api/board").json()
    col_id = board["columns"][0]["id"]
    card = auth_client.post(
        "/api/board/cards", json={"column_id": col_id, "title": "X"}
    ).json()

    r = auth_client.put(
        f"/api/board/cards/{card['id']}", json={"column_id": "9999"}
    )
    assert r.status_code == 404


def test_update_unknown_card_returns_404(auth_client: TestClient):
    r = auth_client.put("/api/board/cards/9999", json={"title": "X"})
    assert r.status_code == 404


def test_delete_card_recompacts_positions(auth_client: TestClient):
    board = auth_client.get("/api/board").json()
    col_id = board["columns"][0]["id"]
    a = auth_client.post(
        "/api/board/cards", json={"column_id": col_id, "title": "A"}
    ).json()
    b = auth_client.post(
        "/api/board/cards", json={"column_id": col_id, "title": "B"}
    ).json()
    c = auth_client.post(
        "/api/board/cards", json={"column_id": col_id, "title": "C"}
    ).json()

    r = auth_client.delete(f"/api/board/cards/{b['id']}")
    assert r.status_code == 204

    refreshed = auth_client.get("/api/board").json()
    assert refreshed["columns"][0]["cardIds"] == [a["id"], c["id"]]


def test_delete_unknown_card_returns_404(auth_client: TestClient):
    r = auth_client.delete("/api/board/cards/9999")
    assert r.status_code == 404


def test_board_routes_require_auth(client: TestClient):
    assert client.get("/api/board").status_code == 401
    assert (
        client.put("/api/board/columns/1", json={"title": "X"}).status_code
        == 401
    )
    assert (
        client.post(
            "/api/board/cards", json={"column_id": "1", "title": "X"}
        ).status_code
        == 401
    )
    assert (
        client.put("/api/board/cards/1", json={"title": "X"}).status_code
        == 401
    )
    assert client.delete("/api/board/cards/1").status_code == 401
