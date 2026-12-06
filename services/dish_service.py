"""菜品与分类服务。"""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from services.account_service import BusinessError
from storage import Database
from utils import clean_text, money_float, next_numeric_id, now_text, parse_money


def get_categories(db: Database) -> list[dict]:
    return sorted(db.categories.read(), key=lambda c: c.get("sort", 99))


def category_map(db: Database) -> dict[str, dict]:
    return {c["id"]: c for c in get_categories(db)}


def list_dishes(
    db: Database,
    category: str = "",
    keyword: str = "",
    status: str = "",
    sort: str = "default",
) -> list[dict]:
    dishes = db.dishes.read()
    category_order = {c["id"]: int(c.get("sort", 99)) for c in get_categories(db)}
    if category:
        dishes = [d for d in dishes if d.get("category") == category]
    keyword = keyword.strip().lower()
    if keyword:
        dishes = [
            d for d in dishes
            if keyword in str(d.get("name", "")).lower()
            or keyword in str(d.get("description", "")).lower()
        ]
    if status in {"on_sale", "off_sale"}:
        dishes = [d for d in dishes if d.get("status") == status]
    if sort == "price_asc":
        dishes.sort(key=lambda d: float(d.get("price", 0)))
    elif sort == "price_desc":
        dishes.sort(key=lambda d: float(d.get("price", 0)), reverse=True)
    elif sort == "sales":
        dishes.sort(key=lambda d: int(d.get("sales", 0)), reverse=True)
    else:
        dishes.sort(
            key=lambda d: (
                category_order.get(str(d.get("category", "")), 99),
                -int(d.get("sales", 0)),
            )
        )
    return dishes


def get_dish(db: Database, dish_id: str) -> dict | None:
    return next((d for d in db.dishes.read() if d.get("id") == dish_id), None)


def get_featured(db: Database, limit: int = 4) -> list[dict]:
    dishes = [d for d in db.dishes.read() if d.get("status") == "on_sale"]
    dishes.sort(key=lambda d: int(d.get("sales", 0)), reverse=True)
    return dishes[:limit]


def _validate_dish_form(db: Database, form: dict[str, Any]) -> dict:
    name = clean_text(form.get("name"), 30, "菜品名称")
    if not name:
        raise BusinessError("请填写菜品名称")
    category = str(form.get("category", "")).strip()
    if category not in category_map(db):
        raise BusinessError("请选择有效的菜品分类")
    price = parse_money(form.get("price"), "价格")
    if price <= Decimal("0"):
        raise BusinessError("菜品价格必须大于 0")
    description = clean_text(form.get("description"), 100, "菜品简介")
    emoji = clean_text(form.get("emoji"), 4, "菜品图标") or "🍽️"
    badge = clean_text(form.get("badge"), 6, "角标")
    status = str(form.get("status", "on_sale"))
    if status not in {"on_sale", "off_sale"}:
        raise BusinessError("菜品状态不合法")
    return {
        "name": name,
        "category": category,
        "price": money_float(price),
        "description": description,
        "emoji": emoji,
        "badge": badge,
        "status": status,
    }


def create_dish(db: Database, form: dict[str, Any]) -> dict:
    payload = _validate_dish_form(db, form)
    with db.lock:
        dishes = db.dishes.read()
        record = {
            "id": next_numeric_id(dishes, "id", "D"),
            **payload,
            "sales": 0,
            "created_at": now_text(),
            "updated_at": now_text(),
        }
        dishes.append(record)
        db.dishes.write(dishes)
    return record


def update_dish(db: Database, dish_id: str, form: dict[str, Any]) -> None:
    payload = _validate_dish_form(db, form)
    with db.lock:
        dishes = db.dishes.read()
        dish = next((d for d in dishes if d.get("id") == dish_id), None)
        if not dish:
            raise BusinessError("菜品不存在")
        dish.update(payload)
        dish["updated_at"] = now_text()
        db.dishes.write(dishes)


def toggle_dish(db: Database, dish_id: str) -> str:
    with db.lock:
        dishes = db.dishes.read()
        dish = next((d for d in dishes if d.get("id") == dish_id), None)
        if not dish:
            raise BusinessError("菜品不存在")
        dish["status"] = "off_sale" if dish.get("status") == "on_sale" else "on_sale"
        dish["updated_at"] = now_text()
        db.dishes.write(dishes)
        return dish["status"]


def delete_dish(db: Database, dish_id: str) -> None:
    """若菜品存在于进行中的订单，禁止删除，保证订单可追溯。"""
    with db.lock:
        dishes = db.dishes.read()
        dish = next((d for d in dishes if d.get("id") == dish_id), None)
        if not dish:
            raise BusinessError("菜品不存在")
        for order in db.orders.read():
            if order.get("status") not in {"pending", "preparing"}:
                continue
            if any(item.get("dish_id") == dish_id for item in order.get("items", [])):
                raise BusinessError("该菜品存在进行中的订单，暂不能删除，可先下架")
        db.dishes.write([d for d in dishes if d.get("id") != dish_id])


def adjust_sales(db: Database, quantities: dict[str, int], delta: int) -> None:
    """订单创建/取消时同步菜品销量；调用方需持有 db.lock。"""
    dishes = db.dishes.read()
    changed = False
    for dish in dishes:
        qty = int(quantities.get(dish.get("id"), 0))
        if qty:
            dish["sales"] = max(0, int(dish.get("sales", 0)) + delta * qty)
            changed = True
    if changed:
        db.dishes.write(dishes)
