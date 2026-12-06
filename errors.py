"""可直接展示给用户的业务异常。

放在独立模块中，避免 utils 与 services 之间出现循环导入；
services.account_service 继续导出 BusinessError，兼容现有引用。
"""


class BusinessError(ValueError):
    """可以安全展示给用户的业务/输入错误。"""
