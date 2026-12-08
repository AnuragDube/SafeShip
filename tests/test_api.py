from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from backend.fixtures import demo_snapshot
from backend.github import AuditError, ingest
from backend.main import app


def database_env(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("SAFESHIP_DB", str(tmp_path / "test.sqlite3"))
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("SAFESHIP_PROXY_IPS", raising=False)


def test_report_flow_and_repeatable_improvement(monkeypatch, tmp_path):
    database_env(monkeypatch, tmp_path)

    async def ingest_fixture(url, token):
        assert url == "https://github.com/student/project"
        return demo_snapshot("flawed")

    monkeypatch.setattr("backend.main.ingest", ingest_fixture)
    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.json() == {"status": "ok"}
        assert health.headers["cache-control"] == "no-store"
        assert "frame-ancestors 'none'" in health.headers["content-security-policy"]
        flawed = client.get("/api/demo/flawed").json()
        improved = client.get("/api/demo/improved").json()
        assert improved["score"]["overall"] > flawed["score"]["overall"]
        assert improved["findings"] == []
        response = client.post("/api/audits", json={"url": "https://github.com/student/project"})
        assert response.status_code == 200
        report = response.json()
        assert not report["example"]
        assert report["findings"] == flawed["findings"]
        assert all(item["origin"] == "fallback" for item in report["roadmap"])
        assert "synthetic-credential-example" not in response.text
        assert client.get("/api/audits/" + report["id"]).json() == report


def test_request_limits_and_github_failure(monkeypatch, tmp_path):
    database_env(monkeypatch, tmp_path)

    async def timeout(url, token):
        raise AuditError("github_timeout", "GitHub did not respond.", 504)

    monkeypatch.setattr("backend.main.ingest", timeout)
    with TestClient(app) as client:
        path = "/api/audits"
        assert client.post(path, content=b"x" * 3000).status_code == 413
        assert (
            client.post(path, json={"url": "https://example.com/some/repository"}).status_code
            == 422
        )
        payload = {"url": "https://github.com/student/project"}
        for index in range(3):
            response = client.post(
                path, json=payload, headers={"X-Forwarded-For": f"192.0.2.{index}"}
            )
            assert response.status_code == 504
            assert response.json()["code"] == "github_timeout"
        response = client.post(path, json=payload, headers={"X-Forwarded-For": "192.0.2.8"})
        assert response.status_code == 429
        assert response.headers["retry-after"] == "60"


def test_audit_of_java_repository_uses_index_without_reading_non_python_blobs(
    monkeypatch, tmp_path
):
    database_env(monkeypatch, tmp_path)
    sha = "a" * 40
    definition = demo_snapshot("java-improved")
    tree = [
        {"path": path, "type": "blob", "mode": "100644", "sha": sha, "size": 12}
        for path in (*definition.indexed_paths, ".devcontainer/Dockerfile")
    ]
    root = "/repos/student/java-project"
    responses = {
        root: {"private": False, "default_branch": "main"},
        root + "/commits/HEAD": {"sha": sha, "commit": {"tree": {"sha": sha}}},
        root + f"/git/trees/{sha}": {"truncated": False, "tree": tree},
    }

    def github(request):
        assert request.url.host == "api.github.com"
        return httpx.Response(200, json=responses[request.url.path])

    async def ingest_fixture(url, token):
        return await ingest(url, token, transport=httpx.MockTransport(github))

    monkeypatch.setattr("backend.main.ingest", ingest_fixture)
    with TestClient(app) as client:
        response = client.post(
            "/api/audits", json={"url": "https://github.com/student/java-project"}
        )
    assert response.status_code == 200
    report = response.json()
    assert report["findings"] == []
    assert report["coverage"]["languages"] == ["Java"]
    assert report["coverage"]["scanned_files"] == 0
    assert report["coverage"]["repository_evidence"]["dependencies"]["paths"] == ["pom.xml"]
    assert report["coverage"]["repository_evidence"]["testing"]["count"] == 1
    assert report["coverage"]["repository_evidence"]["ci"]["paths"] == [".gitlab-ci.yml"]
    assert report["coverage"]["repository_evidence"]["deployment"]["paths"] == ["Dockerfile"]
    assert report["score"]["categories"]["quality"]["score"] is None
    assert report["score"]["categories"]["reliability"]["score"] is None
    assert report["score"]["overall"] == 100
