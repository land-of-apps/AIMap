# Fresh run compared with the rebuilt analysis — AIMap backend

**Branch:** `appmap-fresh-run`, started from the project's code (`65c820c`) · **Date:** 2026-11-21

The rebuilt analysis (`appmap-analysis` branch) found that the MCP client follows redirects from
the servers it scans (finding #1). This fresh run started over from the project's code and looked
for the same pattern elsewhere. Two more places create an HTTP client with
`follow_redirects=True`: the live probe (`app/services/live_probe.py:50`), which runs on every
discovered endpoint during enrichment, including automatically after a scan
(`app/routes/scans.py:298`), and the OpenClaw attack module (`app/services/attack_openclaw.py:171`).

Six tests in `backend/tests/test_fresh_run.py` drive both. Each uses two mock HTTP servers on
127.0.0.1: a "scanned" server that answers every request with a redirect, and a "private" server
that stands for an address only the scanner can reach. No real service or network was touched.
Recorded with AppMap (appmap-python 4.0.0) inside a Docker container.

**Recording config.** The `app` package and the fresh-run tests. The paths run through private
helpers (`_probe_ollama`, `_probe_unknown`, `_safe_get`, `_phase_recon`), all recorded by default;
no config change was needed.

## Result

| Test | Result | Relation to the rebuilt findings |
| --- | --- | --- |
| Live probe reads the server it was given (control) | ✅ pass | — |
| OpenClaw recon reads its target (control) | ✅ pass | — |
| Live probe stays on the server it was given | ❌ fail | **Same cause as #1**, in the live probe |
| Live probe does not store answers from the redirect target | ❌ fail | **Same cause as #1**, and worse: the private server's answer is saved |
| Live probe with protocol `unknown` stays on the server | ❌ fail | **Same cause as #1** |
| OpenClaw recon stays on its target | ❌ fail | **Same cause as #1**, in the OpenClaw module |

## What the recordings show

| Recording | Calls recorded | Requests the private mock received |
| --- | --- | --- |
| Live probe, `ollama` | `probe_endpoint` → `_probe_ollama` → `_safe_get` ×4, each to the scanned URL | `/`, `/api/version`, `/api/tags`, `/api/ps` |
| Live probe, stored data | same path | same four; returned `model` and `tools` = `private-only-model:latest` |
| Live probe, `unknown` | `probe_endpoint` → `_probe_unknown` → `_probe_ollama` | `/`, `/`, `/api/version`, `/api/tags`, `/api/ps` |
| OpenClaw recon | `OpenClawAttackEngine#_phase_recon`, `_log_step(action=GET <scanned URL> …)` | `/`, `/api/v1/info` |

In every case the recorded arguments show only the scanned server's address; the redirect happens
inside httpx, which is not recorded. The mock servers' request logs show where the requests went.
Recordings are in `fresh-evidence/`.

## What is new

Finding #1 showed AIMap *sending* requests to an address chosen by the scanned server. The live
probe goes one step further: it reads the private address's reply and saves it on the scanned
endpoint's record (here, the model list from `/api/tags` becomes the endpoint's `model` and
`tools`). Whoever can see endpoint records in AIMap can then read what the private address
returned. The probe also runs without anyone choosing to attack: enrichment calls it for each
endpoint a scan finds.

## Summary

No contradiction with the rebuilt findings. Finding #1 is wider than the MCP client: the same
redirect setting is in the live probe and the OpenClaw module, and the live probe stores what it
reads. This may justify raising #1 from medium; that is a judgement for the maintainers. The fix
in `REPORT.md` (`follow_redirects=False`, or follow only same-host redirects) applies to all three
clients; one shared client factory would keep them consistent.
