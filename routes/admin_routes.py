"""管理员后台：用户、菜品、订单与管理员账号维护。"""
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

from constants import ORDER_STATUSES
from security import admin_required
from services.account_service import (
    BusinessError,
    create_admin,
    delete_admin,
    delete_user,
    get_admin,
    list_admins,
    list_users,
    update_admin,
)
from services.dish_service import (
    create_dish,
    delete_dish,
    get_categories,
    get_dish,
    list_dishes,
    toggle_dish,
    update_dish,
)
from services.order_service import (
    delete_order,
    get_order,
    list_all_orders,
    set_order_status,
)
from utils import paginate

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.before_request
@admin_required
def require_admin():
    return None


@bp.get("/")
def index():
    return redirect(url_for("admin.orders"))


# 用户管理 -----------------------------------------------------------------


@bp.get("/users")
def users():
    db = current_app.extensions["db"]
    keyword = request.args.get("q", "").strip()
    records = list_users(db, keyword=keyword)
    page_data = paginate(records, request.args.get("page", 1), 8)
    return render_template(
        "admin/users.html",
        users=page_data,
        keyword=keyword,
        active_page="admin_users",
    )


@bp.post("/users/<user_id>/delete")
def user_delete(user_id: str):
    db = current_app.extensions["db"]
    try:
        removed = delete_user(db, user_id)
        flash(f"用户及其 {removed} 条历史订单已删除", "success")
    except BusinessError as exc:
        flash(str(exc), "error")
    return redirect(url_for("admin.users"))


# 菜品管理 -----------------------------------------------------------------


@bp.get("/dishes")
def dishes():
    db = current_app.extensions["db"]
    category = request.args.get("category", "")
    keyword = request.args.get("q", "").strip()
    records = list_dishes(db, category=category, keyword=keyword, sort="sales")
    page_data = paginate(records, request.args.get("page", 1), 8)
    return render_template(
        "admin/dishes.html",
        dishes=page_data,
        categories=get_categories(db),
        category=category,
        keyword=keyword,
        active_page="admin_dishes",
    )


@bp.route("/dishes/new", methods=["GET", "POST"])
def dish_new():
    db = current_app.extensions["db"]
    categories = get_categories(db)
    form = {"status": "on_sale", "emoji": "🍽️"}
    if request.method == "POST":
        form = request.form.to_dict()
        try:
            create_dish(db, form)
            flash("菜品已新增", "success")
            return redirect(url_for("admin.dishes"))
        except (BusinessError, ValueError) as exc:
            flash(str(exc), "error")
    return render_template("admin/dish_form.html", form=form, categories=categories, mode="new", active_page="admin_dishes")


@bp.route("/dishes/<dish_id>/edit", methods=["GET", "POST"])
def dish_edit(dish_id: str):
    db = current_app.extensions["db"]
    dish = get_dish(db, dish_id)
    if not dish:
        flash("菜品不存在", "error")
        return redirect(url_for("admin.dishes"))
    categories = get_categories(db)
    form = dict(dish)
    if request.method == "POST":
        form = request.form.to_dict()
        try:
            update_dish(db, dish_id, form)
            flash("菜品信息已更新", "success")
            return redirect(url_for("admin.dishes"))
        except (BusinessError, ValueError) as exc:
            flash(str(exc), "error")
    return render_template(
        "admin/dish_form.html", form=form, categories=categories, mode="edit", dish=dish, active_page="admin_dishes"
    )


@bp.post("/dishes/<dish_id>/toggle")
def dish_toggle(dish_id: str):
    db = current_app.extensions["db"]
    try:
        new_status = toggle_dish(db, dish_id)
        flash("菜品已上架" if new_status == "on_sale" else "菜品已下架", "success")
    except BusinessError as exc:
        flash(str(exc), "error")
    return redirect(url_for("admin.dishes"))


@bp.post("/dishes/<dish_id>/delete")
def dish_delete(dish_id: str):
    db = current_app.extensions["db"]
    try:
        delete_dish(db, dish_id)
        flash("菜品已删除", "success")
    except BusinessError as exc:
        flash(str(exc), "error")
    return redirect(url_for("admin.dishes"))


# 订单管理 -----------------------------------------------------------------


@bp.get("/orders")
def orders():
    db = current_app.extensions["db"]
    filters = {
        "keyword": request.args.get("q", "").strip(),
        "status": request.args.get("status", ""),
    }
    records = list_all_orders(db, **filters)
    page_data = paginate(records, request.args.get("page", 1), 8)
    return render_template(
        "admin/orders.html",
        orders=page_data,
        filters=filters,
        statuses=ORDER_STATUSES,
        active_page="admin_orders",
    )


@bp.get("/orders/<order_id>")
def order_detail(order_id: str):
    db = current_app.extensions["db"]
    order = get_order(db, order_id)
    if not order:
        flash("订单不存在", "error")
        return redirect(url_for("admin.orders"))
    return render_template(
        "admin/order_detail.html",
        order=order,
        statuses=ORDER_STATUSES,
        active_page="admin_orders",
    )


@bp.post("/orders/<order_id>/status")
def order_status(order_id: str):
    db = current_app.extensions["db"]
    new_status = request.form.get("status", "")
    try:
        set_order_status(db, order_id, new_status, request.form.get("note", ""))
        flash(f"订单状态已更新为「{ORDER_STATUSES.get(new_status, new_status)}」", "success")
    except BusinessError as exc:
        flash(str(exc), "error")
    return redirect(url_for("admin.order_detail", order_id=order_id))


@bp.post("/orders/<order_id>/delete")
def order_delete(order_id: str):
    db = current_app.extensions["db"]
    try:
        delete_order(db, order_id, {"role": "admin", "id": session.get("user_id")})
        flash("订单记录已删除", "success")
        return redirect(url_for("admin.orders"))
    except BusinessError as exc:
        flash(str(exc), "error")
        return redirect(url_for("admin.order_detail", order_id=order_id))


# 管理员账号 ---------------------------------------------------------------


@bp.get("/admins")
def admins():
    db = current_app.extensions["db"]
    return render_template(
        "admin/admins.html",
        admins=list_admins(db),
        active_page="admin_admins",
    )


@bp.route("/admins/new", methods=["GET", "POST"])
def admin_new():
    db = current_app.extensions["db"]
    form = {}
    if request.method == "POST":
        form = request.form.to_dict()
        try:
            create_admin(db, form)
            flash("管理员账号已新增", "success")
            return redirect(url_for("admin.admins"))
        except BusinessError as exc:
            flash(str(exc), "error")
    return render_template("admin/admin_form.html", form=form, mode="new", active_page="admin_admins")


@bp.route("/admins/<admin_id>/edit", methods=["GET", "POST"])
def admin_edit(admin_id: str):
    db = current_app.extensions["db"]
    admin = get_admin(db, admin_id)
    if not admin:
        flash("管理员不存在", "error")
        return redirect(url_for("admin.admins"))
    form = dict(admin)
    if request.method == "POST":
        form = request.form.to_dict()
        try:
            update_admin(db, admin_id, form)
            flash("管理员信息已更新", "success")
            return redirect(url_for("admin.admins"))
        except BusinessError as exc:
            flash(str(exc), "error")
    return render_template("admin/admin_form.html", form=form, mode="edit", admin=admin, active_page="admin_admins")


@bp.post("/admins/<admin_id>/delete")
def admin_delete(admin_id: str):
    db = current_app.extensions["db"]
    try:
        delete_admin(db, admin_id, session.get("user_id", ""))
        flash("管理员账号已删除", "success")
    except BusinessError as exc:
        flash(str(exc), "error")
    return redirect(url_for("admin.admins"))
