# AppMap Runtime Analysis — AIMap backend

**Scope:** `backend/` at `65c820c` (Initial commit) · **Date:** 2026-11-21 ·
**Branch:** `appmap-analysis` (recording config, scenario tests, this report)

**Method:** runtime analysis. The existing suite and seven new scenario tests in
`backend/tests/test_appmap_scenarios.py` (160 tests run, 6 skipped) were recorded with AppMap
(appmap-python 4.0.0, CLI 3.206.0), run inside a Docker container.

> ⚠️ **How this analysis works.** AppMap records every function call, argument and return value
> while tests run. The existing tests cover the REST routes with an in-memory MongoDB; seven
> scenario tests were written for paths they do not run: the live attack log, importing Nuclei
> results, the MCP client against a server that redirects, and the API with the settings shipped
> in `.env.example`. The MCP tests use small HTTP servers on 127.0.0.1; no real MCP server,
> scanner or network service was touched. Every test asserts what a caller should see, so a
> failing test is a finding. Produced with the beta `appmap-analyze` skill.

## What the code does

AIMap finds and assesses exposed AI services (MCP servers, Ollama, ComfyUI and others). The
backend is a FastAPI app: it stores discovered endpoints in MongoDB, imports scanner results such
as Nuclei findings, runs attack modules against endpoints, and streams each attack's log to the
web app over a WebSocket. Sign-in uses Clerk; every `/api` route depends on `get_current_user`.

## Summary

| Severity | Findings | Action required |
| --- | --- | --- |
| 🔴 High | 0 | — |
| 🟡 Medium | 3 (#1, #2, #3) | Fix the folder check; stop the MCP client following redirects; fix sign-in on WebSockets |
| 🟢 Low | 1 (#4) | Make the anonymous "local" user an explicit opt-in |

154 of 161 tests pass. Four failures are the findings; three are existing failures noted under
Analysis detail.

## Findings

### 1 · 🟡 MEDIUM — A scanned MCP server can redirect AIMap's requests to another address

**File:** [backend/app/services/mcp_client.py:85](../app/services/mcp_client.py#L85) ·
**Evidence:** failing test `test_mcp_client_stays_on_the_server_it_was_pointed_at`; recorded
request logs ([evidence](evidence/test_mcp_client_stays_on_the_server_it_was_pointed_at.appmap.json),
events 3, 5, 35)

**Background.** `MCPClient` is how AIMap talks to MCP servers it has found on the internet. Its
HTTP client follows redirects (`follow_redirects=True`), so whatever the scanned server answers
with `Location:` decides where AIMap's next request goes.

```
MCPClient(127.0.0.1:44357).initialize                       scanned server (event 5)
  _send_jsonrpc(url=…:44357/mcp, method=initialize)
    POST …:44357/mcp ──▶ 307 Location: 127.0.0.1:42515/mcp
    POST …:42515/mcp  initialize                            "private" server (event 3)
    POST …:42515/mcp  notifications/initialized             (request log, event 35)
```

```
$ node analyze.mjs tree tmp/appmap/pytest/test_mcp_client_stays_on_the_server_it_was_pointed_at.appmap.json --params --depth 4 --hide mock_db,ingest_dirs,client
FakeMCPServer#url (get)() -> http://127.0.0.1:42515   <thread 1>
FakeMCPServer#url (get)() -> http://127.0.0.1:44357   <thread 1>
MCPClient#initialize -> <coroutine object MCPClient.initialize …   <thread 1>
MCPClient#discover_endpoint -> <coroutine object MCPClient.discover_en…   <thread 1>
MCPClient#_send_jsonrpc(url=http://127.0.0.1:44357/mcp, method=initialize, params={'protocolVersion': '2024-11-05', 'capa…) -> <coroutine object MCPClient._send_jsonr…   <thread 1>
…
```

Recorded request log of the redirect target (event 35): `[{'path': '/mcp', 'method':
'initialize'}, {'path': '/mcp', 'method': 'notifications/initialized'}]`. The redirect itself
happens inside httpx, which is not recorded; the servers' logs show where the requests went.

**What is off.** Anyone who runs a server AIMap scans can point AIMap at an address only AIMap
can reach: a cloud metadata service, an internal admin API, a database on the scanner's network.
A scanning tool takes this input from untrusted servers by design, so this is the server-side
request forgery pattern (CWE-918).

**Fix.** Create the client with `follow_redirects=False` and treat a redirect as a finding about
the scanned server; or follow only redirects that keep the same host. The regression test is
`test_mcp_client_stays_on_the_server_it_was_pointed_at`.

### 2 · 🟡 MEDIUM — The Nuclei import folder check accepts a sibling folder with a similar name

**File:** [backend/app/routes/endpoints.py:281](../app/routes/endpoints.py#L281) ·
**Evidence:** failing test `test_ingest_refuses_file_in_sibling_folder`; recorded values
([evidence](evidence/test_ingest_refuses_file_in_sibling_folder.appmap.json), events 9, 11)

**Background.** `POST /api/endpoints/ingest-nuclei` imports a Nuclei results file from the
server's disk. It should only read files inside `INGEST_BASE_DIR`, and checks this by comparing
the start of the resolved path as text.

```
allowed folder:  …/nuclei
file asked for:  …/nuclei-private/findings.jsonl
"…/nuclei-private/findings.jsonl".startswith("…/nuclei")  → True    check passes
  ingest_nuclei_findings(findings_file=…/nuclei-private/findings.jsonl)   (event 9)
    _parse_jsonl(…/nuclei-private/findings.jsonl) → [{'template-id': 'demo', …}]  (event 11)
```

**What is right.** The route resolves symbolic links and rejects `..`, so the common ways out of
the folder are closed.

**What is off.** Any folder whose name begins with the allowed folder's name is treated as inside
it, and its files are read and stored (CWE-22).

**Fix.** Compare whole path components: `os.path.commonpath([resolved, base]) == base`, or
`Path(resolved).is_relative_to(base)`. The regression test is
`test_ingest_refuses_file_in_sibling_folder`.

### 3 · 🟡 MEDIUM — The live attack log cannot open: the sign-in check fails on WebSockets

**File:** [backend/app/main.py:70](../app/main.py#L70) · **Evidence:** failing test
`test_attack_stream_answers_for_unknown_attack`; recorded exception
([evidence](evidence/test_attack_stream_answers_for_unknown_attack.appmap.json), event 2)

**Background.** `app/main.py` adds `get_current_user` to every `/api` router, including the
attack router, whose `/attack/{id}/stream` route is a WebSocket. `get_current_user` takes an HTTP
`Request`; a WebSocket connection has none.

```
$ node analyze.mjs tree tmp/appmap/pytest/test_attack_stream_answers_for_unknown_attack.appmap.json --params --depth 4 --hide mock_db,ingest_dirs,client
auth.get_current_user  !! TypeError: get_current_user() missing 1 required positional argument: 'request'   <thread 1>
```

**What is right.** `attack_stream` does its own token check for WebSockets; it is never reached.

**What is off.** Every connection to the live attack log fails before the stream starts, so the
web app's live view of an attack never shows anything. The scan progress WebSocket
(`app/routes/scans.py:341`) is included the same way and should fail alike (source only; no test
drove it). It fails closed: nobody gets in.

**Fix.** Include the attack router without the router-level dependency and add
`Depends(get_current_user)` to its HTTP routes only, or make the dependency accept
`HTTPConnection`. The regression test is `test_attack_stream_answers_for_unknown_attack`.

### 🟢 Low

- **4** · With the settings in `.env.example`, every API request is served as the user "local" —
  [backend/app/auth.py:36](../app/auth.py#L36) — when `CLERK_ISSUER` is empty, as it is in the
  shipped example, `get_current_user` returns `{"user_id": "local"}` and an anonymous
  `GET /api/endpoints` is answered with 200
  ([evidence](evidence/test_default_config_requires_sign_in.appmap.json)). This is meant for local
  development, but nothing warns when a deployment runs that way. Require an explicit
  `AUTH_DISABLED=true` and log a warning at start-up; regression test
  `test_default_config_requires_sign_in`.

## Checks performed

| Check | Result | Note |
| --- | --- | --- |
| Requests to addresses chosen by scanned servers | 🟡 → #1 | redirects followed |
| Paths read from the server's disk | 🟡 → #2 | text prefix check |
| Sign-in on every route type | 🟡 → #3, 🟢 → #4 | WebSocket routes; default settings |
| Import of a file in the allowed folder, plain MCP handshake, health check | ✅ | 3 passing scenario tests |
| Recorder side effects | ✅ none | the same seven tests fail with and without the recorder |
| Noise check | ✅ | all recorded calls are AIMap's own code |

## What the recordings showed

| # | Evidence | Found by the recording, or confirmed by it |
| --- | --- | --- |
| 1 | recorded request logs, failing test | found: requests reached the redirect target |
| 2 | recorded values, failing test | confirmed: the sibling folder's file was parsed |
| 3 | recorded exception, failing test | found: `TypeError` in the sign-in check, before the route runs |
| 4 | failing test | confirmed: anonymous request served (source shows why) |

All four rest on a failing test, three on recorded values or exceptions; two were found by the
recordings and two confirmed.

<details>
<summary><b>Analysis detail</b> — tests, existing failures, tooling</summary>

### Tests written for this analysis

`backend/tests/test_appmap_scenarios.py`: 3 pass and 4 fail (the findings). `tests/conftest.py`
imports `appmap.http` while recording.

### Existing failures

These fail with and without the recorder and are not findings of this analysis:
`test_discovery.py::TestShodanQueries::test_queries_module_constant` (expects an `mcp` key that
`AGENT_QUERIES` no longer has), and `test_routes.py::TestScansList::test_filter_by_created_by` and
`TestRangesList::test_filter_by_created_by` (return 0 rows where 1 is expected). See
`plain-run.txt`.

### About the tooling

httpx does not go through `http.client`, so the MCP client's requests do not appear as HTTP
events; the test servers' request logs are recorded as return values instead. Async route
handlers are recorded when the coroutine is created, so their return values show as coroutine
objects.

</details>

## How this analysis was invoked

- **Request:** rebuild the AppMap analysis of AIMap for the Forgepoint review.
- **Run:** `APPMAP=true APPMAP_DISPLAY_PARAMS=true python -m pytest tests` in `python:3.12-slim`
  with `backend/` mounted at `/src`.
- **Plain run:** `python -m pytest -rA tests`, output in [plain-run.txt](plain-run.txt).
