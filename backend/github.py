"""Read bounded text blobs from a pinned public GitHub snapshot."""

import asyncio
import base64
import binascii
import json
import re
from dataclasses import dataclass

import httpx

from backend.repository import classify_path, content_candidate, safe_path

API = "https://api.github.com"
MAX_FILES = 32
MAX_FILE_BYTES = 96 * 1024
MAX_TOTAL_BYTES = 768 * 1024
MAX_TREE_RESPONSE = 8 * 1024 * 1024
SCAN_SECONDS = 25
SHA = re.compile(r"[0-9a-f]{40}")
REPO_URL = re.compile(
    r"https://github\.com/([a-zA-Z0-9][a-zA-Z0-9-]{0,38})/"
    r"([a-zA-Z0-9_.-]{1,100}?)(?:\.git)?/?"
)


class AuditError(Exception):
    def __init__(self, code: str, message: str, status: int):
        super().__init__(message)
        self.code, self.status = code, status


@dataclass(frozen=True)
class Snapshot:
    repository: str
    branch: str
    commit: str
    stars: int
    files: dict[str, str]
    indexed_paths: tuple[str, ...]
    tree_complete: bool
    skipped_files: int

    def __post_init__(self):
        if self.skipped_files < 0:
            raise ValueError("Skipped file count cannot be negative")


def parse_url(url: str) -> tuple[str, str]:
    match = REPO_URL.fullmatch(url.strip())
    if not match or match[2] in {".", ".."} or match[2].endswith(".git"):
        raise AuditError(
            "invalid_url", "Enter a repository URL like https://github.com/owner/repo.", 422
        )
    return match[1], match[2]


def require_sha(value: object) -> str:
    if not isinstance(value, str) or not SHA.fullmatch(value):
        raise AuditError(
            "github_response", "GitHub returned an unexpected snapshot identifier.", 502
        )
    return value


async def get_json(client: httpx.AsyncClient, path: str, max_bytes: int) -> dict:
    async with client.stream("GET", API + path) as response:
        status = response.status_code
        if status == 429 or (
            status == 403
            and (
                response.headers.get("x-ratelimit-remaining") == "0"
                or "retry-after" in response.headers
            )
        ):
            raise AuditError(
                "github_rate_limit", "GitHub’s API quota is exhausted. Try again later.", 429
            )
        if status in {403, 404, 409, 451}:
            raise AuditError(
                "repository_unavailable", "GitHub could not provide this public snapshot.", 404
            )
        if status != 200:
            raise AuditError("github_response", "GitHub returned an unexpected response.", 502)
        body = bytearray()
        async for chunk in response.aiter_bytes(chunk_size=65536):
            if len(body) + len(chunk) > max_bytes:
                raise AuditError(
                    "repository_too_large", "A GitHub response exceeded the scan limit.", 413
                )
            body.extend(chunk)
    data = json.loads(body)
    if not isinstance(data, dict):
        raise TypeError("Expected a JSON object")
    return data


async def scan(client: httpx.AsyncClient, owner: str, repo: str) -> Snapshot:
    root = f"/repos/{owner}/{repo}"
    meta = await get_json(client, root, 96 * 1024)
    if meta.get("private") is not False:
        raise AuditError("repository_unavailable", "SafeShip only audits public repositories.", 404)

    head = await get_json(client, root + "/commits/HEAD", 2 * 1024 * 1024)
    commit = require_sha(head["sha"])
    tree_id = require_sha(head["commit"]["tree"]["sha"])
    listing = await get_json(client, root + f"/git/trees/{tree_id}?recursive=1", MAX_TREE_RESPONSE)
    candidates = []
    indexed = []
    for entry in listing["tree"]:
        if entry.get("type") != "blob" or entry.get("mode") not in {"100644", "100755"}:
            continue
        path = entry["path"]
        if not safe_path(path):
            continue
        language, evidence = classify_path(path)
        if language or evidence:
            indexed.append(path)
        if content_candidate(path):
            candidates.append((path, entry))
    candidates.sort(key=lambda candidate: (candidate[0].count("/"), candidate[0]))

    selected = []
    total = 0
    for path, entry in candidates:
        size = entry.get("size")
        if not isinstance(size, int) or not 0 <= size <= MAX_FILE_BYTES:
            continue
        if len(selected) == MAX_FILES or total + size > MAX_TOTAL_BYTES:
            continue
        selected.append((path, require_sha(entry["sha"]), size))
        total += size

    async def read_blob(path: str, sha: str, size: int) -> tuple[str, str] | None:
        blob = await get_json(client, root + f"/git/blobs/{sha}", MAX_FILE_BYTES * 2 + 8192)
        if blob.get("encoding") != "base64" or blob.get("sha") != sha:
            return None
        try:
            content = base64.b64decode("".join(blob["content"].split()), validate=True)
            if len(content) == size and b"\0" not in content:
                return path, content.decode("utf-8-sig")
        except (UnicodeError, binascii.Error):
            return None
        return None

    files = {}
    for offset in range(0, len(selected), 4):
        async with asyncio.TaskGroup() as group:
            tasks = [group.create_task(read_blob(*row)) for row in selected[offset : offset + 4]]
        files.update(task.result() for task in tasks if task.result() is not None)
    return Snapshot(
        f"{owner}/{repo}",
        meta["default_branch"],
        commit,
        meta.get("stargazers_count", 0),
        files,
        tuple(sorted(indexed)),
        listing.get("truncated") is False,
        len(candidates) - len(files),
    )


async def ingest(url: str, token: str = "", *, transport=None) -> Snapshot:
    owner, repo = parse_url(url)
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "SafeShip-readiness-auditor"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        async with asyncio.timeout(SCAN_SECONDS):
            async with httpx.AsyncClient(
                headers=headers,
                follow_redirects=False,
                trust_env=False,
                timeout=6,
                transport=transport,
            ) as client:
                try:
                    return await scan(client, owner, repo)
                except ExceptionGroup as group:
                    raise group.exceptions[0] from None
    except (TimeoutError, httpx.TimeoutException) as exc:
        raise AuditError(
            "github_timeout", "GitHub did not respond within the scan deadline.", 504
        ) from exc
    except (httpx.RequestError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise AuditError(
            "github_response", "SafeShip could not read the GitHub response.", 502
        ) from exc
