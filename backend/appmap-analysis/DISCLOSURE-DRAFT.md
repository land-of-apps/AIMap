# Confidential security report: AIMap (Bishop Fox)

**To:** security@bishopfox.com (from AIMap's SECURITY.md)
**From:** Elizabeth Lawler, Founder, AppMap (AppLand Inc.)
**Date:** DRAFT, 25 November 2026
**Status:** Private. Not published. No public issue opened, as your SECURITY.md asks.

## What we are asking

We found two security issues in AIMap's backend, plus one functional bug, and are reporting them privately under your security policy. We will keep them confidential until you have fixed them, or for 90 days, whichever comes first, unless you ask for something different. Each issue comes with a proposed fix and the test that proves it. Use them or not, as you see fit.

## What we tested, and how

- **Version:** `backend/` at `65c820c` (initial commit, 28 Apr 2026). On 25 November 2026 this was still the latest public commit.
- We ran the public code on our own computers only. The tests use small **mock** MCP and "private" servers on our machine. We did not scan any real host, and we did not run AIMap against anything on the internet.
- AppMap recorded each test run: every function call with its arguments and return values. Each finding rests on **a test that fails on the current code and passes with the fix**, plus the **recording** of what the code did. We re-ran all the tests on 25 November 2026, and every finding still reproduces.

## Summary

Severities are our suggestion; please judge them yourselves.

| # | Suggested severity | What could happen |
| --- | --- | --- |
| 1 | Medium | A server that AIMap scans can redirect AIMap's requests to an address only AIMap can reach (server-side request forgery, CWE-918). In the live probe, AIMap also **saves the private address's answer** where AIMap users can read it |
| 2 | Medium | The Nuclei import check accepts files in a sibling folder whose name starts the same way (CWE-22) |
| 3 | Not security | The live attack log cannot open: the sign-in check fails on WebSocket connections |

## The findings

### 1 · Medium · A scanned server can turn AIMap against its own network

**Where:** three places that call outside servers with `follow_redirects=True`:
- `app/services/mcp_client.py` line 85 (`MCPClient`)
- `app/services/live_probe.py` line 52 (the live probe, which enrichment runs on every endpoint a scan finds)
- `app/services/attack_openclaw.py` line 174 (OpenClaw recon)

**What an attacker would get.** Anyone who runs a server that AIMap scans can answer AIMap with a redirect to an address that only the scanner can reach. That could be a cloud metadata service, an internal admin interface, or a database on the scanner's network. AIMap then sends its next request there. In the live probe, AIMap goes a step further and **stores the private address's reply** on the scanned endpoint's record, for example a model list becomes the endpoint's `model` and `tools`. Anyone who can see endpoint records in AIMap can then read what the private address returned. This needs no access to AIMap at all: the attacker only has to be scanned. Because enrichment runs the probe on its own, no one has to choose to attack.

**What happens.** The test points AIMap at a mock "scanned" server, which answers `307 Location: <private server>`. The private server's own log shows that it received AIMap's `initialize` and `notifications/initialized` requests. For the live probe, the recording shows the private server's answer saved on the endpoint record.

**How to reproduce.** Tests `test_mcp_client_stays_on_the_server_it_was_pointed_at`, `test_live_probe_stays_on_the_server_it_was_given`, `test_live_probe_does_not_store_answers_from_the_redirect_target`, `test_live_probe_unknown_protocol_stays_on_the_server`, `test_openclaw_recon_stays_on_the_target`.

**Why a static scan missed it.** Semgrep (`p/python`, `p/security-audit`, `p/secrets`) reported nothing here. Bandit flagged these same three web clients, but for a different reason: certificate checks are turned off (B501). It said nothing about redirects. `follow_redirects=True` is an ordinary setting that appears in most Python code using httpx. It only becomes dangerous when the other side is untrusted and answers with a redirect to a private address. That happens at run time, and a scanner reading the code has no way to see it.

**Suggested fix.** One shared `scanner_client()` that follows a redirect only to the same scheme, host and port, and raises `CrossHostRedirect` otherwise. Use it in all three places. A refused redirect could itself be reported as a finding about the scanned server.

**Risk of the fix.** Medium for some targets. A scanned server that redirects to another host name, such as a different https domain, is no longer followed, so a scan may report less about it. Same-host redirects, including `/mcp` to `/mcp/` and http to https on the same host and port, still work.

### 2 · Medium · The Nuclei import check accepts a sibling folder

**Where:** `app/routes/endpoints.py` line 281, the route `POST /api/endpoints/ingest-nuclei`

**What an attacker would get.** A signed-in AIMap user, or anyone who can call that route, can import files from a folder next to the allowed one, if its name starts the same way: `…/nuclei-private/` next to `…/nuclei/`. Those files are read and stored in AIMap.

**What happens.** The route resolves the path correctly (symbolic links and `..` are handled), then checks it with a text comparison: `resolved.startswith(base)`. `"…/nuclei-private/findings.jsonl"` starts with `"…/nuclei"`, so the check passes. The recording shows the file opened and parsed.

**How to reproduce.** Test `test_ingest_refuses_file_in_sibling_folder`.

**Why a static scan missed it.** Neither tool reported it. Bandit flagged this file, but only for its hard-coded temporary folder name (B108, line 14). The check uses `realpath` and then `startswith`, which looks like the textbook defense, and path-traversal rules see the sanitizer and stop. The flaw is a property of the folder names, which the recording shows as real values.

**Suggested fix.** Compare whole path parts: `Path(resolved).is_relative_to(base)`, or `os.path.commonpath([resolved, base]) == base`.

**Risk of the fix.** None expected for files inside the folder.

### 3 · Not security · The live attack log cannot open

**Where:** `app/auth.py`, `get_current_user`

The sign-in check expects an ordinary web request. On the live attack WebSocket it fails before the route's own token check runs, so the live log never opens. Our fix lets `get_current_user` accept the WebSocket and hand it to the route's existing `?token=` check.

**Risk of the fix.** Low. A WebSocket route added later without its own token check would be reachable without sign-in. A test per WebSocket route that connects without a token would catch that.

## What we did not test

The frontend, the attack modules other than OpenClaw recon, discovery against real search services, and any deployment configuration. Three of the project's own existing tests failed in our setup both before and after the fixes. They have nothing to do with these findings.

## What we can send you

- The test files, one patch per fix, and the AppMap recordings before and after each fix.
- A short video showing each problem, the code change and the fixed behavior.

All of it sits in a private repository. We can give your team access or send it as a file.

Elizabeth Lawler
Founder, AppMap · elizabeth@appmap.io
