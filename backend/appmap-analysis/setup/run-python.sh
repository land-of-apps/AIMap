#!/bin/sh
# run-python.sh <project dir> <command...>
# Runs a command in the Python image with the project mounted at /src and a
# per-project virtualenv kept in ./.venvs so installs survive between runs.
# --network host lets the tests' mock servers on 127.0.0.1 work. Nothing else
# on the network is used.
set -e
d="$(cd "$1" && pwd)"; shift
mkdir -p "$(pwd)/.venvs/$(basename "$d")"
exec docker run --rm --network host -e APPMAP -e APPMAP_DISPLAY_PARAMS \
  -v "$d":/src -v "$(pwd)/.venvs/$(basename "$d")":/venv -w /src appmap-lab-py312 sh -c "$*"
