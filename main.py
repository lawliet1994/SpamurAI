"""
应用入口模块
初始化数据库和模板，注册 API 路由和 UI 页面，启动 NiceGUI 服务器。
"""

from nicegui import ui

from config import NICEGUI_STORAGE_SECRET
from database import init_db
from services.template_service import init_templates

import api
import ui_pages


def startup():
    """应用启动初始化：创建数据库表结构和默认模板文件。"""
    init_db()
    init_templates()


startup()

ui.run(
    title="AI 邮箱助手",
    host="127.0.0.1",
    port=8080,
    storage_secret=NICEGUI_STORAGE_SECRET,
    # reload=False,
)
