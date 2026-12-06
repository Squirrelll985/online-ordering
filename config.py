"""应用配置。

业务数据统一存放在 data/ 目录下的 JSON 文件中，程序启动时不写入任何
硬编码的业务记录；测试时可通过 ORDERING_DATA_DIR 指向临时数据目录。
"""
from __future__ import annotations

import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DATA_DIR = BASE_DIR / "data"
INSTANCE_DIR = BASE_DIR / "instance"


class Config:
    """Flask 基础配置。"""

    SECRET_KEY = os.environ.get("ORDERING_SECRET_KEY", "")
    DATA_DIR = Path(os.environ.get("ORDERING_DATA_DIR", DEFAULT_DATA_DIR))
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024
    JSON_AS_ASCII = False
    PER_PAGE = 8
    ADMIN_PER_PAGE = 10
    CSRF_ENABLED = True
    TESTING = False


def load_or_create_secret(instance_dir: Path = INSTANCE_DIR) -> str:
    """从实例目录读取密钥；不存在时生成并持久化，避免重启后会话失效。"""
    env_secret = os.environ.get("ORDERING_SECRET_KEY")
    if env_secret:
        return env_secret
    instance_dir.mkdir(parents=True, exist_ok=True)
    secret_file = instance_dir / "secret_key"
    if secret_file.exists():
        value = secret_file.read_text(encoding="utf-8").strip()
        if value:
            return value
    import secrets

    value = secrets.token_hex(32)
    secret_file.write_text(value, encoding="utf-8")
    try:
        os.chmod(secret_file, 0o600)
    except OSError:
        pass
    return value
