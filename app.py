"""食光里 · 网上订餐管理系统 应用入口。

运行：
    python app.py
默认地址：http://127.0.0.1:5000
"""
from __future__ import annotations

import hmac
import logging
import os
import secrets
from datetime import datetime, timedelta
from pathlib import Path

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for

from config import Config, load_or_create_secret
from constants import DELIVERY_TYPES, ORDER_STATUSES
from routes import admin_bp, auth_bp, public_bp, user_bp
from services.account_service import BusinessError
from services.dish_service import get_categories
from storage import Database, DataError
from utils import format_money


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=False)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)
    if not app.config.get("SECRET_KEY"):
        app.config["SECRET_KEY"] = load_or_create_secret()
    app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=7)
    app.config["SESSION_COOKIE_NAME"] = "shiguangli_session"

    db = Database(Path(app.config["DATA_DIR"]))
    with app.app_context():
        db.check()
    app.extensions["db"] = db

    app.register_blueprint(public_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(user_bp)
    app.register_blueprint(admin_bp)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    log_file = os.environ.get("ORDERING_LOG_FILE")
    if log_file:
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
        )
        app.logger.addHandler(file_handler)

    # ------------------------------------------------------------------ CSRF
    def get_csrf_token() -> str:
        token = session.get("_csrf_token")
        if not token:
            token = secrets.token_urlsafe(32)
            session["_csrf_token"] = token
        return token

    app.jinja_env.globals["csrf_token"] = get_csrf_token

    @app.before_request
    def protect_csrf():
        if request.method not in {"POST", "PUT", "PATCH", "DELETE"}:
            return None
        if not app.config.get("CSRF_ENABLED", True):
            return None
        expected = session.get("_csrf_token", "")
        supplied = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token", "")
        if not expected or not supplied or not hmac.compare_digest(expected, supplied):
            abort(400, description="页面校验已过期，请返回上一页刷新后重试。")
        return None

    # ------------------------------------------------------------- 模板工具
    @app.context_processor
    def inject_globals():
        cart = session.get("cart") if isinstance(session.get("cart"), dict) else {}
        categories = get_categories(db)
        return {
            "categories": categories,
            "category_map": {c["id"]: c for c in categories},
            "cart_count": sum(int(v) for v in cart.values()) if cart else 0,
            "current_user": {
                "id": session.get("user_id", ""),
                "role": session.get("role", ""),
                "username": session.get("username", ""),
                "name": session.get("display_name", ""),
            },
            "ORDER_STATUSES": ORDER_STATUSES,
            "DELIVERY_TYPES": DELIVERY_TYPES,
            "current_year": datetime.now().year,
        }

    @app.template_filter("money")
    def money_filter(value):
        return format_money(value)

    @app.template_filter("dt")
    def datetime_filter(value, length: int = 16):
        text = str(value or "")
        return text[:length]

    @app.template_filter("status_class")
    def status_class(value):
        return {
            "pending": "status-pending",
            "preparing": "status-preparing",
            "completed": "status-completed",
            "cancelled": "status-cancelled",
        }.get(value, "status-muted")

    @app.template_filter("delivery_label")
    def delivery_label(value):
        return DELIVERY_TYPES.get(value, value)

    # --------------------------------------------------------------- 安全头
    @app.after_request
    def set_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
            "script-src 'self'; font-src 'self'; object-src 'none'; base-uri 'self'; "
            "frame-ancestors 'none'; form-action 'self'",
        )
        return response

    # --------------------------------------------------------------- 错误页
    def render_error(code: int, title: str, message: str):
        return render_template("errors/error.html", code=code, title=title, message=message), code

    @app.errorhandler(400)
    def bad_request(error):
        return render_error(400, "请求无法处理", getattr(error, "description", "请求参数不正确。"))

    @app.errorhandler(403)
    def forbidden(error):
        return render_error(403, "没有访问权限", "当前账号无权访问该页面。")

    @app.errorhandler(404)
    def not_found(error):
        return render_error(404, "页面走丢了", "你访问的页面不存在，可能已经被移动或删除。")

    @app.errorhandler(405)
    def method_not_allowed(error):
        return render_error(405, "请求方式不支持", "请通过页面上的按钮进行正常操作。")

    @app.errorhandler(413)
    def too_large(error):
        return render_error(413, "上传内容过大", "单次请求不能超过 2 MB。")

    @app.errorhandler(BusinessError)
    def business_error(error):
        flash(str(error), "error")
        return redirect(request.referrer or url_for("public.index"))

    @app.errorhandler(DataError)
    def data_error(error):
        app.logger.exception("业务数据读取失败")
        return render_error(500, "数据暂时不可用", "业务数据文件读取失败，请检查 data 目录后重启系统。")

    @app.errorhandler(500)
    def server_error(error):
        app.logger.exception("服务器内部错误")
        return render_error(500, "系统开小差了", "服务器处理请求时发生异常，请稍后重试。")

    return app


app = create_app()


if __name__ == "__main__":
    host = os.environ.get("ORDERING_HOST", "127.0.0.1")
    port = int(os.environ.get("ORDERING_PORT", "5000"))
    debug = os.environ.get("ORDERING_DEBUG", "0") == "1"
    app.run(host=host, port=port, debug=debug, use_reloader=False)
