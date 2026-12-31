#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3.10 ou plus récent est nécessaire."
  exit 1
fi

python3 - <<'PY'
import sys
if sys.version_info < (3, 10):
    raise SystemExit("Python 3.10 ou plus récent est nécessaire.")
PY

if [ ! -x ".venv/bin/python" ]; then
  python3 -m venv .venv
fi

".venv/bin/python" -m pip install -U pip
".venv/bin/python" -m pip install -e ".[dev]"

if ! command -v npm >/dev/null 2>&1; then
  echo "Node.js et npm sont nécessaires pour compiler le dashboard."
  exit 1
fi

(
  cd frontend
  npm ci
  npm run build
)

echo "Installation terminée."
