#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
[ -x .venv/bin/python ] || python3 -m venv .venv
.venv/bin/python -m pip install -q -r requirements.txt
[ -f config.yaml ] || cp config.example.yaml config.yaml
exec .venv/bin/python -m tilvar "$@"
