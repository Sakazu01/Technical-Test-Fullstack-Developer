import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

COLLECTION = (
    Path(__file__).resolve().parents[2]
    / "docs/postman/task-management.postman_collection.json"
)


def examples(section):
    media = section["content"]["application/json"]
    if "example" in media:
        return [media["example"]]
    return [example["value"] for example in media["examples"].values()]


def test_swagger_matches_postman(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "test-only-documentation-key-at-least-32-chars")
    from app.main import app

    paths = app.openapi()["paths"]
    collection = json.loads(COLLECTION.read_text(encoding="utf-8"))
    variables = {var["key"]: var["value"] for var in collection["variable"]}
    documented = set()
    for item in collection["item"]:
        request = item["request"]
        method = request["method"].lower()
        url = urlsplit(request["url"].replace("{{base_url}}", variables["base_url"]))
        path = url.path.replace("{{task_id}}", "{task_id}")
        operation = paths[path][method]
        documented.add((path, method))
        assert operation["description"]
        parameters = {p["name"] for p in operation.get("parameters", [])}
        assert parse_qs(url.query).keys() <= parameters
        if "{task_id}" in path:
            assert "task_id" in parameters

        if path.endswith("/users"):
            variables["assignee_id"] = json.loads(item["response"][0]["body"])[0]["id"]
        if "body" in request:
            raw = request["body"]["raw"]
            for key, value in variables.items():
                raw = raw.replace("{{" + key + "}}", value)
            assert json.loads(raw) in examples(operation["requestBody"])

        for saved in item["response"]:
            response = operation["responses"][str(saved["code"])]
            if saved["code"] == 204:
                assert not saved["body"] and "content" not in response
            else:
                assert json.loads(saved["body"]) in examples(response), item["name"]

    assert documented == {
        (path, method) for path, methods in paths.items() for method in methods
    }
