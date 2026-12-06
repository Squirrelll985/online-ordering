"""业务服务层：认证、用户与管理员账号。"""
from __future__ import annotations

import re
from typing import Any

from werkzeug.security import check_password_hash, generate_password_hash

from constants import EMAIL_RE, USERNAME_RE
from errors import BusinessError
from storage import Database
from utils import clean_text, is_phone, next_numeric_id, now_text


class AuthError(BusinessError):
    """登录失败。"""


def _find_by_username(records: list[dict], username: str) -> dict | None:
    key = username.strip().lower()
    return next((r for r in records if str(r.get("username", "")).lower() == key), None)


def check_username_available(db: Database, username: str, exclude_role: str | None = None, exclude_id: str | None = None) -> None:
    """用户名在管理员与用户中保持全局唯一，避免登录入口混淆。"""
    with db.lock:
        for role, store in (("admin", db.admins), ("user", db.users)):
            if role == exclude_role:
                records = [r for r in store.read() if r.get("id") != exclude_id]
            else:
                records = store.read()
            if _find_by_username(records, username):
                raise BusinessError("该用户名已被使用，请更换一个")


def validate_account(username: str, password: str, confirm: str | None = None) -> None:
    if not re.fullmatch(USERNAME_RE, username.strip()):
        raise BusinessError("用户名需为 3～20 位字母、数字或下划线")
    if len(password) < 6 or len(password) > 32:
        raise BusinessError("密码长度需为 6～32 位")
    if confirm is not None and password != confirm:
        raise BusinessError("两次输入的密码不一致")


def authenticate(db: Database, role: str, username: str, password: str) -> dict:
    if role not in {"admin", "user"}:
        raise AuthError("请选择正确的登录身份")
    store = db.admins if role == "admin" else db.users
    with db.lock:
        record = _find_by_username(store.read(), username)
    if not record or not check_password_hash(str(record.get("password_hash", "")), password):
        raise AuthError("用户名或密码错误，请重新输入")
    if role == "user" and record.get("status", "active") != "active":
        raise AuthError("该账号已被停用，请联系管理员")
    return {
        "id": record["id"],
        "role": role,
        "username": record["username"],
        "name": record.get("name") or record["username"],
    }


def register_user(db: Database, form: dict[str, Any]) -> dict:
    username = str(form.get("username", "")).strip()
    password = str(form.get("password", ""))
    validate_account(username, password, str(form.get("confirm_password", "")))
    check_username_available(db, username)
    name = clean_text(form.get("name"), 20, "姓名")
    phone = clean_text(form.get("phone"), 11, "手机号")
    if not name:
        raise BusinessError("请填写姓名")
    if not is_phone(phone):
        raise BusinessError("请输入 11 位有效手机号")
    address = clean_text(form.get("address"), 80, "送餐地址")
    email = clean_text(form.get("email"), 50, "邮箱")
    if email and not re.fullmatch(EMAIL_RE, email):
        raise BusinessError("邮箱格式不正确")

    with db.lock:
        users = db.users.read()
        new_user = {
            "id": next_numeric_id(users, "id", "U"),
            "username": username,
            "password_hash": generate_password_hash(password),
            "name": name,
            "phone": phone,
            "email": email,
            "address": address,
            "status": "active",
            "created_at": now_text(),
            "updated_at": now_text(),
        }
        users.append(new_user)
        db.users.write(users)
    return new_user


def get_user(db: Database, user_id: str) -> dict | None:
    return next((u for u in db.users.read() if u.get("id") == user_id), None)


def update_profile(db: Database, user_id: str, form: dict[str, Any]) -> dict:
    name = clean_text(form.get("name"), 20, "姓名")
    phone = clean_text(form.get("phone"), 11, "手机号")
    address = clean_text(form.get("address"), 80, "送餐地址")
    email = clean_text(form.get("email"), 50, "邮箱")
    if not name:
        raise BusinessError("请填写姓名")
    if not is_phone(phone):
        raise BusinessError("请输入 11 位有效手机号")
    if email and not re.fullmatch(EMAIL_RE, email):
        raise BusinessError("邮箱格式不正确")

    with db.lock:
        users = db.users.read()
        user = next((u for u in users if u.get("id") == user_id), None)
        if not user:
            raise BusinessError("用户不存在")
        user.update({"name": name, "phone": phone, "address": address, "email": email})
        user["updated_at"] = now_text()
        db.users.write(users)
        return dict(user)


# 管理员对用户账号的管理 -------------------------------------------------


def list_users(db: Database, keyword: str = "") -> list[dict]:
    users = db.users.read()
    keyword = keyword.strip().lower()
    if keyword:
        users = [
            u for u in users
            if keyword in str(u.get("username", "")).lower()
            or keyword in str(u.get("name", "")).lower()
            or keyword in str(u.get("phone", ""))
        ]
    return sorted(users, key=lambda u: u.get("created_at", ""), reverse=True)


def delete_user(db: Database, user_id: str) -> int:
    """删除用户及其历史订单；若存在进行中订单则拒绝，避免业务数据悬空。"""
    with db.lock:
        users = db.users.read()
        user = next((u for u in users if u.get("id") == user_id), None)
        if not user:
            raise BusinessError("用户不存在")
        orders = db.orders.read()
        active = [
            o for o in orders
            if o.get("user_id") == user_id and o.get("status") in {"pending", "preparing"}
        ]
        if active:
            raise BusinessError("该用户存在待接单或制作中的订单，请先处理订单后再删除")
        remaining = [o for o in orders if o.get("user_id") != user_id]
        removed = len(orders) - len(remaining)
        db.orders.write(remaining)
        db.users.write([u for u in users if u.get("id") != user_id])
        return removed


# 管理员账号维护 ---------------------------------------------------------


def list_admins(db: Database) -> list[dict]:
    return sorted(db.admins.read(), key=lambda a: a.get("created_at", ""))


def get_admin(db: Database, admin_id: str) -> dict | None:
    return next((a for a in db.admins.read() if a.get("id") == admin_id), None)


def _validate_admin_form(form: dict[str, Any]) -> tuple[str, str, str]:
    name = clean_text(form.get("name"), 20, "姓名")
    phone = clean_text(form.get("phone"), 11, "手机号")
    username = str(form.get("username", "")).strip()
    if not name:
        raise BusinessError("请填写管理员姓名")
    if not is_phone(phone):
        raise BusinessError("请输入 11 位有效手机号")
    if not re.fullmatch(USERNAME_RE, username):
        raise BusinessError("登录账号需为 3～20 位字母、数字或下划线")
    return name, phone, username


def create_admin(db: Database, form: dict[str, Any]) -> dict:
    name, phone, username = _validate_admin_form(form)
    password = str(form.get("password", ""))
    validate_account(username, password, str(form.get("confirm_password", "")))
    check_username_available(db, username)
    with db.lock:
        admins = db.admins.read()
        record = {
            "id": next_numeric_id(admins, "id", "A"),
            "username": username,
            "password_hash": generate_password_hash(password),
            "name": name,
            "phone": phone,
            "created_at": now_text(),
            "updated_at": now_text(),
        }
        admins.append(record)
        db.admins.write(admins)
    return record


def update_admin(db: Database, admin_id: str, form: dict[str, Any]) -> None:
    name, phone, username = _validate_admin_form(form)
    check_username_available(db, username, exclude_role="admin", exclude_id=admin_id)
    with db.lock:
        admins = db.admins.read()
        admin = next((a for a in admins if a.get("id") == admin_id), None)
        if not admin:
            raise BusinessError("管理员不存在")
        admin.update({"name": name, "phone": phone, "username": username})
        new_password = str(form.get("password", "")).strip()
        if new_password:
            validate_account(username, new_password, str(form.get("confirm_password", "")))
            admin["password_hash"] = generate_password_hash(new_password)
        admin["updated_at"] = now_text()
        db.admins.write(admins)


def delete_admin(db: Database, admin_id: str, operator_id: str) -> None:
    if admin_id == operator_id:
        raise BusinessError("不能删除当前登录的管理员账号")
    with db.lock:
        admins = db.admins.read()
        target = next((a for a in admins if a.get("id") == admin_id), None)
        if not target:
            raise BusinessError("管理员不存在")
        if len(admins) <= 1:
            raise BusinessError("系统至少需要保留一个管理员账号")
        db.admins.write([a for a in admins if a.get("id") != admin_id])
