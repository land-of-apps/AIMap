# Runtime review: Bishop Fox AIMap (`backend/`)

@dividedmind: for your review. Code tested: `65c820c`, still upstream's latest on 25 Nov 2026.

## How to read this review

**Rafał: please review this before anything goes to the company.** Each report has four sections:

1. **Runtime check.** Was each finding found or confirmed by running the code? And would it still show with the AppMap recorder switched off?
2. **Coverage.** The defect classes that runtime tools look for, and whether this analysis covered each one:
   - **IAST** (inside the app while tests run)
   - **RASP** (inside the app in production, blocking attacks)
   - **DAST** (from outside, over HTTP)
   - runtime reliability
3. **Exploitability confidence** for each issue.
4. **Questions for you.** These include the untested candidates.

**Coverage key:** **Found** = a finding came out of this class. **Clean** = a passing scenario test covers it. **Not tested** = applies to this project but was not tried (a gap). **N/A** = doesn't apply to this kind of project.

**Exploitability confidence** is how sure we are that an attacker could use the defect in a real deployment. It is separate from whether the defect is real: every finding listed here was reproduced on 25 Nov 2026.
- **High:** default setup, a clear attacker path, and the behavior doesn't depend on our mocks.
- **Medium:** real, but needs a precondition we did not verify, such as attacker position, a non-default mode or how the real tool behaves.
- **Low:** depends on behavior our mock invented, or on an attacker who would already have bigger options.

The draft disclosure for the company is next to this file: `DISCLOSURE-DRAFT.md`. Nothing has been sent.


## 1. Runtime check

| # | Finding | Runtime evidence | Found or confirmed | Without recorder | Rerun 25 Nov |
| --- | --- | --- | --- | --- | --- |
| 1 | Scanned server redirects AIMap to a private address (MCP client) | mock servers' request logs, recorded calls | found | yes | fails on main, passes on fix |
| 1b | Same in the live probe, and the private reply is **stored** on the endpoint record | recorded return values, saved record | found (fresh run) | yes | same (3 tests) |
| 1c | Same in OpenClaw recon | request logs | found (fresh run) | yes | same |
| 2 | Nuclei import accepts a sibling folder | recorded path and parse call | confirmed | yes | same |
| 3 | Live attack log can't open (WebSocket sign-in) | recorded exception | found | yes | same |

Three of AIMap's own tests (`test_queries_module_constant` and the two `created_by` filter tests) fail in my environment both before and after the fix. They have nothing to do with the findings.

## 2. Coverage

This is a web app: FastAPI, MongoDB, Redis, Clerk sign-in, and an outbound scanner. **It's the project where our coverage has the biggest gaps.**

| Class | Technique | Status |
| --- | --- | --- |
| Requests to attacker-chosen hosts (SSRF) | IAST, RASP | **Found** (#1, three places). Direct targeting of private hosts is AIMap's design, so it's out of scope |
| Path traversal | IAST, RASP | **Found** (#2). Normal import: **Clean** |
| Authentication on every route | DAST | **Clean** for HTTP routes: a router-level `_auth` dependency is on all five routers. WebSocket: **Found** (#3, as a bug) |
| **Authorization / ownership (IDOR)** | DAST, IAST | **Not tested. Candidate.** `DELETE /scans/{id}`, `PUT /scans/{id}/status`, `PUT /ranges/{id}` and `DELETE /ranges/{id}` look records up by id only, with no `created_by` check. If AIMap is meant to keep users apart, any signed-in user can change or delete anyone's scans. If it's one shared team workspace, this is by design |
| **Mass assignment / NoSQL operators** | IAST, RASP | **Not tested. Candidate.** `create_scan` and `create_range` insert the request body as a raw dict, and `update_range` passes a raw dict to the database. A caller may be able to set fields such as `created_by` or `status`, or send `$`-operators |
| Command / argument injection | IAST, RASP | **Not tested.** Nuclei runs through `create_subprocess_exec` (`discovery/orchestrator.py` line 412). Which scan settings reach its arguments is unchecked |
| Secrets in logs | IAST | Not tested. Semgrep flagged `auth.py` line 68, which logs the token-error message; probably no token in it |
| CORS | DAST | Not tested. Default `*` with credentials off; sign-in is by bearer token, not cookie, so low risk |
| TLS verification off | IAST | By design (scanner) |
| Rate limiting | DAST | Not tested (a limiter exists) |
| Error leakage in responses | DAST | Not tested |
| Frontend (XSS and similar) | DAST | Not tested (backend only was in scope) |
| Reliability (time limits, retries) | Reliability | Not tested |

## 3. Exploitability confidence

| # | Suggested severity | Confidence | Why |
| --- | --- | --- | --- |
| 1, 1b, 1c | Medium | **High** | The attacker only has to run a server that AIMap scans, and scanning unknown servers is what AIMap does. Enrichment runs the probe on its own, and the private reply is stored where users can read it. Nothing depends on mock behavior. On a cloud host, the metadata service is the obvious target. Bishop Fox may rate this above Medium |
| 2 | Medium | **Low** | Needs a signed-in user **and** a sibling folder with a matching name. The default base folder is `/tmp/`, so it only matters when that folder sits next to similarly named ones |
| 3 | not security | n/a | Feature bug. The fix has a small risk (see the report) |

## 4. Questions for you

1. **Run the ownership test** (user A deletes user B's scan) before we send this. If AIMap is multi-user, it's the most important finding in this repo, and it's exactly what DAST and IAST tools catch.
2. Add a mass-assignment test: create a scan whose body sets `created_by` to someone else.
3. Trace which scan settings reach the Nuclei command line.
4. Is "High" exploitability fair for #1, given that Bishop Fox runs AIMap against the open internet?
