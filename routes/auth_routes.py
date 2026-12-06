"""登录、注册、退出。"""
from __future__ import annotations

from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for

from services.account_service import AuthError, BusinessError, authenticate, register_user
from utils import safe_next_url

bp = Blueprint("auth", __name__)


@bp.route("/login", methods=["GET", "POST"])
def login():
    next_url = request.values.get("next", "")
    if session.get("user_id"):
        return redirect(url_for("admin.orders" if session.get("role") == "admin" else "public.menu"))
    if request.method == "POST":
        role = request.form.get("role", "user")
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        try:
            actor = authenticate(current_app.extensions["db"], role, username, password)
            session.clear()
            session["user_id"] = actor["id"]
            session["role"] = actor["role"]
            session["username"] = actor["username"]
            session["display_name"] = actor["name"]
            session.permanent = True
            flash(f"欢迎回来，{actor['name']}", "success")
            fallback = url_for("admin.orders" if role == "admin" else "public.menu")
            return redirect(safe_next_url(next_url, fallback))
        except AuthError as exc:
            flash(str(exc), "error")
            return render_template(
                "auth/login.html",
                role=role,
                username=username,
                next_url=next_url,
                active_page="login",
            ), 400
    return render_template(
        "auth/login.html",
        role=request.args.get("role", "user"),
        username="",
        next_url=next_url,
        active_page="login",
    )


@bp.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("public.menu"))
    form = {}
    if request.method == "POST":
        form = request.form.to_dict()
        try:
            user = register_user(current_app.extensions["db"], form)
            session.clear()
            session["user_id"] = user["id"]
            session["role"] = "user"
            session["username"] = user["username"]
            session["display_name"] = user["name"]
            session.permanent = True
            flash("注册成功，欢迎加入食光里！", "success")
            return redirect(url_for("public.menu"))
        except BusinessError as exc:
            flash(str(exc), "error")
            return render_template("auth/register.html", form=form, active_page="register"), 400
    return render_template("auth/register.html", form=form, active_page="register")


@bp.post("/logout")
def logout():
    session.clear()
    flash("已安全退出，期待下次再见", "info")
    return redirect(url_for("public.index"))
