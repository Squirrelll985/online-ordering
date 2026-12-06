"""登录态与角色权限装饰器。"""
from __future__ import annotations

from functools import wraps
from urllib.parse import quote

from flask import flash, redirect, request, session, url_for


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("请先登录后再继续操作", "warning")
            next_url = quote(request.full_path.rstrip("?"), safe="/")
            return redirect(url_for("auth.login", next=next_url))
        return view(*args, **kwargs)

    return wrapped


def role_required(role: str):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if session.get("role") != role:
                flash("当前账号无权访问该页面", "error")
                target = "admin.orders" if session.get("role") == "admin" else "public.menu"
                return redirect(url_for(target))
            return view(*args, **kwargs)

        return wrapped

    return decorator


user_required = role_required("user")
admin_required = role_required("admin")


def current_actor() -> dict:
    return {
        "id": session.get("user_id", ""),
        "role": session.get("role", ""),
        "username": session.get("username", ""),
        "name": session.get("display_name", ""),
    }
