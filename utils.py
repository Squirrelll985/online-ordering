"""通用工具：时间、金额、分页、参数清洗。"""
from __future__ import annotations

import math
import re
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Iterable, Sequence

from constants import PHONE_RE
from errors import BusinessError


def now_text() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def today_text() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def parse_money(value: Any, field: str = "金额") -> Decimal:
    """把表单值转成两位小数金额，拒绝负数、科学计数法和非法字符。"""
    raw = str(value or "").strip()
    if not re.fullmatch(r"\d{1,4}(\.\d{1,2})?", raw):
        raise BusinessError(f"{field}应为 0.00～9999.99 之间的数字")
    amount = Decimal(raw).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if amount < 0 or amount > Decimal("9999.99"):
        raise BusinessError(f"{field}应在 0.00～9999.99 之间")
    return amount


def money(value: Any) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def money_float(value: Any) -> float:
    return float(money(value))


def format_money(value: Any) -> str:
    try:
        return f"{money(value):.2f}"
    except Exception:
        return "0.00"


def parse_quantity(value: Any, default: int = 1) -> int:
    try:
        qty = int(str(value).strip())
    except (TypeError, ValueError):
        return default
    return max(1, min(qty, 20))


def clean_text(value: Any, max_length: int = 200, field: str = "内容") -> str:
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    if len(text) > max_length:
        raise BusinessError(f"{field}不能超过 {max_length} 个字符")
    return text


def is_phone(value: str) -> bool:
    return bool(re.fullmatch(PHONE_RE, value or ""))


def paginate(items: Sequence[Any], page: int, per_page: int) -> dict:
    total = len(items)
    pages = max(1, math.ceil(total / per_page)) if per_page else 1
    page = max(1, min(int(page or 1), pages))
    start = (page - 1) * per_page
    return {
        "items": list(items[start : start + per_page]),
        "page": page,
        "pages": pages,
        "total": total,
        "per_page": per_page,
        "has_prev": page > 1,
        "has_next": page < pages,
    }


def next_numeric_id(items: Iterable[dict], field: str, prefix: str, width: int = 3) -> str:
    """按已有记录生成 PREFIX + 递增数字，例如 U004、D015。"""
    max_no = 0
    for item in items:
        value = str(item.get(field, ""))
        if value.startswith(prefix):
            tail = value[len(prefix) :]
            if tail.isdigit():
                max_no = max(max_no, int(tail))
    return f"{prefix}{max_no + 1:0{width}d}"


def safe_next_url(target: str | None, fallback: str) -> str:
    """仅允许站内相对路径，防止开放重定向。"""
    if not target:
        return fallback
    if not target.startswith("/") or target.startswith("//"):
        return fallback
    return target
