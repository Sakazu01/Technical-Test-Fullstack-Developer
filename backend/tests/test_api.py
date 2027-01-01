import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.auth import SIGNING_ALGORITHM, TOKEN_ISSUER
from app.chat.provider import ChatIntent, classify_question, get_classifier
from app.config import Settings, get_settings
from app.db.session import get_session
from app.errors import ApiError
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


def test_search_escapes_wildcards_and_combines_filters(client, credentials):
    assignee_id = client.get("/api/v1/users", headers=credentials).json()[0]["id"]
    payload = make_payload(assignee_id)
    for title, status in (
        ("Audit 100% selesai", "done"),
        ("Audit 100% ulang", "todo"),
        ("Audit 100 perkara", "done"),
    ):
        body = {**payload, "title": title, "status": status}
        assert (
            client.post("/api/v1/tasks", json=body, headers=credentials).status_code
            == 201
        )

    response = client.get(
        "/api/v1/tasks",
        params={"q": "  AUDIT 100%  ", "status": "done", "assignee_id": assignee_id},
        headers=credentials,
    )
    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["title"] == "Audit 100% selesai"


def test_chat_queries_current_data_and_requires_authentication(client, credentials):
    questions = {
        "belum dimulai": ChatIntent(operation="todo", title=None),
        "sedang dikerjakan": ChatIntent(operation="in_progress", title=None),
        "belum selesai": ChatIntent(operation="unfinished", title=None),
        "jumlah selesai": ChatIntent(operation="done_count", title=None),
        "hari ini": ChatIntent(operation="due_today", title=None),
        "siapa assignee": ChatIntent(
            operation="find_assignee", title="Audit halaman login"
        ),
    }
    client.app.dependency_overrides[get_classifier] = lambda: questions.__getitem__
    assert client.post("/api/v1/chat", json={"message": "hari ini"}).status_code == 401

    def ask(question):
        response = client.post(
            "/api/v1/chat", headers=credentials, json={"message": question}
        )
        assert response.status_code == 200
        return response.json()["data"]

    todo = ask("belum dimulai")["tasks"]
    ongoing = ask("sedang dikerjakan")["tasks"]
    assert len(todo) == len(ongoing) == 2
    assert all(task["status"] == "todo" for task in todo)
    assert all(task["status"] == "in_progress" for task in ongoing)
    assert {t["id"] for t in ask("belum selesai")["tasks"]} == {
        t["id"] for t in todo + ongoing
    }
    assert ask("jumlah selesai")["count"] == 2
    assert {task["title"] for task in ask("hari ini")["tasks"]} == {
        "Audit halaman login",
        "Perbarui dokumentasi API",
    }
    assigned = ask("siapa assignee")["tasks"][0]
    assert assigned["assignee"] == "Rani Putri"
    assert (
        client.patch(
            f"/api/v1/tasks/{assigned['id']}",
            headers=credentials,
            json={"status": "done"},
        ).status_code
        == 200
    )
    assert ask("jumlah selesai")["count"] == 3
    assert len(ask("belum selesai")["tasks"]) == 3
    assert ask("belum dimulai")["count"] == 1
    assert ask("sedang dikerjakan")["count"] == 2


def test_chat_handles_missing_provider_and_ambiguous_titles(client, credentials):
    settings = Settings(jwt_secret=TEST_SECRET, llm_model="")
    client.app.dependency_overrides[get_classifier] = lambda: (
        lambda question: classify_question(question, settings)
    )
    response = client.post(
        "/api/v1/chat", headers=credentials, json={"message": "Tugas hari ini"}
    )
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "chat_unavailable"

    assignee_id = client.get("/api/v1/users", headers=credentials).json()[0]["id"]
    duplicate = {**make_payload(assignee_id), "title": "Audit halaman login"}
    assert (
        client.post("/api/v1/tasks", json=duplicate, headers=credentials).status_code
        == 201
    )
    client.app.dependency_overrides[get_classifier] = lambda: (
        lambda _: ChatIntent(operation="find_assignee", title=duplicate["title"])
    )
    response = client.post(
        "/api/v1/chat", headers=credentials, json={"message": "Siapa assignee?"}
    )
    assert response.json()["kind"] == "clarification"
    assert len(response.json()["data"]["tasks"]) == 2


@pytest.mark.parametrize(
    "url", ["http://example.com/v1", "https://[invalid", "https://localhost:invalid/v1"]
)
def test_chat_rejects_invalid_provider_configuration(url):
    settings = Settings(
        jwt_secret=TEST_SECRET,
        llm_model="test-model",
        llm_base_url=url,
        llm_api_key="test-key",
    )
    with pytest.raises(ApiError) as failure:
        classify_question("Tugas hari ini", settings)
    assert failure.value.status == 503
    assert failure.value.details.code == "chat_unavailable"


def test_query_values_stay_literal(client, credentials):
    users = client.get("/api/v1/users", headers=credentials).json()
    title = "Catatan O'Neil 100%_versi <b>awal</b>"
    payload = make_payload(users[0]["id"])
    for name in (title, title.replace("%_", "edisi")):
        created = client.post(
            "/api/v1/tasks", headers=credentials, json=payload | {"title": name}
        )
        assert created.status_code == 201
        assert created.json()["title"] == name

    found = client.get(
        "/api/v1/tasks", params={"q": "O'Neil 100%_"}, headers=credentials
    )
    assert [row["title"] for row in found.json()["items"]] == [title]
    client.app.dependency_overrides[get_classifier] = lambda: (
        lambda _: ChatIntent(operation="find_assignee", title=title)
    )
    answer = client.post(
        "/api/v1/chat", headers=credentials, json={"message": "Siapa assignee?"}
    )
    assert answer.json()["data"]["tasks"][0]["title"] == title
    assert answer.json()["data"]["count"] == 1
    assert (
        client.get(
            "/api/v1/tasks", params={"q": "a\x00b"}, headers=credentials
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/tasks",
            headers=credentials,
            json=payload | {"description": "a\x00b"},
        ).status_code
        == 422
    )


def test_protected_routes_and_response_headers(client, credentials):
    task = "/api/v1/tasks/" + str(uuid4())
    for method, path in [
        ("GET", "/api/v1/users"),
        ("GET", "/api/v1/tasks"),
        ("POST", "/api/v1/tasks"),
        ("GET", task),
        ("PATCH", task),
        ("DELETE", task),
        ("POST", "/api/v1/chat"),
    ]:
        assert client.request(method, path).status_code == 401
    result = client.get(
        "/api/v1/tasks", headers=credentials | {"Origin": "https://untrusted.example"}
    )
    assert result.headers["cache-control"] == "no-store"
    assert result.headers["x-content-type-options"] == "nosniff"
    assert result.headers["x-frame-options"] == "DENY"
    assert "access-control-allow-origin" not in result.headers


def test_login_and_chat_limits(client, credentials):
    from app.security import RequestLimit

    client.app.state.login_limit = RequestLimit(1)
    client.app.state.chat_limit = RequestLimit(1)

    def login():
        return client.post(
            "/api/v1/auth/login", json={"username": "demo", "password": "wrong"}
        )

    assert login().status_code == 401
    limited = login()
    assert limited.status_code == 429
    assert 0 < int(limited.headers["Retry-After"]) <= 60

    calls = []

    def classify(message):
        calls.append(message)
        return ChatIntent(operation="unsupported", title=None)

    client.app.dependency_overrides[get_classifier] = lambda: classify

    def ask():
        return client.post(
            "/api/v1/chat", json={"message": "Ubah tugas saya"}, headers=credentials
        )

    assert ask().json()["kind"] == "unsupported"
    assert ask().status_code == 429
    assert len(calls) == 1


def test_limit_expires_and_separates_keys(monkeypatch):
    from app import security

    now = 0
    monkeypatch.setattr(security, "monotonic", lambda: now)
    limit = security.RequestLimit(1)
    limit.check("first")
    limit.check("second")
    with pytest.raises(ApiError) as caught:
        limit.check("first")
    assert caught.value.status == 429
    now = 60
    limit.check("first")
