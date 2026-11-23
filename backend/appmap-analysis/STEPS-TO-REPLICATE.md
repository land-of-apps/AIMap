# Steps to replicate: AIMap backend

One section per finding in `REPORT.md`. Each gives the test that shows it, the command that runs and records just that test, the saved recording, and what to look for. Do steps 1 and 2 of `setup/SETUP.md` first (build the image, install the project). Run every command from the project folder (`backend/`).

The tests assert what a caller should see, so on the published code (`main`) a finding's test **fails**. On `appmap-fix` it passes; `fix-evidence/` holds that recording. Recordings land in `tmp/appmap/`.

Record every test at once:

```sh
./appmap-analysis/setup/run-python.sh . ". /venv/bin/activate && APPMAP=true APPMAP_DISPLAY_PARAMS=true python -m pytest tests"
```

## 1 · Medium · A scanned MCP server can redirect AIMap's requests to another address

From the report: **File:** [backend/app/services/mcp_client.py:85](../app/services/mcp_client.py#L85) · **Evidence:** failing test `test_mcp_client_stays_on_the_server_it_was_pointed_at`; recorded request logs ([evidence](evidence/test_mcp_client_stays_on_the_server_it_was_pointed_at.appmap.json), events 3, 5, 35)

- **Test:** `test_mcp_client_stays_on_the_server_it_was_pointed_at` in `tests/test_appmap_scenarios.py`
- **Run and record just this test:**

  ```sh
  ./appmap-analysis/setup/run-python.sh . ". /venv/bin/activate && APPMAP=true APPMAP_DISPLAY_PARAMS=true python -m pytest tests/test_appmap_scenarios.py::test_mcp_client_stays_on_the_server_it_was_pointed_at"
  ```
- **Saved recording:** `evidence/test_mcp_client_stays_on_the_server_it_was_pointed_at.appmap.json`
- **After the fix:** check out `appmap-fix` and run the same command; the test passes. `FIXES.md` names the matching recording in `fix-evidence/`.
- **What to look for:** the report section above names the events and recorded values; open the recording in the AppMap extension, or print its calls with the appmap-analyze skill's `analyze.mjs tree <recording> --params`.

## 2 · Medium · The Nuclei import folder check accepts a sibling folder with a similar name

From the report: **File:** [backend/app/routes/endpoints.py:281](../app/routes/endpoints.py#L281) · **Evidence:** failing test `test_ingest_refuses_file_in_sibling_folder`; recorded values ([evidence](evidence/test_ingest_refuses_file_in_sibling_folder.appmap.json), events 9, 11)

- **Test:** `test_ingest_refuses_file_in_sibling_folder` in `tests/test_appmap_scenarios.py`
- **Run and record just this test:**

  ```sh
  ./appmap-analysis/setup/run-python.sh . ". /venv/bin/activate && APPMAP=true APPMAP_DISPLAY_PARAMS=true python -m pytest tests/test_appmap_scenarios.py::test_ingest_refuses_file_in_sibling_folder"
  ```
- **Saved recording:** `evidence/test_ingest_refuses_file_in_sibling_folder.appmap.json`
- **After the fix:** check out `appmap-fix` and run the same command; the test passes. `FIXES.md` names the matching recording in `fix-evidence/`.
- **What to look for:** the report section above names the events and recorded values; open the recording in the AppMap extension, or print its calls with the appmap-analyze skill's `analyze.mjs tree <recording> --params`.

## 3 · Medium · The live attack log cannot open: the sign-in check fails on WebSockets

From the report: **File:** [backend/app/main.py:70](../app/main.py#L70) · **Evidence:** failing test `test_attack_stream_answers_for_unknown_attack`; recorded exception ([evidence](evidence/test_attack_stream_answers_for_unknown_attack.appmap.json), event 2)

- **Test:** `test_attack_stream_answers_for_unknown_attack` in `tests/test_appmap_scenarios.py`
- **Run and record just this test:**

  ```sh
  ./appmap-analysis/setup/run-python.sh . ". /venv/bin/activate && APPMAP=true APPMAP_DISPLAY_PARAMS=true python -m pytest tests/test_appmap_scenarios.py::test_attack_stream_answers_for_unknown_attack"
  ```
- **Saved recording:** `evidence/test_attack_stream_answers_for_unknown_attack.appmap.json`
- **After the fix:** check out `appmap-fix` and run the same command; the test passes. `FIXES.md` names the matching recording in `fix-evidence/`.
- **What to look for:** the report section above names the events and recorded values; open the recording in the AppMap extension, or print its calls with the appmap-analyze skill's `analyze.mjs tree <recording> --params`.

## 4 · Low · With the settings in `.env.example`, every API request is served as the user "local" —

From the report: With the settings in `.env.example`, every API request is served as the user "local" — [backend/app/auth.py:36](../app/auth.py#L36) — when `CLERK_ISSUER` is empty, as it is in the shipped example, `get_current_user` returns `{"user_id": "local"}` and an anonymous `GET /api/endpoints` is answered with 200 ([evidence](evidence/test_default_config_requires_sign_in.appmap.json)). This is meant for local development, but nothing warns when a deployment runs that way. Require an explicit `AUTH_DISABLED=true` and log a warning at start-up; regression test `test_default_config_requires_sign_in`. ## Checks performed | Check | Result | Note | | --- | --- | --- | | Requests to addresses chosen by scanned servers | 🟡 → #1 | redirects followed | | Paths read from the server's disk | 🟡 → #2 | text prefix check | | Sign-in on every route type | 🟡 → #3, 🟢 → #4 | WebSocket routes; default settings | | Im

- **Test:** `test_default_config_requires_sign_in` in `tests/test_appmap_scenarios.py`
- **Run and record just this test:**

  ```sh
  ./appmap-analysis/setup/run-python.sh . ". /venv/bin/activate && APPMAP=true APPMAP_DISPLAY_PARAMS=true python -m pytest tests/test_appmap_scenarios.py::test_default_config_requires_sign_in"
  ```
- **Saved recording:** `evidence/test_default_config_requires_sign_in.appmap.json`
- **After the fix:** check out `appmap-fix` and run the same command; the test passes. `FIXES.md` names the matching recording in `fix-evidence/`.
- **What to look for:** the report section above names the events and recorded values; open the recording in the AppMap extension, or print its calls with the appmap-analyze skill's `analyze.mjs tree <recording> --params`.

## Browse the recordings

The AppMap command-line tool has a small web interface for looking through recordings: a
dashboard, the endpoints, the hotspots (where time went), and each recording's call tree.
First build each folder's index (once, and again after adding recordings); without it `query ui` stops with "query DB not found". From the project folder:

```sh
npx @appland/appmap@latest index --appmap-dir appmap-analysis/evidence && npx @appland/appmap@latest query ui --appmap-dir appmap-analysis/evidence
npx @appland/appmap@latest index --appmap-dir appmap-analysis/fix-evidence && npx @appland/appmap@latest query ui --appmap-dir appmap-analysis/fix-evidence
npx @appland/appmap@latest index --appmap-dir appmap-analysis/fresh-evidence && npx @appland/appmap@latest query ui --appmap-dir appmap-analysis/fresh-evidence
npx @appland/appmap@latest index --appmap-dir appmap-analysis/traces && npx @appland/appmap@latest query ui --appmap-dir appmap-analysis/traces
npx @appland/appmap@latest index --appmap-dir tmp/appmap && npx @appland/appmap@latest query ui --appmap-dir tmp/appmap    # anything you recorded yourself
```

`evidence/` holds the recordings behind the findings, `fix-evidence/` the same scenarios after
the fix, `fresh-evidence/` a second run, and `traces/` every recording from the last runs.

It opens in your browser. Add `--port 4000` for a fixed address, or `--no-open` when an agent
starts it for someone else. It runs only on the computer that starts it (localhost), so the
person looking has to be on that computer. To share with someone elsewhere, use the videos or
the diagram pages. From the command line, or for an agent: `appmap query tree <recording>`,
`appmap query hotspots`, and `appmap query mcp` (the same queries as tools for an AI agent). To give Claude Code those tools for an indexed folder:
`claude mcp add appmap-query -- npx -y @appland/appmap@latest query mcp --appmap-dir <folder>`.
