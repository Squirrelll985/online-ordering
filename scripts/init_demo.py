"""Populate a new local teaching directory without overwriting existing records."""
from datetime import datetime
from getpass import getpass
import json
import os
from pathlib import Path
from werkzeug.security import generate_password_hash

root = Path(__file__).resolve().parents[1]
destination = root / "data"
seeds = root / "data_seed"
if any(destination.glob("*.json")):
    raise SystemExit("教学数据已存在。请选用新的练习目录。")
password = os.environ.get("DEMO_ADMIN_PASSWORD") or getpass("设置本地教学管理员密码（至少 12 位）：")
if len(password) < 12:
    raise SystemExit("请设置至少 12 位的密码。")
destination.mkdir(exist_ok=True)
stamp = datetime.now().isoformat(timespec="seconds")
admin = {"id": 1, "username": "course_admin", "password_hash": generate_password_hash(password),
         "name": "教学管理员", "phone": "", "created_at": stamp, "updated_at": stamp}
for table in ("categories", "dishes", "users", "orders", "admins"):
    records = [admin] if table == "admins" else json.loads((seeds / f"{table}.json").read_text("utf-8"))
    (destination / f"{table}.json").write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
print("教学管理员账号为 course_admin。")
