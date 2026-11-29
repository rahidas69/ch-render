#!/bin/bash
set -e

export DISPLAY=:99
PORT="${PORT:-10000}"
VNC_PASSWORD="${VNC_PASSWORD:-changeme}"
PROFILE_DIR="${PROFILE_DIR:-/tmp/chrome-profile}"

cleanup() {
    echo "[shutdown] Saving profile to Turso before spin-down..."
    python3 /app/sync_sqlite.py save
    exit 0
}
trap cleanup SIGTERM SIGINT

python3 /app/sync_sqlite.py restore

Xvfb :99 -screen 0 1024x640x16 -ac &
sleep 1

fluxbox &

chromium \
    --no-sandbox \
    --disable-dev-shm-usage \
    --disable-gpu \
    --disable-software-rasterizer \
    --disable-background-networking \
    --disable-sync \
    --renderer-process-limit=2 \
    --js-flags="--max-old-space-size=128" \
    --no-first-run \
    --no-default-browser-check \
    --user-data-dir="$PROFILE_DIR" \
    --window-size=1024,640 \
    --start-maximized \
    "https://www.google.com" &

mkdir -p ~/.vnc
x11vnc -storepasswd "$VNC_PASSWORD" ~/.vnc/passwd
x11vnc -display :99 -rfbauth ~/.vnc/passwd -listen localhost -forever -shared -bg

python3 /app/sync_sqlite.py daemon &

exec websockify --web=/usr/share/novnc/ "$PORT" localhost:5900
