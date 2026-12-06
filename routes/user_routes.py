"""普通用户：购物车、下单、订单与个人资料。"""
from __future__ import annotations

from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from security import current_actor, user_required
from services.account_service import BusinessError, get_user, update_profile
from services.dish_service import get_dish
from services.order_service import (
    build_cart,
    calc_totals,
    cancel_order,
    create_order,
    delete_order,
    get_user_order,
    list_user_orders,
)
from utils import paginate, parse_quantity, safe_next_url

bp = Blueprint("user", __name__)


def _cart() -> dict[str, int]:
    cart = session.get("cart")
    if not isinstance(cart, dict):
        cart = {}
        session["cart"] = cart
    return cart


@bp.get("/cart")
@user_required
def cart():
    db = current_app.extensions["db"]
    items, warnings = build_cart(db, _cart())
    if warnings:
        valid_ids = {item["dish_id"] for item in items}
        cleaned = {key: value for key, value in _cart().items() if key in valid_ids}
        session["cart"] = cleaned
        for warning in warnings:
            flash(warning, "warning")
    totals = calc_totals(items, request.args.get("delivery_type", "delivery"))
    return render_template("user/cart.html", items=items, totals=totals, active_page="cart")


@bp.post("/cart/add/<dish_id>")
@user_required
def cart_add(dish_id: str):
    db = current_app.extensions["db"]
    dish = get_dish(db, dish_id)
    if not dish or dish.get("status") != "on_sale":
        flash("该菜品已下架，无法加入购物车", "error")
        return redirect(url_for("public.menu"))
    qty = parse_quantity(request.form.get("qty", 1))
    cart_data = _cart()
    cart_data[dish_id] = min(20, int(cart_data.get(dish_id, 0)) + qty)
    session["cart"] = cart_data
    flash(f"已将「{dish['name']}」加入购物车", "success")
    next_url = safe_next_url(request.form.get("next"), url_for("public.menu"))
    return redirect(next_url)


@bp.post("/cart/update")
@user_required
def cart_update():
    cart_data = _cart()
    for key, value in request.form.items():
        if not key.startswith("qty_"):
            continue
        dish_id = key[4:]
        try:
            qty = int(str(value).strip())
        except ValueError:
            continue
        if qty <= 0:
            cart_data.pop(dish_id, None)
        else:
            cart_data[dish_id] = min(20, qty)
    session["cart"] = cart_data
    flash("购物车数量已更新", "success")
    return redirect(url_for("user.cart"))


@bp.post("/cart/remove/<dish_id>")
@user_required
def cart_remove(dish_id: str):
    cart_data = _cart()
    cart_data.pop(dish_id, None)
    session["cart"] = cart_data
    flash("已从购物车移除该菜品", "info")
    return redirect(url_for("user.cart"))


@bp.post("/cart/clear")
@user_required
def cart_clear():
    session["cart"] = {}
    flash("购物车已清空", "info")
    return redirect(url_for("user.cart"))


@bp.route("/checkout", methods=["GET", "POST"])
@user_required
def checkout():
    db = current_app.extensions["db"]
    items, warnings = build_cart(db, _cart())
    if warnings and request.method == "GET":
        for warning in warnings:
            flash(warning, "warning")
    if not items:
        flash("购物车还是空的，先去挑选喜欢的菜品吧", "warning")
        return redirect(url_for("public.menu"))
    user = get_user(db, session["user_id"]) or {}
    if request.method == "POST":
        try:
            order = create_order(db, session["user_id"], _cart(), request.form.to_dict())
            session["cart"] = {}
            flash(f"下单成功，订单号 {order['order_no']}", "success")
            return redirect(url_for("user.order_detail", order_id=order["id"]))
        except BusinessError as exc:
            flash(str(exc), "error")
    delivery_type = request.values.get("delivery_type", "delivery")
    totals = calc_totals(items, delivery_type)
    form = request.form.to_dict() if request.method == "POST" else {}
    return render_template(
        "user/checkout.html",
        items=items,
        totals=totals,
        user=user,
        form=form,
        delivery_type=delivery_type,
        active_page="cart",
    )


@bp.get("/orders")
@user_required
def orders():
    db = current_app.extensions["db"]
    all_orders = list_user_orders(db, session["user_id"])
    page_data = paginate(all_orders, request.args.get("page", 1), 5)
    return render_template(
        "user/orders.html",
        orders=page_data,
        active_page="orders",
    )


@bp.get("/orders/<order_id>")
@user_required
def order_detail(order_id: str):
    db = current_app.extensions["db"]
    try:
        order = get_user_order(db, session["user_id"], order_id)
    except BusinessError as exc:
        flash(str(exc), "error")
        return redirect(url_for("user.orders"))
    return render_template("user/order_detail.html", order=order, active_page="orders")


@bp.post("/orders/<order_id>/cancel")
@user_required
def order_cancel(order_id: str):
    db = current_app.extensions["db"]
    try:
        cancel_order(db, order_id, current_actor())
        flash("订单已取消", "success")
    except BusinessError as exc:
        flash(str(exc), "error")
    return redirect(url_for("user.order_detail", order_id=order_id))


@bp.post("/orders/<order_id>/delete")
@user_required
def order_delete(order_id: str):
    db = current_app.extensions["db"]
    try:
        delete_order(db, order_id, current_actor())
        flash("订单记录已删除", "success")
        return redirect(url_for("user.orders"))
    except BusinessError as exc:
        flash(str(exc), "error")
        return redirect(url_for("user.order_detail", order_id=order_id))


@bp.route("/profile", methods=["GET", "POST"])
@user_required
def profile():
    db = current_app.extensions["db"]
    user = get_user(db, session["user_id"])
    if not user:
        session.clear()
        flash("账号信息不存在，请重新登录", "error")
        return redirect(url_for("auth.login"))
    if request.method == "POST":
        try:
            updated = update_profile(db, session["user_id"], request.form.to_dict())
            session["display_name"] = updated["name"]
            flash("个人信息已保存", "success")
            return redirect(url_for("user.profile"))
        except BusinessError as exc:
            flash(str(exc), "error")
    return render_template("user/profile.html", user=user, active_page="profile")
