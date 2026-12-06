"""前台公开页面。"""
from __future__ import annotations

from flask import Blueprint, current_app, render_template, request

from services.dish_service import get_categories, get_featured, list_dishes

bp = Blueprint("public", __name__)


@bp.get("/")
def index():
    db = current_app.extensions["db"]
    categories = get_categories(db)
    featured = get_featured(db, 4)
    all_dishes = [d for d in db.dishes.read() if d.get("status") == "on_sale"]
    orders = db.orders.read()
    stats = {
        "dishes": len(all_dishes),
        "orders": len([o for o in orders if o.get("status") != "cancelled"]),
        "categories": len(categories),
    }
    return render_template(
        "index.html",
        categories=categories,
        featured=featured,
        stats=stats,
        active_page="home",
    )


@bp.get("/menu")
def menu():
    db = current_app.extensions["db"]
    categories = get_categories(db)
    category = request.args.get("category", "").strip()
    keyword = request.args.get("q", "").strip()
    sort = request.args.get("sort", "default")
    dishes = list_dishes(db, category=category, keyword=keyword, status="on_sale", sort=sort)
    return render_template(
        "menu.html",
        categories=categories,
        dishes=dishes,
        category=category,
        keyword=keyword,
        sort=sort,
        active_page="menu",
    )
