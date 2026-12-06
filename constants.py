"""项目级常量。

这些常量描述业务规则（状态机、字段长度等），不是业务记录本身；
菜品分类、账号、菜品和订单数据全部来自 data/*.json。
"""
from __future__ import annotations

ORDER_STATUSES = {
    "pending": "待接单",
    "preparing": "制作中",
    "completed": "已完成",
    "cancelled": "已取消",
}

STATUS_FLOW = {
    "pending": ("preparing", "cancelled"),
    "preparing": ("completed", "cancelled"),
    "completed": (),
    "cancelled": (),
}

DELIVERY_TYPES = {
    "delivery": "外卖配送",
    "pickup": "到店自取",
}

DISCOUNT_THRESHOLD = 88.0
DISCOUNT_AMOUNT = 8.0
DELIVERY_FEE = 3.0
PICKUP_FEE = 0.0

USERNAME_RE = r"^[A-Za-z0-9_]{3,20}$"
PHONE_RE = r"^1[3-9]\d{9}$"
EMAIL_RE = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
MAX_QTY_PER_DISH = 20
