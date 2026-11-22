"""Scenario tests for paths the existing suite does not run, written for the
AppMap runtime analysis.

They use the same in-memory MongoDB as test_routes.py and, for the MCP
client, small HTTP servers on 127.0.0.1. No real MCP server, scanner or
network service is touched. Each test asserts what a caller should see. Four
fail on this revision on purpose: each failure is a finding in
appmap-analysis/REPORT.md.
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from fastapi.testclient import TestClient
from mongomock_motor import AsyncMongoMockClient

from app.database import set_database
from app.main import app
from app.routes import endpoints
from app.services.mcp_client import MCPClient


@pytest.fixture(autouse=True)
def mock_db():
    db = AsyncMongoMockClient()["aimap_scenarios"]
    set_database(db)
    yield db
    set_database(None)


@pytest.fixture()
def client():
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture()
def ingest_dirs(tmp_path, monkeypatch):
    """An allowed folder named nuclei, and a sibling named nuclei-private."""
    allowed = tmp_path / "nuclei"
    sibling = tmp_path / "nuclei-private"
    allowed.mkdir()
    sibling.mkdir()
    monkeypatch.setattr(endpoints, "_INGEST_BASE_DIR", str(allowed))
    line = json.dumps({"template-id": "demo", "host": "http://10.0.0.5:11434",
                       "info": {"name": "Demo finding", "severity": "low"}})
    (allowed / "findings.jsonl").write_text(line + "\n")
    (sibling / "findings.jsonl").write_text(line + "\n")
    return allowed, sibling


class _MCPHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length) or b"{}")
        self.server.requests.append({"path": self.path, "method": body.get("method")})
        if self.server.redirect_to:
            self.send_response(307)
            self.send_header("Location", self.server.redirect_to + self.path)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        reply = json.dumps({"jsonrpc": "2.0", "id": body.get("id"), "result": {
            "protocolVersion": "2025-03-26", "capabilities": {"tools": {}},
            "serverInfo": {"name": "fake-mcp", "version": "0.1"}}}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(reply)))
        self.end_headers()
        self.wfile.write(reply)


class FakeMCPServer:
    def __init__(self, redirect_to=None):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), _MCPHandler)
        self.server.daemon_threads = True
        self.server.requests = []
        self.server.redirect_to = redirect_to
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    @property
    def url(self):
        return f"http://127.0.0.1:{self.server.server_port}"

    @property
    def requests(self):
        return self.server.requests

    def close(self):
        self.server.shutdown()
        self.server.server_close()


# --- What works -------------------------------------------------------------

def test_health_check_answers(client):
    assert client.get("/api/health").status_code == 200


def test_ingest_reads_file_in_allowed_folder(client, ingest_dirs):
    allowed, _ = ingest_dirs
    resp = client.post("/api/endpoints/ingest-nuclei", json={"findings_file": str(allowed / "findings.jsonl")})
    assert resp.status_code == 200, resp.text


async def test_mcp_client_initializes_with_a_plain_server():
    server = FakeMCPServer()
    try:
        mcp = MCPClient(server.url, mcp_path="/mcp", timeout=5)
        await mcp.initialize()
        await mcp.close()
        assert [r["method"] for r in server.requests][:1] == ["initialize"]
    finally:
        server.close()


# --- Findings: these fail on this revision ----------------------------------

def test_attack_stream_answers_for_unknown_attack(client):
    """Finding 1. The live attack log is a WebSocket; for an attack id that
    does not exist it should open and say so."""
    with client.websocket_connect("/api/attack/no-such-attack/stream") as ws:
        assert ws.receive_json() == {"error": "Attack not found"}


def test_ingest_refuses_file_in_sibling_folder(client, ingest_dirs):
    """Finding 2. Only files inside the allowed folder should be imported; a
    folder whose name merely starts the same way is outside it."""
    _, sibling = ingest_dirs
    resp = client.post("/api/endpoints/ingest-nuclei", json={"findings_file": str(sibling / "findings.jsonl")})
    assert resp.status_code == 400, f"{resp.status_code}: {resp.text}"


async def test_mcp_client_stays_on_the_server_it_was_pointed_at():
    """Finding 3. When a scanned MCP server answers with a redirect, the
    scanner should not send its requests to the other address."""
    private = FakeMCPServer()
    scanned = FakeMCPServer(redirect_to=private.url)
    try:
        mcp = MCPClient(scanned.url, mcp_path="/mcp", timeout=5)
        try:
            await mcp.initialize()
        except Exception:
            pass
        await mcp.close()
        assert private.requests == [], f"requests reached the redirect target: {private.requests}"
    finally:
        scanned.close()
        private.close()


@pytest.mark.xfail(strict=True, reason="Not fixed on appmap-fix: whether the default configuration should require sign-in is the maintainers' call (see FIXES.md)")
def test_default_config_requires_sign_in(client):
    """Finding 4. With the settings shipped in .env.example (no CLERK_ISSUER),
    the API should not serve data to a request with no sign-in."""
    resp = client.get("/api/endpoints")
    assert resp.status_code == 401, f"{resp.status_code}: anonymous request served"
