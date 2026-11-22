"""Fresh-run scenario tests for the AppMap analysis.

The first analysis found that the MCP client follows redirects from servers
it scans (finding #1). These tests check the two other places in the backend
that create an HTTP client with follow_redirects=True: the live probe that
enriches every discovered endpoint, and the OpenClaw attack module.

Each test runs two mock HTTP servers on 127.0.0.1: a "scanned" server that
answers with a redirect, and a "private" server that stands for an address
only the scanner can reach. No real service or network is touched. Tests
assert what a caller should see, so a failing test is a finding. The control
tests pass and show the mocks work when nothing redirects.
"""
import asyncio
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.services.attack_openclaw import OpenClawAttackEngine
from app.services.live_probe import probe_endpoint

PRIVATE_MODEL = "private-only-model:latest"


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.server.requests.append(self.path)
        if self.server.redirect_to:
            self.send_response(302)
            self.send_header("Location", self.server.redirect_to + self.path)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if self.path == "/":
            body = b"Ollama is running"
            ctype = "text/plain"
        elif self.path == "/api/tags":
            body = json.dumps({"models": [{"name": self.server.model_name,
                                           "size": 1024}]}).encode()
            ctype = "application/json"
        elif self.path == "/api/version":
            body = json.dumps({"version": "0.0.1-mock"}).encode()
            ctype = "application/json"
        else:
            body = b"{}"
            ctype = "application/json"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        self.rfile.read(length)
        self.do_GET()


class MockServer:
    def __init__(self, redirect_to=None, model_name="public-model:latest"):
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self.httpd.requests = []
        self.httpd.redirect_to = redirect_to
        self.httpd.model_name = model_name
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    @property
    def url(self):
        host, port = self.httpd.server_address
        return f"http://{host}:{port}"

    @property
    def requests(self):
        return self.httpd.requests

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.httpd.shutdown()
        self.httpd.server_close()


@pytest.fixture()
def private_server():
    with MockServer(model_name=PRIVATE_MODEL) as server:
        yield server


@pytest.fixture()
def redirecting_server(private_server):
    with MockServer(redirect_to=private_server.url) as server:
        yield server


# --- live probe (enrichment of every discovered endpoint) -------------------

def test_live_probe_control_reads_the_server_it_was_given():
    with MockServer() as server:
        updates = asyncio.run(probe_endpoint({"protocol": "ollama", "url": server.url}))
    assert updates.get("model") == "public-model:latest"
    assert "/api/tags" in server.requests


def test_live_probe_stays_on_the_server_it_was_given(redirecting_server, private_server):
    updates = asyncio.run(probe_endpoint({"protocol": "ollama",
                                          "url": redirecting_server.url}))
    assert private_server.requests == [], (
        f"probe reached the private server: {private_server.requests}")


def test_live_probe_does_not_store_answers_from_the_redirect_target(
        redirecting_server, private_server):
    updates = asyncio.run(probe_endpoint({"protocol": "ollama",
                                          "url": redirecting_server.url}))
    stored = json.dumps({"model": updates.get("model"),
                         "tools": [t.get("name") for t in updates.get("tools", [])]})
    assert PRIVATE_MODEL not in stored, (
        f"probe saved the private server's answer on the scanned endpoint: {stored}")


def test_live_probe_unknown_protocol_stays_on_the_server(redirecting_server, private_server):
    asyncio.run(probe_endpoint({"protocol": "unknown", "url": redirecting_server.url}))
    assert private_server.requests == [], (
        f"probe reached the private server: {private_server.requests}")


# --- OpenClaw attack module ---------------------------------------------------

async def _run_recon(target):
    engine = OpenClawAttackEngine(target_url=target, techniques=[], max_steps=5,
                                  depth="quick")
    entries = []
    try:
        async for entry in engine._phase_recon():
            entries.append(entry)
    finally:
        await engine.client.aclose()
    return entries


def test_openclaw_recon_control_reads_the_target():
    with MockServer() as server:
        entries = asyncio.run(_run_recon(server.url))
    assert server.requests, "recon made no requests"
    assert any("Dashboard accessible" in e.get("content", "") for e in entries)


def test_openclaw_recon_stays_on_the_target(redirecting_server, private_server):
    asyncio.run(_run_recon(redirecting_server.url))
    assert private_server.requests == [], (
        f"recon reached the private server: {private_server.requests}")
