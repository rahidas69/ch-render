#!/bin/bash
set -e

export DISPLAY=:99
PORT="${PORT:-10000}"
VNC_PASSWORD="${VNC_PASSWORD:-changeme}"
PROFILE_DIR="${PROFILE_DIR:-/tmp/chrome-profile}"

cleanup() {
    echo "[shutdown] Saving profile to SQLite before exit..."
    python3 /app/sync_sqlite.py save
    exit 0
}
trap cleanup SIGTERM SIGINT

python3 /app/sync_sqlite.py restore

Xvfb :99 -screen 0 1280x720x16 -ac &
sleep 1

fluxbox &

chromium \
    --no-sandbox \
    --disable-dev-shm-usage \
    --disable-gpu \
    --disable-software-rasterizer \
    --no-first-run \
    --no-default-browser-check \
    --user-data-dir="$PROFILE_DIR" \
    --window-size=1280,720 \
    --start-maximized \
    "https://www.google.com" &

mkdir -p ~/.vnc
x11vnc -storepasswd "$VNC_PASSWORD" ~/.vnc/passwd
x11vnc -display :99 -rfbauth ~/.vnc/passwd -listen localhost -forever -shared -bg

python3 /app/sync_sqlite.py daemon &

exec websockify --web=/usr/share/novnc/ "$PORT" localhost:5900