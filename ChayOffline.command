#!/bin/bash
set -e
cd "$(dirname "$0")/backend"
PY=.venv/bin/python
[[ -x "$PY" ]] || PY=../.venv/bin/python
[[ -x "$PY" ]] || { echo "Chưa có môi trường Python"; exit 1; }
if [[ $(uname -s) == Darwin && $(/usr/sbin/sysctl -n hw.optional.arm64 2>/dev/null) == 1 ]]; then
  exec /usr/bin/arch -arm64 "$PY" launcher99.py
fi
exec "$PY" launcher99.py
