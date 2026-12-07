# 网上订餐管理系统

本地练习菜品浏览、订单与后台处理。运行生成的数据库与会话密钥保存在本地。

## 系统截图

### 找菜与点餐

**食光里点餐首页**

首页直达完整菜单，按菜品分类浏览，也能快捷进入人气菜品。

![食光里点餐首页](docs/screenshots/redesigned-home.webp)

**菜单、价格与筛选**

按分类、关键词或销量找菜，卡片内可直接加入购物车。

![菜单、价格与筛选](docs/screenshots/redesigned-menu.webp)

**顾客注册**

创建账号后可结算、跟踪订单和维护取餐信息。

![顾客注册](docs/screenshots/redesigned-register.webp)

**购物车**

查看待下单菜品并调整数量。

![购物车](docs/screenshots/redesigned-cart.webp)

**选择取餐方式**

在结算时选择配送或到店自取，再提交订单。

![选择取餐方式](docs/screenshots/redesigned-checkout.webp)

**订单详情**

提交后核对订单编号、菜品、金额和接单状态。

![订单详情](docs/screenshots/redesigned-order.webp)

### 菜品与订单后台

**菜品管理**

管理菜品价格、分类与上下架状态。

![菜品管理](docs/screenshots/redesigned-admin-dishes.webp)

**新增菜品**

录入名称、价格、分类以及菜品说明。

![新增菜品](docs/screenshots/redesigned-admin-dish-create.webp)

**订单后台**

按订单号和状态检索，查看接单及出餐进度。

![订单后台](docs/screenshots/redesigned-admin-orders.webp)

### 手机点餐

**手机端点餐首页**

手机打开即可查看菜单入口、菜品分类和配图。

![手机端点餐首页](docs/screenshots/redesigned-mobile-home.webp)

页面中的菜品或商品配图是为演示数据生成的示例图。

## 本地运行

~~~powershell
python -m pip install -r requirements.txt
python scripts/init_demo.py
python app.py
~~~

浏览器访问启动日志显示的本地地址。
