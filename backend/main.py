"""FastAPI application serving the audit API and built React UI."""

import asyncio
import logging
import os
import re
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from dataclasses import asdict
from ipaddress import ip_address
from pathlib import Path
from uuid import UUID, uuid4

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from backend.analysis import analyze, score
from backend.fixtures import demo_snapshot
from backend.github import AuditError, Snapshot, ingest, parse_url
from backend.recommendations import GuidanceIndex, recommend
from backend.storage import ReportStore

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend" / "dist"
LOGGER = logging.getLogger(__name__)
CREDENTIAL = re.compile(r"(?:gh[pousr]_|github_pat_|gsk_|sk-|AKIA)[A-Za-z0-9_-]{12,}")
MAX_REQUEST = 2048
MAX_PUBLISHED_FINDINGS = 200


class AuditRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    url: str = Field(max_length=200)


class RateLimiter:
    def __init__(self):
        self.clients = defaultdict(deque)
        self.global_calls = deque()

    def allow(self, client: str) -> bool:
        now = time.monotonic()
        for key, calls in list(self.clients.items()):
            while calls and calls[0] <= now - 60:
                calls.popleft()
            if not calls:
                del self.clients[key]
        while self.global_calls and self.global_calls[0] <= now - 60:
            self.global_calls.popleft()
        if len(self.global_calls) >= 15 or len(self.clients.get(client, ())) >= 4:
            return False
        self.clients[client].append(now)
        self.global_calls.append(now)
        return True


def client_identity(request: Request) -> str:
    peer = request.client.host if request.client else "unknown"
    if peer in request.app.state.proxy_ips:
        forwarded = request.headers.get("x-forwarded-for", "").split(",")
        for value in reversed(forwarded):
            try:
                address = str(ip_address(value.strip()))
            except ValueError:
                return peer
            if address not in request.app.state.proxy_ips:
                return address
    return peer


@asynccontextmanager
async def lifespan(app: FastAPI):
    load_dotenv(ROOT / ".env")
    app.state.store = ReportStore(
        Path(os.getenv("SAFESHIP_DB", ROOT / "data" / "safeship.sqlite3"))
    )
    app.state.index = GuidanceIndex()
    app.state.limiter = RateLimiter()
    app.state.audit_slots = 4
    app.state.proxy_ips = {
        ip.strip() for ip in os.getenv("SAFESHIP_PROXY_IPS", "").split(",") if ip.strip()
    }
    app.state.demo = {
        name: await create_report(demo_snapshot(name), app.state.index, example=True)
        for name in ("flawed", "improved")
    }
    yield


app = FastAPI(title="SafeShip", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def response_security(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
    )
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(AuditError)
async def audit_error(request: Request, exc: AuditError):
    headers = {"Retry-After": "60"} if exc.status == 429 else None
    return JSONResponse(
        {"code": exc.code, "message": str(exc)}, status_code=exc.status, headers=headers
    )


async def create_report(snapshot: Snapshot, index: GuidanceIndex, *, example: bool = False) -> dict:
    analysis = await asyncio.to_thread(analyze, snapshot)
    findings = analysis.findings
    roadmap = await recommend(
        findings,
        index,
        "" if example else os.getenv("GROQ_API_KEY", ""),
        os.getenv("GROQ_MODEL") or "openai/gpt-oss-20b",
    )
    published_findings = []
    for item in findings[:MAX_PUBLISHED_FINDINGS]:
        clean = asdict(item)
        clean["path"] = CREDENTIAL.sub("[redacted]", item.path)
        published_findings.append(clean)
    return {
        "id": str(uuid4()),
        "example": example,
        "repository": {
            "name": CREDENTIAL.sub("[redacted]", snapshot.repository),
            "branch": CREDENTIAL.sub("[redacted]", snapshot.branch),
            "commit": snapshot.commit,
            "stars": snapshot.stars,
        },
        "coverage": {
            "recognized_paths": len(snapshot.indexed_paths),
            "eligible_files": len(snapshot.files) + snapshot.skipped_files,
            "scanned_files": len(snapshot.files),
            "skipped_files": snapshot.skipped_files,
            "python_files": analysis.python_files,
            "parsed_python_files": analysis.parsed_python_files,
            "tree_complete": snapshot.tree_complete,
            "languages": analysis.languages,
            "repository_evidence": {
                kind: {
                    "count": len(paths),
                    "paths": [CREDENTIAL.sub("[redacted]", path) for path in paths[:5]],
                }
                for kind, paths in analysis.evidence.items()
            },
        },
        "score": score(analysis),
        "finding_count": len(findings),
        "findings": published_findings,
        "roadmap": roadmap,
    }


@app.get("/api/health")
async def health():
    return {"status": "ok"}


@app.get("/api/demo/{example}")
async def demo(example: str, request: Request):
    if example not in request.app.state.demo:
        raise AuditError("report_not_found", "This example does not exist.", 404)
    return request.app.state.demo[example]


@app.post("/api/audits")
async def audit(request: Request):
    try:
        if int(request.headers.get("content-length", "0")) > MAX_REQUEST:
            raise AuditError("request_too_large", "The audit request is too large.", 413)
    except ValueError as exc:
        raise AuditError("invalid_request", "The audit request was not valid.", 400) from exc
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
        raise AuditError("invalid_request", "Send the repository URL as JSON.", 415)
    state = request.app.state
    if not state.limiter.allow(client_identity(request)):
        raise AuditError(
            "service_rate_limit", "Too many audit requests. Try again in a minute.", 429
        )
    body = bytearray()
    try:
        async with asyncio.timeout(5):
            async for chunk in request.stream():
                if len(body) + len(chunk) > MAX_REQUEST:
                    raise AuditError("request_too_large", "The audit request is too large.", 413)
                body.extend(chunk)
    except TimeoutError as exc:
        raise AuditError(
            "request_timeout", "The audit request took too long to arrive.", 408
        ) from exc
    try:
        payload = AuditRequest.model_validate_json(body)
    except ValueError as exc:
        raise AuditError("invalid_request", "Provide a URL in the audit request.", 422) from exc
    parse_url(payload.url)
    if state.audit_slots == 0:
        raise AuditError("service_busy", "All audit workers are busy. Try again soon.", 503)
    state.audit_slots -= 1
    try:
        snapshot = await ingest(payload.url, os.getenv("GITHUB_TOKEN", ""))
        report = await create_report(snapshot, state.index)
        await asyncio.to_thread(state.store.put, report)
        LOGGER.info(
            "audit complete: %d files and %d findings", len(snapshot.files), len(report["findings"])
        )
        return report
    finally:
        state.audit_slots += 1


@app.get("/api/audits/{report_id}")
async def get_audit(report_id: UUID, request: Request):
    report = await asyncio.to_thread(request.app.state.store.get, str(report_id))
    if report is None:
        raise AuditError("report_not_found", "This report is unavailable or has expired.", 404)
    return report


app.mount("/assets", StaticFiles(directory=FRONTEND / "assets", check_dir=False), name="assets")


@app.get("/")
async def home():
    index = FRONTEND / "index.html"
    if not index.is_file():
        return JSONResponse(
            {"message": "Build the frontend, then reload this page."}, status_code=503
        )
    return FileResponse(index, headers={"Cache-Control": "no-cache"})
