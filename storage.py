"""JSON 文件持久化层。

设计要点：
1. 所有业务数据从 data/*.json 读取，程序内不写死任何账号、菜品或订单；
2. 写入采用“临时文件 + fsync + os.replace”，避免进程中断造成半截 JSON；
3. 写入前保留一份 .bak 备份，读取失败时给出可定位的异常信息；
4. 通过可重入锁串行化同一进程内的并发写操作。
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterator


class DataError(RuntimeError):
    """业务数据文件缺失、损坏或结构不符合预期。"""


class JsonFile:
    """单个 JSON 文件仓库。"""

    def __init__(self, path: Path, expected_type: type):
        self.path = Path(path)
        self.expected_type = expected_type

    def read(self) -> Any:
        if not self.path.exists():
            raise DataError(f"数据文件不存在：{self.path}")
        try:
            with self.path.open("r", encoding="utf-8-sig") as fh:
                data = json.load(fh)
        except json.JSONDecodeError as exc:
            raise DataError(f"数据文件格式错误：{self.path}（{exc}）") from exc
        except OSError as exc:
            raise DataError(f"无法读取数据文件：{self.path}（{exc}）") from exc
        if not isinstance(data, self.expected_type):
            raise DataError(
                f"数据文件结构错误：{self.path} 应为 {self.expected_type.__name__}"
            )
        return data

    def write(self, data: Any) -> None:
        if not isinstance(data, self.expected_type):
            raise DataError("待写入数据的数据结构与预期不符")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists():
            try:
                shutil.copy2(self.path, self.path.with_suffix(self.path.suffix + ".bak"))
            except OSError:
                pass
        fd, temp_name = tempfile.mkstemp(
            prefix=self.path.stem + ".", suffix=".tmp", dir=str(self.path.parent)
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
                json.dump(data, fh, ensure_ascii=False, indent=2)
                fh.write("\n")
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(temp_name, self.path)
        except Exception:
            try:
                os.unlink(temp_name)
            except OSError:
                pass
            raise

    def update(self, mutator: Callable[[Any], Any]) -> Any:
        """读出数据，交给 mutator 原地修改，再落盘。"""
        data = self.read()
        result = mutator(data)
        self.write(data)
        return result


class Database:
    """聚合四个业务数据文件，并暴露统一锁。"""

    def __init__(self, data_dir: Path | str):
        self.data_dir = Path(data_dir)
        self.lock = threading.RLock()
        self.admins = JsonFile(self.data_dir / "admins.json", list)
        self.users = JsonFile(self.data_dir / "users.json", list)
        self.dishes = JsonFile(self.data_dir / "dishes.json", list)
        self.orders = JsonFile(self.data_dir / "orders.json", list)
        self.categories = JsonFile(self.data_dir / "categories.json", list)

    @contextmanager
    def transaction(self) -> Iterator[None]:
        """跨文件操作时使用同一把锁，保证读取与写入不被并发打断。"""
        with self.lock:
            yield

    def check(self) -> None:
        """启动自检：确认五个数据文件均可读且结构正确。"""
        for store in (
            self.admins,
            self.users,
            self.dishes,
            self.orders,
            self.categories,
        ):
            store.read()
