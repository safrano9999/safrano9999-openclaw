#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node --check index.js
PYTHONPYCACHEPREFIX="${TMPDIR:-/tmp}/welcome-pycache" python3 -m py_compile readme_welcome.py
