#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
bash -n image/buildtime/container/run
node --check index.js
PYTHONPYCACHEPREFIX="${TMPDIR:-/tmp}/welcome-pycache" python3 -m py_compile \
  readme_welcome.py \
  image/buildtime/container/welcome_ref.py
