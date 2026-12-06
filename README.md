# 网上订餐管理系统

本地练习菜品浏览、订单与后台处理。运行生成的数据库与会话密钥保存在本地。

## 系统截图

**订餐首页**

![订餐首页](docs/screenshots/home.jpg)

**今日菜单**

![今日菜单](docs/screenshots/menu.jpg)

**顾客注册**

![顾客注册](docs/screenshots/register.jpg)

### 更多运行界面

**菜品管理**

![菜品管理](docs/screenshots/admin-dishes.jpg)

**新增菜品**

![新增菜品](docs/screenshots/admin-dish-create.jpg)

**订单后台**

![订单后台](docs/screenshots/admin-orders.jpg)

## 本地运行

~~~powershell
python -m pip install -r requirements.txt
python scripts/init_demo.py
python app.py
~~~

浏览器访问启动日志显示的本地地址。
