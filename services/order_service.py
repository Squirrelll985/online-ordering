"""订单服务：购物车、下单、查询、状态流转与删除。"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from constants import (
    DELIVERY_FEE,
    DELIVERY_TYPES,
    DISCOUNT_AMOUNT,
    DISCOUNT_THRESHOLD,
    MAX_QTY_PER_DISH,
    PICKUP_FEE,
    ORDER_STATUSES,
    STATUS_FLOW,
)
from services.account_service import BusinessError
from services.dish_service import adjust_sales
from storage import Database
from utils import (
    clean_text,
    is_phone,
    money,
    money_float,
    now_text,
    parse_quantity,
)


def build_cart(db: Database, cart: dict[str, int]) -> tuple[list[dict], list[str]]:
    """把 session 中的 {dish_id: qty} 还原成带价格的明细。"""
    dishes = {d["id"]: d for d in db.dishes.read()}
    category_order = {c["id"]: int(c.get("sort", 99)) for c in db.categories.read()}
    items: list[dict] = []
    warnings: list[str] = []
    for dish_id, raw_qty in list(cart.items()):
        dish = dishes.get(str(dish_id))
        if not dish or dish.get("status") != "on_sale":
            warnings.append(f"菜品 {dish_id} 已下架，已从购物车移除")
            continue
        qty = max(1, min(int(raw_qty), MAX_QTY_PER_DISH))
        subtotal = money(dish.get("price", 0)) * qty
        items.append(
            {
                "dish_id": dish["id"],
                "name": dish["name"],
                "category": dish.get("category", ""),
                "emoji": dish.get("emoji", "🍽️"),
                "price": money_float(dish.get("price", 0)),
                "qty": qty,
                "subtotal": money_float(subtotal),
            }
        )
    items.sort(key=lambda item: (category_order.get(item["category"], 99), -item["qty"], item["name"]))
    return items, warnings


def calc_totals(items: list[dict], delivery_type: str = "delivery") -> dict:
    subtotal = sum((money(item["price"]) * int(item["qty"]) for item in items), Decimal("0.00"))
    discount = (
        Decimal(str(DISCOUNT_AMOUNT))
        if subtotal >= Decimal(str(DISCOUNT_THRESHOLD))
        else Decimal("0.00")
    )
    if delivery_type not in DELIVERY_TYPES:
        delivery_type = "delivery"
    if delivery_type == "pickup":
        fee = Decimal(str(PICKUP_FEE))
    elif subtotal >= Decimal("58.00"):
        fee = Decimal("0.00")
    else:
        fee = Decimal(str(DELIVERY_FEE))
    total = max(Decimal("0.00"), subtotal - discount + fee)
    return {
        "subtotal": money_float(subtotal),
        "discount": money_float(discount),
        "delivery_fee": money_float(fee),
        "total": money_float(total),
        "free_delivery_gap": money_float(max(Decimal("0.00"), Decimal("58.00") - subtotal)),
        "discount_gap": money_float(max(Decimal("0.00"), DISCOUNT_THRESHOLD - float(subtotal))),
        "delivery_type": delivery_type,
    }


def _make_order_no(orders: list[dict]) -> str:
    prefix = "ORD" + datetime.now().strftime("%Y%m%d")
    max_no = 0
    for order in orders:
        value = str(order.get("order_no", ""))
        if value.startswith(prefix) and value[len(prefix) :].isdigit():
            max_no = max(max_no, int(value[len(prefix) :]))
    return f"{prefix}{max_no + 1:04d}"


def create_order(db: Database, user_id: str, cart: dict[str, int], form: dict[str, Any]) -> dict:
    with db.lock:
        user = next((u for u in db.users.read() if u.get("id") == user_id), None)
        if not user:
            raise BusinessError("登录状态已失效，请重新登录")
        if user.get("status", "active") != "active":
            raise BusinessError("账号已被停用，无法下单")
        items, warnings = build_cart(db, cart)
        if not items:
            raise BusinessError(warnings[0] if warnings else "购物车为空，请先选择菜品")
        if warnings:
            raise BusinessError("部分菜品已下架，请返回购物车确认")

        delivery_type = str(form.get("delivery_type", "delivery"))
        if delivery_type not in DELIVERY_TYPES:
            raise BusinessError("请选择配送方式")
        phone = clean_text(form.get("phone"), 11, "联系电话") or str(user.get("phone", ""))
        if not is_phone(phone):
            raise BusinessError("请填写有效的 11 位联系电话")
        address = clean_text(form.get("address"), 80, "送餐地址")
        if delivery_type == "delivery" and not address:
            raise BusinessError("外卖配送需要填写送餐地址")
        if delivery_type == "pickup":
            address = "到店自取（食光里食堂店）"
        remark = clean_text(form.get("remark"), 100, "备注")

        totals = calc_totals(items, delivery_type)
        orders = db.orders.read()
        order_no = _make_order_no(orders)
        order = {
            "id": order_no.replace("ORD", "O"),
            "order_no": order_no,
            "user_id": user["id"],
            "username": user["username"],
            "user_name": user.get("name", user["username"]),
            "phone": phone,
            "delivery_type": delivery_type,
            "address": address,
            "remark": remark,
            "items": items,
            "item_count": sum(item["qty"] for item in items),
            "subtotal": totals["subtotal"],
            "discount": totals["discount"],
            "delivery_fee": totals["delivery_fee"],
            "total": totals["total"],
            "status": "pending",
            "status_note": "用户已提交订单，等待商家接单",
            "created_at": now_text(),
            "updated_at": now_text(),
            "completed_at": "",
        }
        orders.append(order)
        quantities = {item["dish_id"]: item["qty"] for item in items}
        # 先更新菜品销量，再写订单；两者都在同一把锁内完成。
        adjust_sales(db, quantities, 1)
        db.orders.write(orders)
        return order


def get_order(db: Database, order_id: str) -> dict | None:
    return next((o for o in db.orders.read() if o.get("id") == order_id or o.get("order_no") == order_id), None)


def get_user_order(db: Database, user_id: str, order_id: str) -> dict:
    order = get_order(db, order_id)
    if not order or order.get("user_id") != user_id:
        raise BusinessError("订单不存在或无权查看")
    return order


def filter_orders(
    orders: list[dict],
    keyword: str = "",
    status: str = "",
) -> list[dict]:
    keyword = keyword.strip().lower()
    if keyword:
        orders = [
            o for o in orders
            if keyword in str(o.get("order_no", "")).lower()
            or keyword in str(o.get("username", "")).lower()
            or keyword in str(o.get("user_name", "")).lower()
            or keyword in str(o.get("phone", ""))
            or any(keyword in str(i.get("name", "")).lower() for i in o.get("items", []))
        ]
    if status in ORDER_STATUSES:
        orders = [o for o in orders if o.get("status") == status]
    return sorted(orders, key=lambda o: str(o.get("created_at", "")), reverse=True)


def list_user_orders(db: Database, user_id: str) -> list[dict]:
    orders = [o for o in db.orders.read() if o.get("user_id") == user_id]
    return filter_orders(orders)


def list_all_orders(db: Database, **filters: str) -> list[dict]:
    return filter_orders(db.orders.read(), **filters)


def cancel_order(db: Database, order_id: str, actor: dict) -> dict:
    with db.lock:
        orders = db.orders.read()
        order = next((o for o in orders if o.get("id") == order_id), None)
        if not order:
            raise BusinessError("订单不存在")
        if actor.get("role") == "user":
            if order.get("user_id") != actor.get("id"):
                raise BusinessError("无权操作该订单")
            if order.get("status") != "pending":
                raise BusinessError("商家已接单，无法由用户取消，请联系商家")
        elif actor.get("role") != "admin":
            raise BusinessError("无权操作该订单")
        if order.get("status") not in {"pending", "preparing"}:
            raise BusinessError("当前订单状态不允许取消")
        order["status"] = "cancelled"
        order["status_note"] = "订单已取消"
        order["updated_at"] = now_text()
        quantities = {item["dish_id"]: item["qty"] for item in order.get("items", [])}
        adjust_sales(db, quantities, -1)
        db.orders.write(orders)
        return order


def set_order_status(db: Database, order_id: str, new_status: str, note: str = "") -> dict:
    if new_status not in ORDER_STATUSES:
        raise BusinessError("订单状态不合法")
    with db.lock:
        orders = db.orders.read()
        order = next((o for o in orders if o.get("id") == order_id), None)
        if not order:
            raise BusinessError("订单不存在")
        current = order.get("status")
        if new_status not in STATUS_FLOW.get(current, ()):
            raise BusinessError(f"订单不能从“{ORDER_STATUSES.get(current, current)}”变更为“{ORDER_STATUSES[new_status]}”")
        order["status"] = new_status
        order["status_note"] = clean_text(note, 80, "状态说明") or f"订单状态更新为{ORDER_STATUSES[new_status]}"
        order["updated_at"] = now_text()
        if new_status == "completed":
            order["completed_at"] = now_text()
        if new_status == "cancelled":
            quantities = {item["dish_id"]: item["qty"] for item in order.get("items", [])}
            adjust_sales(db, quantities, -1)
        db.orders.write(orders)
        return order


def delete_order(db: Database, order_id: str, actor: dict) -> None:
    with db.lock:
        orders = db.orders.read()
        order = next((o for o in orders if o.get("id") == order_id), None)
        if not order:
            raise BusinessError("订单不存在")
        if actor.get("role") == "user" and order.get("user_id") != actor.get("id"):
            raise BusinessError("无权删除该订单")
        if actor.get("role") not in {"admin", "user"}:
            raise BusinessError("无权删除该订单")
        if order.get("status") in {"pending", "preparing"}:
            raise BusinessError(
                "订单正在进行中，无法删除；待接单订单可先取消，制作中订单需完成后再删除记录"
            )
        db.orders.write([o for o in orders if o.get("id") != order_id])
