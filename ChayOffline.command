#!/bin/bash
set -e
cd "$(dirname "$0")/backend"
if [[ $(uname -s) == Darwin && $(/usr/sbin/sysctl -n hw.optional.arm64 2>/dev/null) == 1 ]]; then
  exec /usr/bin/arch -arm64 .venv/bin/python launcher99.py
fi
exec .venv/bin/python launcher99.py
