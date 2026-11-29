import base64
import io
import os
import shutil
import sqlite3
import sys
import tarfile
import time
from datetime import datetime, timezone

import libsql

TURSO_URL = os.environ["TURSO_DATABASE_URL"]
TURSO_TOKEN = os.environ["TURSO_AUTH_TOKEN"]
PROFILE_DIR = os.environ.get("PROFILE_DIR", "/tmp/chrome-profile")
SKIP_DIRS = {
    "Cache",
    "Code Cache",
    "GPUCache",
    "ShaderCache",
    "GrShaderCache",
    "Crashpad",
    "Service Worker",
    "OptimizationGuidePredictionModels",
}


def get_conn():
    conn = libsql.connect(database=TURSO_URL, auth_token=TURSO_TOKEN)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS profile_snapshots (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            saved_at TEXT NOT NULL,
            data_b64 TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS browsing_history (
            url TEXT PRIMARY KEY,
            title TEXT,
            visit_count INTEGER,
            last_visit_time INTEGER
        )
    """)
    conn.commit()
    return conn


def restore_profile():
    conn = get_conn()
    row = conn.execute("SELECT data_b64 FROM profile_snapshots WHERE id = 1").fetchone()

    os.makedirs(PROFILE_DIR, exist_ok=True)
    if not row:
        print("[turso] No existing profile found. Starting fresh.")
        return

    raw_bytes = base64.b64decode(row[0])
    with tarfile.open(fileobj=io.BytesIO(raw_bytes), mode="r:gz") as tar:
        tar.extractall(path=PROFILE_DIR)
    print(f"[turso] Restored Chromium profile ({len(raw_bytes) // 1024} KB).")


def tar_filter(tarinfo):
    parts = tarinfo.name.split("/")
    if any(part in SKIP_DIRS for part in parts):
        return None
    if tarinfo.name.endswith(("SingletonLock", "SingletonCookie", "SingletonSocket")):
        return None
    return tarinfo


def sync_history(conn):
    history_src = os.path.join(PROFILE_DIR, "Default", "History")
    if not os.path.exists(history_src):
        return

    tmp_copy = "/tmp/chrome_history_copy.db"
    try:
        shutil.copy2(history_src, tmp_copy)
        h_conn = sqlite3.connect(tmp_copy)
        rows = h_conn.execute(
            "SELECT url, title, visit_count, last_visit_time FROM urls ORDER BY last_visit_time DESC LIMIT 200"
        ).fetchall()
        h_conn.close()
        for row in rows:
            conn.execute(
                """
                INSERT INTO browsing_history (url, title, visit_count, last_visit_time)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(url) DO UPDATE SET
                    title = excluded.title,
                    visit_count = excluded.visit_count,
                    last_visit_time = excluded.last_visit_time
                """,
                row,
            )
    except Exception as e:
        print(f"[turso] History sync skipped: {e}")
    finally:
        if os.path.exists(tmp_copy):
            os.remove(tmp_copy)


def save_profile():
    if not os.path.exists(PROFILE_DIR):
        return

    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for item in os.listdir(PROFILE_DIR):
            full_path = os.path.join(PROFILE_DIR, item)
            tar.add(full_path, arcname=item, filter=tar_filter)

    encoded = base64.b64encode(buf.getvalue()).decode("ascii")
    now = datetime.now(timezone.utc).isoformat()

    conn = get_conn()
    conn.execute(
        "INSERT OR REPLACE INTO profile_snapshots (id, saved_at, data_b64) VALUES (1, ?, ?)",
        (now, encoded),
    )
    sync_history(conn)
    conn.commit()
    print(f"[turso] Saved profile snapshot ({len(buf.getvalue()) // 1024} KB) at {now}")


def run_daemon():
    interval = int(os.environ.get("SYNC_INTERVAL_SECONDS", "90"))
    while True:
        time.sleep(interval)
        try:
            save_profile()
        except Exception as e:
            print(f"[turso] Save error: {e}")


if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else "save"
    if action == "restore":
        restore_profile()
    elif action == "save":
        save_profile()
    elif action == "daemon":
        run_daemon()
