#!/usr/bin/env bash
set -euo pipefail

port="${DESIGNTIST_PORT:-18501}"
streamlit_bin="${DESIGNTIST_STREAMLIT_BIN:-streamlit}"
if ! command -v "${streamlit_bin}" >/dev/null 2>&1 && [[ -x .venv/bin/streamlit ]]; then
  streamlit_bin=".venv/bin/streamlit"
fi
exec "${streamlit_bin}" run app.py \
  --server.address 127.0.0.1 \
  --server.port "${port}" \
  --server.headless true
