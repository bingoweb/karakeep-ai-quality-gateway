#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

python3 -m py_compile app.py list-automation/karakeep-list-automation.py
python3 -B -m unittest discover -s tests -p 'test_*.py' -v
