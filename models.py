"""
数据传输对象（DTO）模块
定义 API 请求和响应的数据模型。
"""

from pydantic import BaseModel
from typing import Optional


class EmailDTO(BaseModel):
    """邮件数据传输对象，对应数据库中 emails 表的一条记录。"""
    id: int
    uid: str
    sender: str
    subject: str
    body: str
    received_at: str
    category: str
    summary: str
    priority: str
    meeting_time: str = ""
    meeting_location: str = ""
    suggested_action: str = ""
    is_read: int
    is_deleted: int


class TemplateUpdateDTO(BaseModel):
    """模板更新请求体。"""
    category: str
    content: str


class CategoriesUpdateDTO(BaseModel):
    """分类列表更新请求体。"""
    categories: list[str]


class EmailStatusUpdateDTO(BaseModel):
    """邮件状态（已读/删除）更新请求体。"""
    is_read: Optional[int] = None
    is_deleted: Optional[int] = None


class TemplateSuggestDTO(BaseModel):
    """AI 模板优化建议请求体。"""
    category: str
    current_template: str
    sample_summary: str = ""


class ReplySendDTO(BaseModel):
    """发送回复请求体。"""
    body: str
