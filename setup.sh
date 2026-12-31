#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
LOG="$PWD/setup.log"
exec > >(tee -a "$LOG") 2>&1
echo "[$(date)] debut de setup.sh"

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
".venv/bin/python" -m pip install -e "."

if command -v npm >/dev/null 2>&1; then
  (
    cd frontend
    npm ci
    npm run build
  )
elif [ -f "frontend/compile/index.html" ]; then
  echo "Node.js absent : utilisation du dashboard précompilé frontend/compile"
else
  echo "Node.js est absent et le dashboard précompilé frontend/compile est introuvable."
  exit 1
fi

echo "Installation terminée."
