"""
应用配置模块
负责环境变量加载、邮件分类管理和分类提示词配置。
"""

import json
import os
from pathlib import Path
import re

from dotenv import load_dotenv

# 基础路径配置
BASE_DIR = Path(__file__).parent
load_dotenv(BASE_DIR / ".env")

DATA_DIR = BASE_DIR / "data"
TEMPLATE_DIR = BASE_DIR / "templates"
CATEGORIES_PATH = DATA_DIR / "categories.json"
CATEGORY_PROMPTS_PATH = DATA_DIR / "category_prompts.json"

DATA_DIR.mkdir(exist_ok=True)
TEMPLATE_DIR.mkdir(exist_ok=True)

DB_PATH = DATA_DIR / "mail_assistant.db"

# POP3 邮件接收配置
POP3_HOST = os.getenv("POP3_HOST", "pop.163.com")
POP3_PORT = int(os.getenv("POP3_PORT", "995"))
POP3_USER = os.getenv("POP3_USER", "")
POP3_PASS = os.getenv("POP3_PASS", "")

# SMTP 邮件发送配置
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "465"))
SMTP_USER = os.getenv("SMTP_USER", POP3_USER)
SMTP_PASS = os.getenv("SMTP_PASS", POP3_PASS)
SMTP_FROM = os.getenv("SMTP_FROM", SMTP_USER)

# Ollama AI 模型配置
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434/api/generate")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen3.5")
NICEGUI_STORAGE_SECRET = os.getenv("NICEGUI_STORAGE_SECRET", "dev-storage-secret")

# 默认邮件分类列表
DEFAULT_CATEGORIES = [
    "今日要务",
    "会议邀约",
    "待我回复",
    "系统通知",
    "账单票据",
    "项目进展",
    "低优先级",
    "风险警示",
]
# 默认分类（用于 AI 分析失败时的兜底）
DEFAULT_CATEGORY = "低优先级"


def _clean_categories(categories) -> list[str]:
    """清洗分类列表：去重、去空白、过滤非法字符、限制长度。"""
    cleaned = []
    seen = set()

    for category in categories or []:
        if not isinstance(category, str):
            continue

        value = category.strip()
        if (
            not value
            or len(value) > 50
            or re.search(r"[/\\:]", value)
            or value in seen
        ):
            continue

        cleaned.append(value)
        seen.add(value)

    return cleaned


def get_categories() -> list[str]:
    """获取当前邮件分类列表，文件不存在时自动创建默认分类。"""
    if not CATEGORIES_PATH.exists():
        save_categories(DEFAULT_CATEGORIES)

    try:
        data = json.loads(CATEGORIES_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return DEFAULT_CATEGORIES.copy()

    categories = _clean_categories(data.get("categories") if isinstance(data, dict) else data)
    return categories or DEFAULT_CATEGORIES.copy()


def save_categories(categories) -> list[str]:
    """保存分类列表到 JSON 文件，返回清洗后的分类。"""
    cleaned = _clean_categories(categories)
    if not cleaned:
        raise ValueError("至少需要保留一个分类")

    DATA_DIR.mkdir(exist_ok=True)
    CATEGORIES_PATH.write_text(
        json.dumps({"categories": cleaned}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return cleaned


def get_default_category() -> str:
    """获取默认分类（优先返回"低优先级"，不存在则取第一个分类）。"""
    categories = get_categories()
    if DEFAULT_CATEGORY in categories:
        return DEFAULT_CATEGORY
    return categories[0]


def get_category_prompts() -> dict[str, str]:
    """获取各分类的 AI 识别提示词配置。"""
    if not CATEGORY_PROMPTS_PATH.exists():
        return {}
    try:
        data = json.loads(CATEGORY_PROMPTS_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return {str(k): str(v) for k, v in data.items()}
        return {}
    except (OSError, json.JSONDecodeError):
        return {}


def save_category_prompt(category: str, prompt: str):
    """保存某个分类的 AI 识别提示词。"""
    prompts = get_category_prompts()
    value = (prompt or "").strip()
    if value:
        prompts[category] = value
    else:
        prompts.pop(category, None)
    # 清理已删除分类的残留提示词
    valid_categories = set(get_categories())
    prompts = {k: v for k, v in prompts.items() if k in valid_categories}
    DATA_DIR.mkdir(exist_ok=True)
    CATEGORY_PROMPTS_PATH.write_text(
        json.dumps(prompts, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


# 启动时加载分类列表到内存
CATEGORIES = get_categories()
