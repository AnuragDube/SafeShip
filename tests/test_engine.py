import asyncio
import base64

import httpx
import pytest

from backend.analysis import analyze, score
from backend.github import AuditError, Snapshot, ingest, parse_url

SHA = "a" * 40


@pytest.mark.parametrize(
    "url",
    [
        "http://github.com/a/b",
        "https://github.com.evil.test/a/b",
        "https://github.com/a/b/issues",
        "https://github.com/a/%2e%2e",
        "https://github.com/a/..",
        "https://github.com/a/...git",
        "https://github.com/a/.git",
        "https://github.com/a/b.git.git",
        "https://github.com/a/b.git/issues",
        "https://github.com:443/a/b",
    ],
)
def test_url_allowlist(url):
    with pytest.raises(AuditError, match="Enter a repository URL"):
        parse_url(url)


@pytest.mark.parametrize("suffix", ["", "/", ".git", ".git/"])
def test_repository_page_and_clone_urls_resolve_to_same_repository(suffix):
    assert parse_url(f"https://github.com/AnuragDube/JobImpact-AI{suffix}") == (
        "AnuragDube",
        "JobImpact-AI",
    )


def test_pinned_and_bounded_ingestion():
    content = b"DEBUG = True\n"

    def github(request):
        assert request.url.host == "api.github.com"
        paths = {
            "/repos/student/project": {"private": False, "default_branch": "main"},
            "/repos/student/project/commits/HEAD": {"sha": SHA, "commit": {"tree": {"sha": SHA}}},
            f"/repos/student/project/git/trees/{SHA}": {
                "truncated": False,
                "tree": [
                    {
                        "path": "app.py",
                        "mode": "100644",
                        "type": "blob",
                        "sha": SHA,
                        "size": len(content),
                    },
                    {
                        "path": "large.py",
                        "mode": "100644",
                        "type": "blob",
                        "sha": SHA,
                        "size": 999999,
                    },
                    {"path": "escape.py", "mode": "120000", "type": "blob", "sha": SHA, "size": 8},
                    {
                        "path": "../escape.py",
                        "mode": "100644",
                        "type": "blob",
                        "sha": SHA,
                        "size": 8,
                    },
                ],
            },
            f"/repos/student/project/git/blobs/{SHA}": {
                "encoding": "base64",
                "content": base64.b64encode(content).decode(),
                "sha": SHA,
            },
        }
        return httpx.Response(200, json=paths[request.url.path])

    snapshot = asyncio.run(
        ingest("https://github.com/student/project", transport=httpx.MockTransport(github))
    )
    assert snapshot.commit == SHA
    assert snapshot.files == {"app.py": content.decode()}
    assert snapshot.skipped_files == 1


def test_analysis_can_keep_secrets_out_of_fixed_evidence():
    content = 'api_key = "synthetic-canary-123"\nDEBUG = True\n'
    snapshot = Snapshot(
        "student/project", "main", SHA, 0, {"app.py": content}, ("app.py",), False, 0
    )
    analysis = analyze(snapshot)
    findings = analysis.findings
    assert [item.rule_id for item in findings] == ["SEC001", "SEC002"]
    assert "synthetic-canary" not in repr(findings)
    assert score(analysis)["overall"] < 100


def test_truncated_index_with_no_content_has_no_score_or_absence_findings():
    snapshot = Snapshot("student/partial", "main", SHA, 0, {}, ("src/App.java",), False, 0)
    analysis = analyze(snapshot)
    assert analysis.languages == ("Java",)
    assert analysis.findings == []
    assert score(analysis)["overall"] is None


@pytest.mark.parametrize(
    ("status", "headers", "expected"),
    [
        (302, {"Location": "https://example.org/"}, "github_response"),
        (403, {"x-ratelimit-remaining": "0"}, "github_rate_limit"),
        (404, {}, "repository_unavailable"),
    ],
)
def test_github_failures_are_classified(status, headers, expected):
    def github(request):
        assert request.url.host == "api.github.com"
        return httpx.Response(status, headers=headers)

    with pytest.raises(AuditError) as captured:
        asyncio.run(
            ingest("https://github.com/student/project", transport=httpx.MockTransport(github))
        )
    assert captured.value.code == expected
