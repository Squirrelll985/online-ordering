"""路由蓝图。"""
from .admin_routes import bp as admin_bp
from .auth_routes import bp as auth_bp
from .public_routes import bp as public_bp
from .user_routes import bp as user_bp

__all__ = ["admin_bp", "auth_bp", "public_bp", "user_bp"]
