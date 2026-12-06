"""端到端功能测试：认证、权限、购物车、下单、后台 CRUD 与文件持久化。"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from app import create_app


@pytest.fixture()
def app(tmp_path):
    data_dir = tmp_path / "data"
    shutil.copytree(Path(__file__).resolve().parents[1] / "data", data_dir)
    application = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret-key",
            "DATA_DIR": data_dir,
            "CSRF_ENABLED": False,
        }
    )
    application.config["TEST_DATA_DIR"] = data_dir
    return application


@pytest.fixture()
def client(app):
    return app.test_client()


def login(client, role="user", username="zhangsan", password="123456"):
    return client.post(
        "/login",
        data={"role": role, "username": username, "password": password},
        follow_redirects=True,
    )


def test_public_pages_and_only_on_sale_dishes(client):
    assert client.get("/").status_code == 200
    response = client.get("/menu")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "招牌红烧肉" in html
    assert "提拉米苏" not in html  # 已下架


def test_login_success_and_failure(client):
    bad = client.post("/login", data={"role": "user", "username": "zhangsan", "password": "wrong"})
    assert bad.status_code == 400
    assert "用户名或密码错误" in bad.get_data(as_text=True)
    good = login(client)
    assert good.status_code == 200
    assert "欢迎回来" in good.get_data(as_text=True)


def test_guest_and_role_permissions(client):
    response = client.get("/cart")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]
    login(client)
    forbidden = client.get("/admin/")
    assert forbidden.status_code == 302
    assert "/menu" in forbidden.headers["Location"]


def test_register_and_duplicate_username(client, app):
    response = client.post(
        "/register",
        data={
            "username": "newuser",
            "name": "新同学",
            "phone": "13800001234",
            "email": "new@example.com",
            "address": "学生公寓 9 栋 101",
            "password": "abc12345",
            "confirm_password": "abc12345",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "注册成功" in response.get_data(as_text=True)
    users = json.loads((app.config["TEST_DATA_DIR"] / "users.json").read_text(encoding="utf-8"))
    assert any(u["username"] == "newuser" for u in users)
    # 注册后自动登录，可进入购物车
    assert client.get("/cart").status_code == 200

    client.post("/logout")
    duplicate = client.post(
        "/register",
        data={
            "username": "newuser",
            "name": "重复",
            "phone": "13800001234",
            "password": "abc12345",
            "confirm_password": "abc12345",
        },
    )
    assert duplicate.status_code == 400
    assert "已被使用" in duplicate.get_data(as_text=True)


def test_cart_add_update_remove(client):
    login(client)
    assert client.post("/cart/add/D001", data={"qty": 2}).status_code == 302
    cart = client.get("/cart")
    assert "招牌红烧肉" in cart.get_data(as_text=True)
    client.post("/cart/update", data={"qty_D001": 3})
    assert "qty_D001" in client.get("/cart").get_data(as_text=True)
    client.post("/cart/remove/D001")
    assert "购物车还是空的" in client.get("/cart").get_data(as_text=True)


def test_checkout_creates_persisted_order_with_discount(client, app):
    login(client)
    client.post("/cart/add/D003", data={"qty": 1})
    client.post("/cart/add/D005", data={"qty": 1})
    client.post("/cart/add/D011", data={"qty": 1})
    response = client.post(
        "/checkout",
        data={
            "delivery_type": "delivery",
            "phone": "13812345678",
            "address": "学生公寓 3 栋 502",
            "remark": "自动化测试订单-满减",
        },
    )
    assert response.status_code == 302
    assert "/orders/" in response.headers["Location"]
    orders = json.loads((app.config["TEST_DATA_DIR"] / "orders.json").read_text(encoding="utf-8"))
    created = next(o for o in orders if o["remark"] == "自动化测试订单-满减")
    assert created["subtotal"] == 88.0
    assert created["discount"] == 8.0
    assert created["total"] == 80.0
    assert created["status"] == "pending"
    assert created["items"][0]["name"]

    # 订单落盘后，新应用实例仍可读到
    fresh = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "another-secret",
            "DATA_DIR": app.config["TEST_DATA_DIR"],
            "CSRF_ENABLED": False,
        }
    )
    with fresh.test_client() as other:
        login(other)
        listing = other.get("/orders")
        assert created["order_no"] in listing.get_data(as_text=True)


def test_user_can_only_access_own_order(client):
    login(client, username="lisi")
    response = client.get("/orders/O202611070001")
    assert response.status_code == 302
    assert "/orders" in response.headers["Location"]


def test_user_cancel_pending_but_not_preparing(client):
    login(client)
    response = client.post("/orders/O202611070004/cancel", follow_redirects=True)
    assert "订单已取消" in response.get_data(as_text=True)
    # 不能操作他人的订单
    denied = client.post("/orders/O202611070003/cancel", follow_redirects=True)
    assert "无权操作该订单" in denied.get_data(as_text=True)

    # 商家已接单后，订单本人也不能自行取消
    client.post("/logout")
    login(client, username="wangwu")
    preparing = client.post("/orders/O202611070003/cancel", follow_redirects=True)
    assert "无法由用户取消" in preparing.get_data(as_text=True)


def test_admin_login_and_order_flow(client):
    login(client, role="admin", username="admin", password="admin123")
    admin_home = client.get("/admin/", follow_redirects=True)
    assert admin_home.status_code == 200
    assert "订单管理" in admin_home.get_data(as_text=True)

    response = client.post(
        "/admin/orders/O202611070004/status",
        data={"status": "preparing", "note": "商家已接单"},
        follow_redirects=True,
    )
    assert "制作中" in response.get_data(as_text=True)
    done = client.post(
        "/admin/orders/O202611070004/status",
        data={"status": "completed", "note": "已送达"},
        follow_redirects=True,
    )
    assert "已完成" in done.get_data(as_text=True)


def test_admin_dish_crud_and_category_filter(client, app):
    login(client, role="admin", username="admin", password="admin123")
    created = client.post(
        "/admin/dishes/new",
        data={
            "name": "测试小炒",
            "category": "cat_hot",
            "price": "29.90",
            "description": "自动化测试菜品",
            "emoji": "🥘",
            "badge": "测试",
            "status": "on_sale",
        },
        follow_redirects=True,
    )
    assert "菜品已新增" in created.get_data(as_text=True)
    dishes = json.loads((app.config["TEST_DATA_DIR"] / "dishes.json").read_text(encoding="utf-8"))
    dish = next(d for d in dishes if d["name"] == "测试小炒")
    filtered = client.get("/admin/dishes", query_string={"category": "cat_hot", "q": "测试"})
    assert "测试小炒" in filtered.get_data(as_text=True)

    client.post(
        f"/admin/dishes/{dish['id']}/edit",
        data={
            "name": "测试小炒（改）",
            "category": "cat_hot",
            "price": "31.00",
            "description": "修改后的简介",
            "emoji": "🥘",
            "badge": "",
            "status": "off_sale",
        },
        follow_redirects=True,
    )
    dishes = json.loads((app.config["TEST_DATA_DIR"] / "dishes.json").read_text(encoding="utf-8"))
    assert next(d for d in dishes if d["id"] == dish["id"])["price"] == 31.0
    client.post(f"/admin/dishes/{dish['id']}/delete", follow_redirects=True)
    dishes = json.loads((app.config["TEST_DATA_DIR"] / "dishes.json").read_text(encoding="utf-8"))
    assert not any(d["id"] == dish["id"] for d in dishes)


def test_admin_cannot_delete_self_or_last_admin(client):
    login(client, role="admin", username="admin", password="admin123")
    response = client.post("/admin/admins/A001/delete", follow_redirects=True)
    assert "不能删除当前登录" in response.get_data(as_text=True)


def test_admin_cannot_delete_user_with_active_order(client):
    login(client, role="admin", username="admin", password="admin123")
    response = client.post("/admin/users/U001/delete", follow_redirects=True)
    assert "存在待接单或制作中的订单" in response.get_data(as_text=True)


def test_pickup_checkout_does_not_500_and_has_no_delivery_fee(client, app):
    login(client)
    client.post("/cart/add/D005", data={"qty": 1})
    response = client.post(
        "/checkout",
        data={
            "delivery_type": "pickup",
            "phone": "13812345678",
            "remark": "自取测试订单",
        },
    )
    assert response.status_code == 302
    orders = json.loads((app.config["TEST_DATA_DIR"] / "orders.json").read_text(encoding="utf-8"))
    order = next(o for o in orders if o["remark"] == "自取测试订单")
    assert order["delivery_type"] == "pickup"
    assert order["address"] == "到店自取（食光里食堂店）"
    assert order["delivery_fee"] == 0.0
    assert order["total"] == 18.0


def test_register_long_name_returns_clear_validation_message(client):
    response = client.post(
        "/register",
        data={
            "username": "longname",
            "name": "张" * 21,
            "phone": "13800001234",
            "password": "abc12345",
            "confirm_password": "abc12345",
        },
    )
    assert response.status_code == 400
    assert "姓名不能超过 20 个字符" in response.get_data(as_text=True)
    assert "服务器处理请求时发生异常" not in response.get_data(as_text=True)


def test_in_progress_orders_cannot_be_deleted(client, app):
    login(client)
    user_response = client.post("/orders/O202611070004/delete", follow_redirects=True)
    assert "订单正在进行中，无法删除" in user_response.get_data(as_text=True)
    orders = json.loads((app.config["TEST_DATA_DIR"] / "orders.json").read_text(encoding="utf-8"))
    assert any(o["id"] == "O202611070004" for o in orders)

    client.post("/logout")
    login(client, role="admin", username="admin", password="admin123")
    admin_response = client.post("/admin/orders/O202611070003/delete", follow_redirects=True)
    assert "订单正在进行中，无法删除" in admin_response.get_data(as_text=True)
    orders = json.loads((app.config["TEST_DATA_DIR"] / "orders.json").read_text(encoding="utf-8"))
    assert any(o["id"] == "O202611070003" for o in orders)


def test_terminal_order_can_be_deleted_after_cancel(client, app):
    login(client)
    client.post("/orders/O202611070004/cancel", follow_redirects=True)
    response = client.post("/orders/O202611070004/delete", follow_redirects=True)
    assert "订单记录已删除" in response.get_data(as_text=True)
    orders = json.loads((app.config["TEST_DATA_DIR"] / "orders.json").read_text(encoding="utf-8"))
    assert not any(o["id"] == "O202611070004" for o in orders)
