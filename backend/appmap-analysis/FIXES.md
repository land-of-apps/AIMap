# Fixes for the AppMap findings — AIMap backend

**Branch:** `appmap-fix` (built on `appmap-analysis` and `appmap-fresh-run`) · **Date:** 2026-11-21

Each finding in `REPORT.md` and `FRESH-RUN.md` has a fix on this branch. The finding's failing test
now passes, and the AppMap recording of that test was made again to show the new flow. To accept
a fix, merge the commit that makes it (or the whole branch); to decline one, leave it out.

Tests: `pytest tests` — 163 pass, 6 skipped, 1 expected failure (below). The three existing
failures listed in `REPORT.md` are unchanged. The scenario tests use mock HTTP servers on
127.0.0.1; no scanned service or live system is used.

| # | Finding | Fix | Where | Test that now passes |
| --- | --- | --- | --- | --- |
| 1 | A scanned MCP server can redirect AIMap's requests to another address | `scanner_client()`: an httpx client that follows only redirects to the same scheme, host and port, and raises `CrossHostRedirect` otherwise | `app/services/http_safety.py`, `mcp_client.py` | `test_mcp_client_stays_on_the_server_it_was_pointed_at` |
| 1b | The same in the live probe, which also saved the private answer (fresh run) | The live probe uses `scanner_client()` | `app/services/live_probe.py` | the three `test_live_probe_*` tests |
| 1c | The same in the OpenClaw module (fresh run) | OpenClaw uses `scanner_client()` | `app/services/attack_openclaw.py` | `test_openclaw_recon_stays_on_the_target` |
| 2 | The Nuclei import check accepts a sibling folder | `Path(resolved).is_relative_to(base)` | `app/routes/endpoints.py` | `test_ingest_refuses_file_in_sibling_folder` |
| 3 | The live attack log cannot open | `get_current_user` takes an `HTTPConnection` and passes a WebSocket to the route's own token check | `app/auth.py` | `test_attack_stream_answers_for_unknown_attack` |

**Not changed.** `test_default_config_requires_sign_in` (low finding) is marked `xfail`: whether
the default configuration should require sign-in is a decision for the maintainers.

## Risk analysis

| Fix | What could go wrong | How likely | Mitigation |
| --- | --- | --- | --- |
| 1, 1b, 1c | A scanned server that redirects to another host (for example http → https on a different name) is no longer followed, so a scan may report less about it | Medium for some servers | Same-host redirects (including `/mcp` → `/mcp/` and http → https on the same host and port) are still followed; a refused redirect could be reported as a finding about that server |
| 2 | None expected for files inside the folder | Very low | — |
| 3 | A WebSocket route added later without its own token check would be reachable without sign-in | Low today (both WebSocket routes check `?token=`) | The docstring says so; a test per WebSocket route that connects without a token would catch it |

## Before and after, as AppMap recorded it

Each fix's before graph, code change and after graph are side by side in
[`before-after/BEFORE-AFTER.md`](before-after/BEFORE-AFTER.md).
