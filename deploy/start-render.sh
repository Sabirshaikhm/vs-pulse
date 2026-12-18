#!/usr/bin/env bash
set -eu

mkdir -p /var/data/frontend /var/data/backend
python /app/camera_bridge.py serve &
bridge=$!
python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501 &
frontend=$!
caddy run --config /app/deploy/Caddyfile --adapter caddyfile &
proxy=$!

trap 'kill "$bridge" "$frontend" "$proxy" 2>/dev/null || true' EXIT
trap 'exit 143' TERM
trap 'exit 130' INT
wait -n "$bridge" "$frontend" "$proxy"
