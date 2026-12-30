"""مراقبة توقف متجر الخريصي: فحص healthz وتنبيه تيليجرام مرة واحدة.

- 3 محاولات قبل اعتبار المتجر واقع (تجنب إنذار كاذب من هزة شبكة).
- تنبيه واحد عند الوقوع وواحد عند الرجوع، من غير سبام (حالة محفوظة في ملف).
- التنبيه يروح لحساب الأدمن المربوط لو موجود، وإلا لقناة الإشعارات.
"""
import json
import os
import sqlite3
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
HEALTH_URL = os.environ.get("HEALTH_URL", "http://127.0.0.1:8100/healthz")
DB_PATH = Path(os.environ.get("DB_PATH", BASE / "store.db"))
STATE_PATH = Path(os.environ.get("MONITOR_STATE", BASE / ".monitor_state.json"))


def load_env_file():
    env = BASE / ".env"
    if env.is_file():
        for line in env.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def healthy():
    for attempt in range(3):
        try:
            with urllib.request.urlopen(HEALTH_URL, timeout=8) as r:
                if r.status == 200 and json.loads(r.read() or b"{}").get("ok"):
                    return True
        except Exception:
            pass
        if attempt < 2:
            time.sleep(2)
    return False


def alert_chat_id():
    try:
        conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True, timeout=5)
        try:
            row = conn.execute("SELECT telegram_user_id FROM telegram_admin WHERE id=1").fetchone()
            if row:
                return row[0]
        finally:
            conn.close()
    except Exception:
        pass
    return os.environ.get("TELEGRAM_CHAT_ID", "")


def send_alert(text):
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    chat_id = alert_chat_id()
    if not token or not chat_id:
        print("monitor: no telegram target configured", flush=True)
        return
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=json.dumps({"chat_id": chat_id, "text": text}).encode(),
        headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            r.read()
    except Exception as e:
        print(f"monitor alert failed: {type(e).__name__}", flush=True)


def main():
    load_env_file()
    try:
        state = json.loads(STATE_PATH.read_text())
    except Exception:
        state = {"down": False, "since": ""}
    ok = healthy()
    now = datetime.now(timezone.utc).isoformat()
    if not ok and not state.get("down"):
        send_alert("🔴 تنبيه: متجر الخريصي مش بيرد على فحص الصحة دلوقتي.\n"
                   "http://127.0.0.1:8010")
        state = {"down": True, "since": now}
    elif ok and state.get("down"):
        send_alert("🟢 المتجر رجع يشتغل وبيرد على فحص الصحة ✓\n"
                   "http://127.0.0.1:8010")
        state = {"down": False, "since": ""}
    STATE_PATH.write_text(json.dumps(state))
    print(f"monitor: healthy={ok} down={state['down']}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
