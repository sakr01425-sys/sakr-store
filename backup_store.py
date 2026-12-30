"""نسخ احتياطي يومي لقاعدة متجر الخريصي على نفس السيرفر.

- نسخ آمن بـSQLite backup API (مش نسخ ملف وهو شغال).
- فحص سلامة النسخة قبل اعتمادها.
- احتفاظ 14 يوم، وحذف الأقدم.
- القاعدة فيها بيانات عملاء: النسخ بتفضل على السيرفر ومش بتتبعت لأي مكان.
"""
import os
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get("DB_PATH", BASE / "store.db"))
BACKUP_DIR = Path(os.environ.get("BACKUP_DIR", BASE / "backups"))
KEEP_DAYS = int(os.environ.get("BACKUP_KEEP_DAYS", "14"))


def main():
    if not DB_PATH.is_file():
        print(f"backup: database not found: {DB_PATH}", flush=True)
        return 1
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    dest = BACKUP_DIR / f"store-{stamp}.db"
    src = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True, timeout=30)
    try:
        dst = sqlite3.connect(dest)
        try:
            src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()
    check = sqlite3.connect(f"file:{dest}?mode=ro", uri=True)
    try:
        result = check.execute("PRAGMA integrity_check").fetchone()[0]
        counts = {t: check.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                  for t in ("products", "orders", "users")}
    finally:
        check.close()
    if result != "ok":
        dest.unlink(missing_ok=True)
        print(f"backup FAILED integrity_check={result}", flush=True)
        return 1
    dest.chmod(0o600)
    for suffix in ("-wal", "-shm"):  # ملفات WAL مؤقتة من النسخ، مش جزء من النسخة
        Path(str(dest) + suffix).unlink(missing_ok=True)
    cutoff = datetime.now(timezone.utc) - timedelta(days=KEEP_DAYS)
    removed = 0
    for f in BACKUP_DIR.glob("store-*.db"):
        if datetime.fromtimestamp(f.stat().st_mtime, timezone.utc) < cutoff:
            f.unlink()
            removed += 1
    print(f"backup ok: {dest.name} integrity=ok counts={counts} pruned={removed}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
