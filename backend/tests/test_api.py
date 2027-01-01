import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.auth import SIGNING_ALGORITHM, TOKEN_ISSUER
from app.config import get_settings
from app.db.session import get_session
from app.seed import seed_demo_data

TEST_SECRET = "test-only-secret-value-for-api-integration"


@pytest.fixture
def client(monkeypatch):
    database_url = os.getenv("TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("Set TEST_DATABASE_URL to a migrated test PostgreSQL database.")

    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("JWT_SECRET", TEST_SECRET)
    monkeypatch.setenv("DEMO_PASSWORD", "TaskDemo123!")
    get_settings.cache_clear()

    from app.main import create_app

    app = create_app()
    engine = create_engine(database_url)
    try:
        with engine.connect() as connection:
            transaction = connection.begin()

            def test_session():
                with Session(
                    connection,
                    join_transaction_mode="create_savepoint",
                    expire_on_commit=False,
                ) as session:
                    yield session

            with Session(
                connection, join_transaction_mode="create_savepoint"
            ) as session:
                seed_demo_data(session)

            app.dependency_overrides[get_session] = test_session
            with TestClient(app, base_url="http://localhost") as test_client:
                yield test_client
            transaction.rollback()
    finally:
        engine.dispose()
        get_settings.cache_clear()


@pytest.fixture
def credentials(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "demo", "password": "TaskDemo123!"},
    )
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def make_payload(assignee_id):
    return {
        "title": "Cek laporan proyek",
        "description": "Jalankan pengujian integrasi.",
        "status": "todo",
        "deadline": "2030-07-15",
        "assignee_id": assignee_id,
    }


def test_auth_rejects_missing_invalid_and_expired_tokens(client, credentials):
    assert client.get("/api/v1/tasks").status_code == 401
    wrong_password = client.post(
        "/api/v1/auth/login",
        json={"username": "demo", "password": "wrong"},
    )
    assert wrong_password.status_code == 401
    assert wrong_password.json()["error"]["code"] == "invalid_credentials"

    now = datetime.now(UTC)
    assert client.get("/api/v1/users", headers=credentials).status_code == 200
    valid_token = credentials["Authorization"].removeprefix("Bearer ")
    claims = jwt.decode(
        valid_token, TEST_SECRET, algorithms=[SIGNING_ALGORITHM], issuer=TOKEN_ISSUER
    )
    claims.update(iat=now - timedelta(hours=2), exp=now - timedelta(hours=1))
    expired = jwt.encode(claims, TEST_SECRET, algorithm=SIGNING_ALGORITHM)
    for token in ("not-a-token", expired):
        response = client.get(
            "/api/v1/users", headers={"Authorization": f"Bearer {token}"}
        )
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "unauthorized"
        assert response.headers["www-authenticate"] == "Bearer"


def test_task_persists_changes_across_api_requests(client, credentials):
    users = client.get("/api/v1/users", headers=credentials).json()
    assert users and all(set(user) == {"id", "display_name"} for user in users)

    created = client.post(
        "/api/v1/tasks", json=make_payload(users[0]["id"]), headers=credentials
    )
    assert created.status_code == 201
    assert created.json()["assignee"] == users[0]
    path = f"/api/v1/tasks/{created.json()['id']}"

    updated = client.patch(
        path,
        json={"status": "done", "assignee_id": users[1]["id"]},
        headers=credentials,
    )
    assert updated.status_code == 200
    details = client.get(path, headers=credentials).json()
    assert details["title"] == "Cek laporan proyek"
    assert details["status"] == "done"
    assert details["assignee"] == users[1]

    deleted = client.delete(path, headers=credentials)
    assert deleted.status_code == 204
    assert not deleted.content
    missing = client.get(path, headers=credentials)
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "task_not_found"


def test_validation_can_be_read_by_the_frontend(client, credentials):
    assignee = client.get("/api/v1/users", headers=credentials).json()[0]["id"]
    payload = make_payload(assignee)
    for change in (
        {"title": "  "},
        {"deadline": "invalid-date"},
        {"status": "closed"},
        {"assignee_id": str(uuid4())},
    ):
        result = client.post(
            "/api/v1/tasks", json={**payload, **change}, headers=credentials
        )
        assert result.status_code == 422
        assert result.json()["error"]["code"] == "validation_error"

    created = client.post("/api/v1/tasks", json=payload, headers=credentials)
    path = f"/api/v1/tasks/{created.json()['id']}"
    for changes in ({}, {"title": None}, {"unexpected_field": 1}):
        assert client.patch(path, json=changes, headers=credentials).status_code == 422

    schema = client.get("/openapi.json").json()["components"]["schemas"]["TaskUpdate"]
    assert schema["minProperties"] == 1
    assert schema["properties"]["title"]["type"] == "string"
    assert "required" not in schema


def test_task_pagination_is_stable_for_equal_deadlines(client, credentials):
    assignee = client.get("/api/v1/users", headers=credentials).json()[0]["id"]
    for number in range(26):
        payload = {**make_payload(assignee), "title": f"Tugas uji {number}"}
        assert (
            client.post("/api/v1/tasks", json=payload, headers=credentials).status_code
            == 201
        )

    baseline = client.get(
        "/api/v1/tasks", params={"page_size": 100}, headers=credentials
    ).json()
    first = client.get("/api/v1/tasks", headers=credentials).json()
    second = client.get("/api/v1/tasks", params={"page": 2}, headers=credentials).json()
    last = client.get("/api/v1/tasks", params={"page": 500}, headers=credentials).json()

    items = first["items"] + second["items"]
    assert len(first["items"]) == 25
    assert items == baseline["items"]
    assert len({item["id"] for item in items}) == first["total"]
    assert last["items"] == []
    assert (
        client.get(
            "/api/v1/tasks", params={"page_size": 101}, headers=credentials
        ).status_code
        == 422
    )
