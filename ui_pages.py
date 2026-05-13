"""
UI 页面模块
定义应用的三个主要页面：首页仪表盘、邮件工作台、模板管理。
使用 NiceGUI 组件构建界面，包含邮件卡、会议时间线、AI 分析、回复助手等功能。
"""

import asyncio
from email.utils import parsedate_to_datetime
from zoneinfo import ZoneInfo

from fastapi import Request
from nicegui import ui

from config import get_categories, save_categories, get_category_prompts, save_category_prompt
from database import (
    list_emails,
    list_filtered_emails,
    list_emails_on_date,
    list_meeting_emails,
    list_meeting_emails_on_date,
    list_emails_needing_analysis_on_date,
    list_email_attachments,
    get_email,
    update_email_status,
    update_email_analysis,
    update_email_meeting,
)
from services.mail_client import sync_emails
from services.smtp_client import send_reply
from services.template_service import get_template, init_templates, save_template, render_template
from services.ai_service import analyze_email, suggest_template


# 本地时区（上海）
LOCAL_TIMEZONE = ZoneInfo("Asia/Shanghai")


def apply_style():
    """注入全局 CSS 样式和主题变量（日间/暗黑模式）。"""
    ui.colors(
        primary="#1f1a14",
        secondary="#b99b5f",
        accent="#8a6d3b",
        positive="#5f6f52",
        warning="#b99b5f",
        negative="#7f1d1d",
        info="#8a6d3b",
    )
    ui.add_head_html("""
    <script>
    (function () {
        if (localStorage.getItem("mailAssistantTheme") === "dark") {
            document.documentElement.dataset.theme = "dark";
        }
    })();
    </script>
    <style>
    :root {
        --ma-ink: #1f1a14;
        --ma-ink-soft: #3b3125;
        --ma-gold: #b99b5f;
        --ma-gold-deep: #8a6d3b;
        --ma-gold-soft: #efe4c8;
        --ma-paper: #fffdf8;
        --ma-panel: #f7f3ea;
        --ma-line: #e6dcc8;
        --ma-danger: #7f1d1d;
        --ma-text: #2f2f2f;
        --ma-text-muted: #7d705e;
        --ma-side: linear-gradient(180deg, #f2ead8 0%, #ebe0c8 100%);
        --ma-side-border: #dfd1b8;
        --ma-read-paper: #fbf8f0;
        --ma-card-shadow: rgba(80, 60, 30, 0.06);
    }

    :root[data-theme="dark"] {
        --ma-ink: #f8edda;
        --ma-ink-soft: #e2c27d;
        --ma-gold: #f0c86a;
        --ma-gold-deep: #f2d486;
        --ma-gold-soft: #332414;
        --ma-paper: #1f1a15;
        --ma-panel: #11100f;
        --ma-line: #5b4a36;
        --ma-danger: #9f3030;
        --ma-text: #f4eee3;
        --ma-text-muted: #d2c3ab;
        --ma-side: linear-gradient(180deg, #211912 0%, #17130f 100%);
        --ma-side-border: #5b4a36;
        --ma-read-paper: #181411;
        --ma-card-shadow: rgba(0, 0, 0, 0.34);
    }

    body {
        background: var(--ma-panel);
        color: var(--ma-text);
        font-family: "Inter", "Microsoft YaHei", sans-serif;
    }

    .side {
        background: var(--ma-side);
        border-right: 1px solid var(--ma-side-border);
        box-shadow: inset -1px 0 0 rgba(255, 253, 248, 0.5);
    }

    .side-title {
        color: var(--ma-ink);
        font-weight: 800;
        letter-spacing: 0;
    }

    .side-caption {
        color: var(--ma-text-muted);
    }

    .q-btn.category-nav-button {
        width: 100%;
        min-height: 40px;
        justify-content: flex-start;
        border-radius: 8px;
        color: var(--ma-ink) !important;
        background: transparent !important;
        border: 1px solid transparent;
        box-shadow: none !important;
    }

    .q-btn.category-nav-button:hover {
        background: rgba(255, 253, 248, 0.58) !important;
        border-color: rgba(185, 155, 95, 0.28);
    }

    .q-btn.category-nav-button.category-nav-button-active {
        background: linear-gradient(135deg, var(--ma-ink), var(--ma-ink-soft)) !important;
        color: var(--ma-gold-soft) !important;
        border-color: rgba(185, 155, 95, 0.5);
    }

    .q-btn.category-nav-button.category-nav-button-active .q-icon,
    .q-btn.category-nav-button.category-nav-button-active .q-btn__content,
    .q-btn.category-nav-button.category-nav-button-active .block {
        color: var(--ma-gold) !important;
    }

    .unread-count-badge {
        background: var(--ma-paper) !important;
        color: var(--ma-ink) !important;
        border: 1px solid rgba(31, 26, 20, 0.18);
        font-weight: 700;
        min-width: 22px;
    }

    .q-btn.category-nav-button .unread-count-badge,
    .q-btn.category-nav-button .unread-count-badge .block,
    .q-btn.category-nav-button.category-nav-button-active .unread-count-badge,
    .q-btn.category-nav-button.category-nav-button-active .unread-count-badge .block {
        background: var(--ma-paper) !important;
        color: var(--ma-ink) !important;
    }

    .category-nav-item {
        width: 100%;
        min-height: 40px;
        padding: 0 10px;
        border-radius: 8px;
        color: var(--ma-ink);
        border: 1px solid transparent;
        cursor: pointer;
    }

    .category-nav-item:hover {
        background: rgba(255, 253, 248, 0.58);
        border-color: rgba(185, 155, 95, 0.28);
    }

    .category-nav-item-active {
        background: linear-gradient(135deg, var(--ma-ink), var(--ma-ink-soft));
        color: var(--ma-gold-soft);
        border-color: rgba(185, 155, 95, 0.5);
    }

    .category-nav-item-active .category-nav-icon,
    .category-nav-item-active .category-nav-label {
        color: var(--ma-gold);
    }

    .q-badge.unread-count-badge,
    .q-badge.unread-count-badge.bg-primary,
    .q-badge.unread-count-badge .block {
        background: var(--ma-paper) !important;
        color: var(--ma-ink) !important;
    }

    .panel {
        background: var(--ma-paper);
        border: 1px solid var(--ma-line);
        border-radius: 18px;
        box-shadow: 0 8px 24px var(--ma-card-shadow);
    }

    .gold-title {
        color: var(--ma-gold-deep);
        font-weight: 700;
    }

    .brand-word {
        color: var(--ma-ink);
        font-weight: 900;
        letter-spacing: 0;
        line-height: 1;
        text-shadow:
            0.35px 0 0 var(--ma-ink),
            -0.35px 0 0 var(--ma-ink),
            0 0.35px 0 var(--ma-ink);
    }

    .brand-ai {
        color: var(--ma-gold);
        font-weight: 900;
        letter-spacing: 0;
        line-height: 1;
        margin-left: 1px;
        text-shadow:
            0.4px 0 0 var(--ma-gold),
            -0.4px 0 0 var(--ma-gold),
            0 0.4px 0 var(--ma-gold),
            0 1px 0 rgba(31, 26, 20, 0.14);
    }

    .ai-analysis-button,
    .ai-analysis-button .q-icon {
        color: var(--ma-gold);
    }

    .q-btn.bg-primary,
    .q-btn.q-btn--standard.bg-primary {
        background: linear-gradient(135deg, var(--ma-ink), var(--ma-ink-soft)) !important;
        color: var(--ma-gold-soft) !important;
        border: 1px solid rgba(185, 155, 95, 0.38);
        box-shadow: 0 5px 16px rgba(31, 26, 20, 0.14);
    }

    .q-btn.q-btn--flat.text-primary,
    .q-btn.q-btn--outline.text-primary {
        color: var(--ma-ink) !important;
    }

    .q-btn.bg-negative {
        background: var(--ma-danger) !important;
        color: #fff8ed !important;
    }

    .q-field--focused .q-field__control {
        color: var(--ma-gold-deep) !important;
    }

    .q-field--focused .q-field__label {
        color: var(--ma-gold-deep) !important;
    }

    .elegant-badge {
        border: 1px solid rgba(185, 155, 95, 0.42);
        box-shadow: inset 0 0 0 1px rgba(255, 253, 248, 0.08);
        font-weight: 600;
    }

    .category-badge {
        background: var(--ma-ink) !important;
        color: var(--ma-gold-soft) !important;
    }

    .priority-badge-high {
        background: #b91c1c !important;
        color: #fff8ed !important;
    }

    .priority-badge-medium {
        background: #d6a300 !important;
        color: #2f2618 !important;
    }

    .priority-badge-low {
        background: #2f7d4f !important;
        color: #f4fff8 !important;
    }

    .priority-badge-default {
        background: #4b4338 !important;
        color: #f7ead0 !important;
    }

    .mail-card {
        background: var(--ma-paper);
        border: 1px solid var(--ma-line);
        border-radius: 18px;
        padding: 14px;
        margin-bottom: 12px;
        box-shadow: 0 8px 24px var(--ma-card-shadow);
    }

    .mail-card:hover {
        border-color: var(--ma-gold);
    }

    .mail-card-unread {
        border-left: 4px solid var(--ma-gold);
    }

    .mail-card-read {
        background: var(--ma-read-paper);
    }

    .app-header {
        background: var(--ma-paper);
        border-bottom: 1px solid var(--ma-line);
    }

    :root[data-theme="dark"] .text-gray-500,
    :root[data-theme="dark"] .text-gray-600,
    :root[data-theme="dark"] .text-gray-700 {
        color: var(--ma-text-muted) !important;
    }

    :root[data-theme="dark"] .text-amber-800,
    :root[data-theme="dark"] .text-amber-900 {
        color: #d6b875 !important;
    }

    :root[data-theme="dark"] .q-field__control,
    :root[data-theme="dark"] .q-field__native,
    :root[data-theme="dark"] .q-field__label,
    :root[data-theme="dark"] textarea {
        color: var(--ma-text) !important;
    }

    :root[data-theme="dark"] .q-field__control {
        background: #15120f;
    }

    :root[data-theme="dark"] .q-field--outlined .q-field__control::before {
        border-color: #6a563c !important;
    }

    :root[data-theme="dark"] .q-field--outlined .q-field__control:hover::before,
    :root[data-theme="dark"] .q-field--focused .q-field__control::after {
        border-color: var(--ma-gold) !important;
    }

    :root[data-theme="dark"] .q-separator {
        background: #5b4a36 !important;
    }

    :root[data-theme="dark"] .q-btn.q-btn--flat {
        color: var(--ma-text) !important;
    }

    :root[data-theme="dark"] .q-btn.q-btn--flat .q-btn__content,
    :root[data-theme="dark"] .q-btn.q-btn--flat .block {
        color: var(--ma-text) !important;
    }

    :root[data-theme="dark"] .q-btn.q-btn--flat .q-icon {
        color: var(--ma-gold) !important;
    }

    :root[data-theme="dark"] .q-menu,
    :root[data-theme="dark"] .q-list {
        background: var(--ma-paper);
        color: var(--ma-text);
        border: 1px solid var(--ma-line);
    }

    :root[data-theme="dark"] .q-item {
        color: var(--ma-text);
    }

    @keyframes skeleton-pulse {
        0%, 100% { opacity: 1; }
        50% { opacity: 0.4; }
    }
    .skeleton {
        animation: skeleton-pulse 1.5s ease-in-out infinite;
        background: var(--ma-line);
        border-radius: 8px;
    }

    body, body * {
        transition: background-color 0.25s ease, color 0.25s ease, border-color 0.25s ease;
    }

    .meeting-timeline {
        position: relative;
        padding-left: 22px;
    }
    .meeting-timeline::before {
        content: "";
        position: absolute;
        left: 7px;
        top: 6px;
        bottom: 6px;
        width: 2px;
        background: var(--ma-line);
        border-radius: 1px;
    }
    .timeline-item {
        position: relative;
        padding: 6px 0;
    }
    .timeline-item::before {
        content: "";
        position: absolute;
        left: -16px;
        top: 10px;
        width: 10px;
        height: 10px;
        border-radius: 50%;
        background: var(--ma-gold);
        border: 2px solid var(--ma-paper);
        box-shadow: 0 0 0 2px var(--ma-gold);
    }
    .timeline-time {
        font-size: 0.8rem;
        color: var(--ma-gold-deep);
        font-weight: 600;
        white-space: nowrap;
    }
    .timeline-subject {
        font-size: 0.9rem;
        font-weight: 600;
        color: var(--ma-text);
        cursor: pointer;
    }
    .timeline-subject:hover {
        color: var(--ma-gold-deep);
    }
    .timeline-location {
        font-size: 0.75rem;
        color: var(--ma-text-muted);
    }

    :root[data-theme="dark"] .timeline-time {
        color: var(--ma-gold);
    }
    :root[data-theme="dark"] .timeline-subject:hover {
        color: var(--ma-gold);
    }

    .detail-dialog-wrap {
        max-height: 85vh;
        display: flex;
        flex-direction: column;
        overflow: hidden;
        border-radius: 18px;
    }
    .detail-header {
        flex-shrink: 0;
        background: linear-gradient(135deg, var(--ma-ink), var(--ma-ink-soft));
        padding: 20px 24px;
    }
    .detail-header .detail-subject {
        color: var(--ma-gold-soft);
        font-weight: 700;
        font-size: 1.15rem;
        line-height: 1.4;
    }
    .detail-body-scroll {
        flex: 1 1 auto;
        overflow-y: auto;
        min-height: 0;
        padding: 16px 20px;
    }
    .detail-meta-grid {
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 8px 24px;
        padding: 10px 16px;
        background: var(--ma-panel);
        border-radius: 12px;
        border: 1px solid var(--ma-line);
        margin-bottom: 14px;
    }
    .detail-meta-item {
        display: flex;
        align-items: flex-start;
        gap: 6px;
        font-size: 0.85rem;
        line-height: 1.45;
        word-break: break-all;
    }
    .detail-meta-label {
        color: var(--ma-text-muted);
        font-weight: 600;
        white-space: nowrap;
        min-width: 46px;
        flex-shrink: 0;
    }
    .detail-meta-value {
        color: var(--ma-text);
    }
    .detail-body-box {
        background: var(--ma-panel);
        border: 1px solid var(--ma-line);
        border-radius: 12px;
        padding: 16px 18px;
        font-size: 0.93rem;
        line-height: 1.7;
        white-space: pre-wrap;
        word-break: break-word;
        color: var(--ma-text);
        margin-bottom: 14px;
    }
    .detail-section-label {
        color: var(--ma-text-muted);
        font-weight: 700;
        font-size: 0.78rem;
        letter-spacing: 0.06em;
        text-transform: uppercase;
        margin-bottom: 6px;
    }
    .detail-attachment-row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 10px;
        padding: 8px 12px;
        background: var(--ma-panel);
        border: 1px solid var(--ma-line);
        border-radius: 8px;
        margin-bottom: 4px;
    }
    .detail-attachment-name {
        font-size: 0.85rem;
        color: var(--ma-text);
        min-width: 0;
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
    }
    .detail-attachment-meta {
        font-size: 0.75rem;
        color: var(--ma-text-muted);
        white-space: nowrap;
        flex-shrink: 0;
    }
    .detail-ai-section {
        background: linear-gradient(135deg, rgba(185,155,95,0.08), rgba(138,109,59,0.06));
        border: 1px solid rgba(185,155,95,0.25);
        border-radius: 12px;
        padding: 14px 16px;
        margin-top: 10px;
    }
    .detail-ai-section .detail-ai-summary {
        font-size: 0.88rem;
        line-height: 1.55;
        color: var(--ma-text);
    }
    .detail-ai-suggestion {
        font-size: 0.85rem;
        color: var(--ma-gold-deep);
        font-weight: 600;
        margin-top: 6px;
    }
    .detail-footer {
        flex-shrink: 0;
        display: flex;
        justify-content: center;
        gap: 12px;
        padding: 14px 20px;
        border-top: 1px solid var(--ma-line);
        background: var(--ma-paper);
    }
    </style>
    """)


def render_header(active: str, on_sync=None):
    """渲染顶部导航栏，包含品牌名、导航按钮、主题切换和同步按钮。"""

    def toggle_theme():
        """切换日间/暗黑模式并持久化到 localStorage。"""
        ui.run_javascript("""
        const root = document.documentElement;
        const next = root.dataset.theme === "dark" ? "light" : "dark";
        if (next === "dark") {
            root.dataset.theme = "dark";
        } else {
            delete root.dataset.theme;
        }
        localStorage.setItem("mailAssistantTheme", next);
        """)

    with ui.row().classes("app-header w-full h-16 px-5 items-center justify-between no-wrap"):
        with ui.row().classes("w-40 shrink-0 items-baseline gap-0 no-wrap"):
            ui.label("Spamur").classes("text-2xl brand-word")
            ui.label("AI").classes("text-2xl brand-ai")
        with ui.row().classes("items-center justify-center gap-2 flex-1"):
            ui.button("今日首页", on_click=lambda: ui.navigate.to("/")).props(
                "flat" if active != "home" else "unelevated"
            )
            ui.button("邮件工作台", on_click=lambda: ui.navigate.to("/mail")).props(
                "flat" if active != "mail" else "unelevated"
            )
            ui.button("模板管理", on_click=lambda: ui.navigate.to("/templates")).props(
                "flat" if active != "templates" else "unelevated"
            )
        with ui.row().classes("w-44 shrink-0 justify-end items-center gap-1 no-wrap"):
            sync_btn = None
            if on_sync:
                sync_btn = ui.button("同步并分析", on_click=on_sync)
            with ui.button(icon="dark_mode", on_click=toggle_theme).props("flat dense round"):
                ui.tooltip("切换暗黑模式")
        return sync_btn


# 首页仪表盘的筛选器配置
DASHBOARD_FILTERS = {
    "all": "今日邮件",
    "high": "高优先级",
    "reply": "待回复",
    "meeting": "会议邀约",
    "risk": "风险警示",
    "unread": "未读",
}

def dashboard_filter_url(filter_key: str) -> str:
    """生成首页仪表盘筛选卡片的跳转 URL。"""
    return f"/mail?scope=today&filter={filter_key}"


def render_priority_badge(priority: str | None):
    """渲染优先级标签（高/中/低），带颜色区分。"""
    colors = {
        "高": "red",
        "中": "yellow",
        "低": "green",
    }
    ui.badge(priority or "未定", color=colors.get(priority or "", "grey")).classes("elegant-badge")


def render_category_badge(category: str | None):
    """渲染分类标签。"""
    ui.badge(category or "未分类").classes("elegant-badge category-badge")


def unread_counts_by_category(rows: list[dict]) -> tuple[int, dict[str, int]]:
    """统计各分类的未读邮件数，返回 (总未读数, {分类: 未读数})。"""
    counts = {}
    total = 0

    for row in rows:
        if row.get("is_read") or row.get("is_deleted"):
            continue

        total += 1
        category = row.get("category") or "未分类"
        counts[category] = counts.get(category, 0) + 1

    return total, counts


def format_email_time(value: str | None) -> str:
    """将邮件接收时间格式化为本地时间字符串 "YYYY-MM-DD HH:MM"。"""
    if not value:
        return ""

    try:
        received_at = parsedate_to_datetime(value)
    except (TypeError, ValueError, IndexError, AttributeError):
        return value

    if received_at.tzinfo is None:
        received_at = received_at.replace(tzinfo=LOCAL_TIMEZONE)

    return received_at.astimezone(LOCAL_TIMEZONE).strftime("%Y-%m-%d %H:%M")


def _parse_meeting_dt(meeting_time: str):
    """尝试解析会议时间字符串为 datetime 对象，支持多种日期格式。"""
    if not meeting_time:
        return None

    from datetime import datetime

    dt = None
    raw = meeting_time.strip()

    for fmt in [
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y/%m/%d %H:%M",
        "%Y-%m-%d",
    ]:
        try:
            dt = datetime.strptime(raw, fmt)
            break
        except (ValueError, TypeError):
            continue

    if dt is not None and dt.tzinfo is None:
        dt = dt.replace(tzinfo=LOCAL_TIMEZONE)

    return dt


def _format_file_size(size_bytes):
    """将字节数格式化为人类可读的文件大小字符串。"""
    if not size_bytes:
        return ""
    for unit in ("B", "KB", "MB", "GB"):
        if size_bytes < 1024:
            return f"{size_bytes:.0f} {unit}" if unit == "B" else f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} TB"


def _split_meetings(rows):
    """将会议列表按时间分为即将进行和已结束两部分。"""
    from datetime import datetime

    now = datetime.now(LOCAL_TIMEZONE)
    upcoming = []
    past = []
    for row in rows:
        dt = _parse_meeting_dt(row.get("meeting_time") or "")
        if dt is None or dt >= now:
            upcoming.append(row)
        else:
            past.append(row)
    return upcoming, past


def format_meeting_relative(meeting_time: str) -> str:
    """解析会议时间并返回相对时间标签，如 '14:30 · 2小时后'。"""
    dt = _parse_meeting_dt(meeting_time)
    if dt is None:
        return meeting_time.strip() if meeting_time else ""

    from datetime import datetime

    now = datetime.now(LOCAL_TIMEZONE)
    delta = dt - now
    time_str = dt.strftime("%H:%M")

    if delta.total_seconds() < 0:
        hours_ago = abs(delta.total_seconds()) / 3600
        if hours_ago < 0.5:
            return f"{time_str} · 正在进行"
        elif hours_ago < 24:
            return f"{time_str} · {int(hours_ago)}小时前"
        else:
            return f"{time_str} · {int(hours_ago / 24)}天前"
    else:
        hours_left = delta.total_seconds() / 3600
        if hours_left < 1:
            return f"{time_str} · {int(delta.total_seconds() // 60)}分钟后"
        elif hours_left < 24:
            return f"{time_str} · {int(hours_left)}小时后"
        else:
            days_left = hours_left / 24
            if days_left < 2:
                return f"{time_str} · 明天"
            else:
                return f"{time_str} · {int(days_left)}天后"


def email_meta_text(row: dict) -> str:
    """生成邮件的元信息文本（发件人 + 时间）。"""
    sender = row.get("sender") or "未知发件人"
    received_at = format_email_time(row.get("received_at"))
    time_part = f" · {received_at}" if received_at else ""
    return f"{sender}{time_part}"


def render_sender_summary(row: dict, on_click=None):
    """渲染邮件的发件人和摘要信息行。"""
    summary = row.get("summary") or "无摘要"
    tone_class = "text-gray-500" if row.get("is_read") else "text-gray-700"
    with ui.column().classes("w-full gap-0") as container:
        ui.label(email_meta_text(row)).classes(f"text-xs {tone_class} truncate w-full")
        ui.label(summary).classes(f"text-sm {tone_class} truncate w-full")
    if on_click:
        container.classes("cursor-pointer")
        container.on("click", lambda: on_click(row))
    return container


def render_clickable_label(text: str, classes: str, row: dict, on_click=None):
    """渲染一个可点击的文本标签。"""
    label = ui.label(text).classes(classes)
    if on_click:
        label.classes("cursor-pointer")
        label.on("click", lambda: on_click(row))
    return label


def stop_card_click(element):
    """阻止事件冒泡到外层卡片（用于卡片内的按钮等交互元素）。"""
    element.on("click", js_handler="(event) => event.stopPropagation()")
    return element


def mail_card_classes(row: dict, clickable: bool = False) -> str:
    """根据邮件状态生成卡片的 CSS 类名。"""
    read_class = "mail-card-read" if row.get("is_read") else "mail-card-unread"
    cursor_class = "cursor-pointer" if clickable else ""
    return f"mail-card {read_class} w-full {cursor_class}".strip()


def mail_subject_classes(row: dict) -> str:
    """根据邮件已读状态生成主题的 CSS 类名（已读变细，未读加粗）。"""
    weight_class = "font-medium text-gray-600" if row.get("is_read") else "font-bold"
    return f"text-lg {weight_class} flex-1 min-w-0 truncate cursor-pointer"


def analyze_rows(rows):
    """对邮件列表逐封进行 AI 分析并更新数据库。"""
    analyzed = 0
    for row in rows:
        analysis = analyze_email(row["subject"] or "", row["body"] or "")
        update_email_analysis(row["id"], analysis)
        analyzed += 1
    return analyzed


def sync_and_analyze_today(limit=20):
    """同步新邮件并对今天需要分析的邮件补跑 AI 分析。"""
    synced = sync_emails(limit=limit)
    rows = list_emails_needing_analysis_on_date()
    analyzed = analyze_rows(rows)
    return synced, analyzed


async def run_home_background_sync(sync_status):
    """首页后台同步任务，在页面加载后异步执行。"""
    sync_status.text = "已触发后台同步和分析..."
    try:
        count, analyzed = await asyncio.to_thread(sync_and_analyze_today, limit=20)
    except Exception as exc:
        sync_status.text = f"后台同步或分析失败：{exc}"
        sync_status.classes("text-red-700")
        return

    sync_status.text = f"后台同步完成：新增 {count} 封，补分析 {analyzed} 封"


@ui.page("/")
async def home_page():
    """首页仪表盘页面 — 今日邮件简报、重点邮件、会议时间线、风险警示。"""
    apply_style()

    sync_btn_holder = [None]

    async def do_sync():
        """手动同步按钮回调。"""
        if sync_btn_holder[0]:
            sync_btn_holder[0].props(add="loading")
        try:
            count, analyzed = await asyncio.to_thread(sync_and_analyze_today, limit=20)
        except Exception as exc:
            ui.notify(f"同步或分析失败：{exc}", type="negative")
            if sync_btn_holder[0]:
                sync_btn_holder[0].props(remove="loading")
            return

        ui.notify(f"同步完成：新增 {count} 封，补分析 {analyzed} 封")
        ui.navigate.reload()

    sync_btn_holder[0] = render_header("home", do_sync)
    sync_status = ui.label("已触发后台同步和分析...").classes("px-5 py-2 text-sm text-gray-600")
    asyncio.create_task(run_home_background_sync(sync_status))

    with ui.row().classes("w-full h-[calc(100vh-6.5rem)] no-wrap"):
        # 按条件筛选今日邮件
        today_rows = list_emails_on_date()
        high_rows = [row for row in today_rows if row.get("priority") == "高"]
        meeting_rows = list_meeting_emails_on_date()
        meeting_timeline_rows = [row for row in meeting_rows if row.get("meeting_time")]
        reply_rows = [row for row in today_rows if row.get("category") == "待我回复"]
        risk_rows = [row for row in today_rows if row.get("category") == "风险警示"]
        unread_rows = [row for row in today_rows if not row.get("is_read")]
        # 重点关注邮件：高优先级 + 待回复 + 风险 + 会议
        focus_rows = [
            row for row in today_rows
            if row in high_rows or row in reply_rows or row in risk_rows or row in meeting_rows
        ][:8]

        category_counts = {}
        for row in today_rows:
            category = row.get("category") or "未分类"
            category_counts[category] = category_counts.get(category, 0) + 1

        # 左侧：仪表盘主内容区
        with ui.column().classes("flex-1 h-full p-4 overflow-auto"):
            ui.label("今日邮件简报").classes("text-2xl gold-title")
            ui.label("完全离线、安全、智能的邮件系统").classes("text-sm text-gray-500 mb-3")

            # 统计卡片行
            with ui.row().classes("w-full gap-3"):
                for title, value, filter_key in [
                    ("今日邮件", len(today_rows), "all"),
                    ("高优先级", len(high_rows), "high"),
                    ("待回复", len(reply_rows), "reply"),
                    ("会议邀约", len(meeting_rows), "meeting"),
                    ("风险警示", len(risk_rows), "risk"),
                    ("未读", len(unread_rows), "unread"),
                ]:
                    with ui.card().classes("panel min-w-[130px] p-3 cursor-pointer").on(
                        "click",
                        lambda _, key=filter_key: ui.navigate.to(dashboard_filter_url(key)),
                    ):
                        ui.label(str(value)).classes("text-3xl gold-title")
                        ui.label(title).classes("text-sm text-gray-600")

            # 每日摘要文本
            with ui.card().classes("panel w-full p-4 mt-4"):
                if today_rows:
                    summary = (
                        f"今天共收到 {len(today_rows)} 封邮件，"
                        f"其中 {len(high_rows)} 封高优先级，{len(reply_rows)} 封建议回复，"
                        f"{len(meeting_rows)} 封会议相关，{len(risk_rows)} 封风险警示。"
                    )
                else:
                    summary = "今天暂未同步到邮件。"
                ui.label(summary).classes("text-base")

            # 重点关注邮件列表
            ui.label("今日重点").classes("text-xl gold-title mt-5")
            if focus_rows:
                for row in focus_rows:
                    with ui.card().classes(mail_card_classes(row)):
                        with ui.row().classes("items-center justify-between w-full"):
                            ui.label(row["subject"] or "无主题").classes(mail_subject_classes(row))
                            with ui.row():
                                render_category_badge(row.get("category"))
                                render_priority_badge(row.get("priority"))
                        render_sender_summary(row)
                        if row.get("suggested_action"):
                            ui.label(f"建议：{row['suggested_action']}").classes("text-sm text-amber-900")
            else:
                ui.label("暂无需要重点关注的邮件。").classes("text-sm text-gray-500")

            # 分类分布标签
            ui.label("分类分布").classes("text-xl gold-title mt-5")
            with ui.row().classes("gap-2"):
                for category, count in sorted(category_counts.items(), key=lambda item: item[1], reverse=True):
                    render_category_badge(f"{category} {count}")

        # 右侧：会议时间线面板
        with ui.column().classes("w-[380px] h-full p-4 overflow-auto"):
            ui.label("今日会议时间线").classes("text-xl gold-title mb-3")
            if meeting_timeline_rows:
                sorted_meetings = sorted(
                    meeting_timeline_rows,
                    key=lambda r: r.get("meeting_time") or "",
                )
                upcoming, past = _split_meetings(sorted_meetings)

                home_edit_row = {"value": None}

                def open_home_meeting_edit(row):
                    """打开首页会议编辑对话框。"""
                    home_edit_row["value"] = row
                    home_edit_time.value = row.get("meeting_time") or ""
                    home_edit_location.value = row.get("meeting_location") or ""
                    home_edit_dialog.open()

                async def save_home_meeting_edit():
                    """保存首页会议编辑结果。"""
                    row = home_edit_row["value"]
                    if not row:
                        return
                    await asyncio.to_thread(
                        update_email_meeting,
                        row["id"],
                        home_edit_time.value or "",
                        home_edit_location.value or "",
                    )
                    home_edit_dialog.close()
                    ui.notify("会议信息已更新")
                    ui.navigate.reload()

                # 会议信息编辑对话框
                with ui.dialog() as home_edit_dialog, ui.card().classes("panel w-[420px] p-4"):
                    ui.label("编辑会议信息").classes("text-lg gold-title mb-3")
                    home_edit_time = ui.input(
                        "会议时间", placeholder="ISO 格式或自然语言"
                    ).props("outlined").classes("w-full")
                    home_edit_location = ui.input(
                        "会议地点", placeholder="会议室、链接等"
                    ).props("outlined").classes("w-full")
                    with ui.row().classes("justify-end w-full mt-3"):
                        ui.button("取消", on_click=home_edit_dialog.close).props("flat")
                        ui.button("保存", on_click=save_home_meeting_edit)

                def _home_timeline_item(row):
                    """渲染首页时间线中的一个会议项。"""
                    time_label = format_meeting_relative(row.get("meeting_time") or "")
                    with ui.row().classes("timeline-item items-start gap-2 no-wrap w-full"):
                        with ui.column().classes("min-w-0 flex-1 gap-0"):
                            with ui.row().classes("items-center gap-1"):
                                if time_label:
                                    ui.label(time_label).classes("timeline-time")
                                ui.button(icon="edit", on_click=lambda r=row: open_home_meeting_edit(r)).props("flat dense size=xs")
                            ui.label(row["subject"] or "会议").classes("timeline-subject truncate")
                            if row.get("meeting_location"):
                                ui.label(row["meeting_location"]).classes("timeline-location truncate")

                # 即将进行的会议
                if upcoming:
                    with ui.column().classes("meeting-timeline w-full"):
                        for row in upcoming:
                            _home_timeline_item(row)

                # 已结束的会议（可折叠）
                if past:
                    if not upcoming:
                        with ui.column().classes("meeting-timeline w-full"):
                            for row in past:
                                _home_timeline_item(row)
                    else:
                        past_container = ui.column()
                        past_container.set_visibility(False)
                        with past_container:
                            with ui.column().classes("meeting-timeline w-full mt-3"):
                                for row in past:
                                    _home_timeline_item(row)

                        def toggle_past():
                            show = not past_container.visible
                            past_container.set_visibility(show)
                            past_btn.set_text(
                                f"{len(past)} 场已结束 {'▲' if show else '▼'}"
                            )

                        past_btn = ui.button(
                            f"{len(past)} 场已结束 ▼", on_click=toggle_past
                        ).props("flat dense size=sm").classes("mt-1")
            else:
                ui.label("今天暂无会议邀约。").classes("text-sm text-gray-500")

            ui.separator().classes("my-4")
            ui.label("风险与异常").classes("text-xl gold-title")
            if risk_rows:
                for row in risk_rows[:5]:
                    with ui.card().classes("panel w-full p-3 mb-2"):
                        ui.label(row["subject"] or "风险邮件").classes("font-bold")
                        ui.label(row["summary"]).classes("text-sm")
            else:
                ui.label("暂未发现风险警示邮件。").classes("text-sm text-gray-500")


@ui.page("/mail")
def index_page(request: Request):
    """邮件工作台页面 — 左侧分类导航、中间邮件列表、右侧回复助手和会议时间线。"""
    apply_style()
    categories = get_categories()
    # 从 URL 参数中获取初始筛选条件
    initial_scope = request.query_params.get("scope")
    initial_filter = request.query_params.get("filter")
    if initial_filter not in DASHBOARD_FILTERS:
        initial_scope = None
        initial_filter = None

    # 页面状态（使用字典包装以实现闭包内的可变引用）
    selected_category = {"value": None}
    selected_scope = {"value": initial_scope if initial_scope == "today" else None}
    selected_filter = {"value": initial_filter}
    selected_email = {"value": None}
    selected_template_category = {"value": None}

    sync_btn_holder = [None]

    async def do_sync():
        """邮件工作台的同步按钮回调。"""
        if sync_btn_holder[0]:
            sync_btn_holder[0].props(add="loading")
        ui.notify("开始同步并补齐今日 AI 分析")
        try:
            count, analyzed = await asyncio.to_thread(sync_and_analyze_today, limit=20)
        except Exception as exc:
            ui.notify(f"同步或分析失败：{exc}", type="negative")
            if sync_btn_holder[0]:
                sync_btn_holder[0].props(remove="loading")
            return

        ui.notify(f"同步完成：新增 {count} 封，补分析 {analyzed} 封")
        if sync_btn_holder[0]:
            sync_btn_holder[0].props(remove="loading")
        render_email_list()
        render_meetings()

    sync_btn_holder[0] = render_header("mail", do_sync)

    with ui.row().classes("w-full h-[calc(100vh-4rem)] no-wrap"):
        # 左侧：分类导航栏
        with ui.column().classes("side w-64 h-full overflow-auto p-4 gap-1") as side_area:
            _nav_rows = {}
            _nav_badges = {}

            def choose_category(cat):
                """选择分类后刷新邮件列表。"""
                selected_category["value"] = cat
                selected_scope["value"] = None
                selected_filter["value"] = None
                update_sidebar_state()
                render_email_list()

            def make_nav_button(label, category, icon):
                """创建分类导航按钮项（含未读标记）。"""
                with ui.row().classes(
                    "category-nav-item items-center justify-between no-wrap"
                ).on("click", lambda c=category: choose_category(c), args=[]) as row:
                    with ui.row().classes("items-center gap-2 min-w-0 no-wrap"):
                        ui.icon(icon).classes("category-nav-icon shrink-0")
                        ui.label(label).classes("category-nav-label truncate")
                    badge = ui.badge("0", color="white").classes("unread-count-badge shrink-0")
                    badge.set_visibility(False)
                _nav_rows[category] = row
                _nav_badges[category] = badge

            def build_sidebar():
                """构建侧边栏的导航项。"""
                side_area.clear()
                _nav_rows.clear()
                _nav_badges.clear()
                with side_area:
                    ui.label("邮件分类").classes("side-title text-base px-2 mb-0")
                    ui.label("按 AI 分类快速筛选").classes("side-caption text-xs px-2 mb-3")
                    make_nav_button("全部邮件", None, "inbox")
                    ui.separator().classes("my-3")
                    for cat in categories:
                        make_nav_button(cat, cat, "label")

            def update_sidebar_state():
                """更新侧边栏：刷新未读计数和高亮当前选中项。"""
                total_unread, category_unread = unread_counts_by_category(list_emails())
                for cat, row in _nav_rows.items():
                    badge = _nav_badges.get(cat)
                    if badge:
                        count = total_unread if cat is None else category_unread.get(cat, 0)
                        if count > 0:
                            badge.set_text(str(count))
                            badge.set_visibility(True)
                        else:
                            badge.set_visibility(False)
                    is_active = (
                        selected_scope["value"] is None
                        and selected_filter["value"] is None
                        and selected_category["value"] == cat
                    )
                    if is_active:
                        row.classes(add="category-nav-item-active")
                    else:
                        row.classes(remove="category-nav-item-active")

            build_sidebar()
            update_sidebar_state()

        # 中间：邮件列表区域
        with ui.column().classes("flex-1 h-full p-4 overflow-auto"):
            page_title = ui.label("全部邮件").classes("text-xl gold-title mb-2")
            mail_area = ui.column().classes("w-full")

        # 右侧：回复助手 + 会议时间线面板
        with ui.column().classes("w-[440px] h-full p-4 overflow-auto"):
            with ui.column().classes("w-full") as reply_panel:
                reply_panel.visible = False
                ui.label("AI 回复助手").classes("text-xl gold-title")

                reply_subject = ui.label("请选择一封邮件").classes("text-sm text-gray-500 mb-2")
                reply_received_at = ui.label("").classes("text-xs text-gray-500 mb-2")

                body_viewer = ui.textarea(
                    label="邮件正文与附件",
                    placeholder="点击邮件后显示正文和可读取附件内容"
                ).classes("w-full").props("rows=8 outlined readonly")

                ui.label("附件").classes("text-sm font-medium text-gray-600")
                attachment_area = ui.column().classes("w-full gap-1 mb-2")

                reply_editor = ui.textarea(
                    label="回复草稿",
                    placeholder='点击邮件的"回复"后自动生成'
                ).classes("w-full").props("rows=9 outlined")

                async def send_current_reply():
                    """发送当前邮件回复。"""
                    row = selected_email["value"]
                    draft = reply_editor.value or ""
                    if not row:
                        ui.notify("请先选择一封邮件", type="warning")
                        return
                    if not draft.strip():
                        ui.notify("回复草稿不能为空", type="warning")
                        return

                    send_dialog.close()
                    try:
                        sent = await asyncio.to_thread(send_reply, row, draft)
                    except Exception as exc:
                        ui.notify(f"发送失败：{exc}", type="negative")
                        return

                    ui.notify(f"回复已发送给 {sent['to']}")

                # 发送确认对话框
                with ui.dialog() as send_dialog, ui.card().classes("panel w-[420px] p-4"):
                    ui.label("确认发送回复").classes("text-lg gold-title")
                    send_confirm_text = ui.label("").classes("text-sm text-gray-600")
                    with ui.row().classes("justify-end w-full"):
                        ui.button("取消", on_click=send_dialog.close).props("flat")
                        ui.button("确认发送", on_click=send_current_reply)

                def confirm_send_reply():
                    """打开发送确认对话框。"""
                    row = selected_email["value"]
                    if not row:
                        ui.notify("请先选择一封邮件", type="warning")
                        return
                    send_confirm_text.text = (
                        f"将向 {row.get('sender') or '未知发件人'} 发送当前回复草稿。"
                    )
                    send_dialog.open()

                with ui.row().classes("justify-end w-full"):
                    ui.button("发送回复", on_click=confirm_send_reply)

                ui.separator().classes("my-4")

                ui.label("分类模板").classes("text-lg gold-title")

                template_editor = ui.textarea(
                    label="Markdown 模板",
                    placeholder="这里展示当前分类的 md 模板"
                ).classes("w-full").props("rows=9 outlined")

                def save_current_template():
                    """保存当前编辑的模板。"""
                    category = selected_template_category["value"]
                    if not category:
                        ui.notify("请先选择一封邮件", type="warning")
                        return

                    save_template(category, template_editor.value or "")
                    ui.notify(f"已保存 {category} 模板")

                async def suggest_current_template():
                    """请求 AI 优化当前模板。"""
                    row = selected_email["value"]
                    category = selected_template_category["value"]

                    if not row or not category:
                        ui.notify("请先选择一封邮件", type="warning")
                        return

                    content = await asyncio.to_thread(
                        suggest_template,
                        category=category,
                        current_template=template_editor.value or "",
                        sample_summary=row.get("summary", ""),
                    )

                    if content:
                        template_editor.value = content
                        ui.notify("AI 已生成优化模板，可检查后保存")

                with ui.row():
                    ui.button("保存模板", on_click=save_current_template)
                    ui.button("AI 优化模板", on_click=suggest_current_template)

            ui.separator().classes("my-4")

            ui.label("所有会议时间线").classes("text-lg gold-title")
            meeting_area = ui.column().classes("w-full")

    # --- 邮件工作台的核心交互函数 ---

    def open_reply(row):
        """打开邮件回复面板：标记已读、加载模板并渲染回复草稿。"""
        if not row.get("is_read"):
            update_email_status(row["id"], is_read=1)
            row = get_email(row["id"]) or row
            update_sidebar_state()
            render_email_list()

        reply_panel.visible = True
        selected_email["value"] = row
        category = row["category"]
        selected_template_category["value"] = category

        raw_template = get_template(category)
        draft = render_template(raw_template, row)

        reply_subject.text = f"回复：{row['subject'] or '无主题'}"
        received_at = format_email_time(row.get("received_at"))
        reply_received_at.text = f"接收时间：{received_at}" if received_at else ""
        body_viewer.value = row.get("body") or "无正文或附件内容"

        # 加载附件列表
        attachment_area.clear()
        attachments = list_email_attachments(row["id"])
        with attachment_area:
            if attachments:
                for attachment in attachments:
                    url = f"/api/emails/{row['id']}/attachments/{attachment['id']}"
                    with ui.row().classes("items-center justify-between w-full no-wrap"):
                        ui.label(attachment["filename"]).classes("text-sm truncate")
                        ui.button(icon="download",on_click=lambda u=url: ui.navigate.to(u)).props(f'flat dense round href="{url}"')
            else:
                ui.label("无附件").classes("text-xs text-gray-500")
        reply_editor.value = draft
        template_editor.value = raw_template

    def toggle_read(row):
        """切换邮件已读/未读状态。"""
        update_email_status(row["id"], is_read=0 if row.get("is_read") else 1)
        update_sidebar_state()
        render_email_list()

    def delete_mail(row):
        """软删除邮件。"""
        update_email_status(row["id"], is_deleted=1)
        update_sidebar_state()
        render_email_list()
        render_meetings()

    # 正在 AI 分析的邮件 ID 集合（用于显示加载状态）
    analyzing_ids = set()

    async def analyze_mail(row):
        """对单封邮件执行 AI 分析。"""
        analyzing_ids.add(row["id"])
        render_email_list()
        try:
            analysis = await asyncio.to_thread(
                analyze_email,
                row["subject"] or "",
                row["body"] or "",
            )
            await asyncio.to_thread(update_email_analysis, row["id"], analysis)
        except Exception as exc:
            analyzing_ids.discard(row["id"])
            try:
                ui.notify(f"AI 分析失败：{exc}", type="negative")
                render_email_list()
            except RuntimeError:
                pass
            return

        analyzing_ids.discard(row["id"])
        selected_email["value"] = get_email(row["id"])
        try:
            ui.notify("AI 分析完成")
            render_email_list()
            render_meetings()
        except RuntimeError:
            pass

    # 单击/双击防抖：单击→回复面板，双击→详情弹窗
    _click_pending = {}

    def render_email_list():
        """重新渲染邮件列表（根据当前筛选条件）。"""
        mail_area.clear()

        cat = selected_category["value"]
        scope = selected_scope["value"]
        filter_key = selected_filter["value"]
        if scope == "today" and filter_key:
            page_title.text = DASHBOARD_FILTERS.get(filter_key, "今日邮件")
        else:
            page_title.text = cat or "全部邮件"

        rows = list_filtered_emails(
            scope=scope,
            filter_key=filter_key,
            category=cat,
        )

        with mail_area:
            for row in rows:
                card_widget = ui.card().classes(mail_card_classes(row, clickable=True))

                def _debounced_click(r=row):
                    rid = r["id"]
                    if rid in _click_pending:
                        _click_pending[rid].cancel()
                        del _click_pending[rid]
                        return
                    task = asyncio.ensure_future(_wait_then_reply(r, rid))
                    _click_pending[rid] = task

                async def _wait_then_reply(r, rid):
                    await asyncio.sleep(0.25)
                    _click_pending.pop(rid, None)
                    open_reply(r)

                def _on_dblclick(r=row):
                    rid = r["id"]
                    task = _click_pending.pop(rid, None)
                    if task:
                        task.cancel()
                    open_email_detail(r)

                card_widget.on("click", lambda r=row: _debounced_click(r), args=[])
                card_widget.on("dblclick", lambda r=row: _on_dblclick(r), args=[])

                with card_widget:
                    with ui.row().classes("items-center justify-between w-full gap-2 no-wrap"):
                        ui.label(row["subject"] or "无主题").classes(
                            mail_subject_classes(row)
                        )
                        with ui.row().classes("items-center gap-1 no-wrap shrink-0"):
                            render_category_badge(row.get("category"))
                            render_priority_badge(row.get("priority"))
                            # AI 分析按钮（阻止冒泡）
                            with stop_card_click(ui.button(icon="auto_awesome", on_click=lambda r=row: analyze_mail(r)).props("flat dense round" + (" loading" if row["id"] in analyzing_ids else "")).classes("ai-analysis-button")):
                                ui.tooltip("AI 分析")
                            # 回复按钮（阻止冒泡）
                            with stop_card_click(ui.button(icon="reply", on_click=lambda r=row: open_reply(r)).props("flat dense round")):
                                ui.tooltip("回复")
                            # 已读/未读切换按钮
                            read_icon = "mark_email_unread" if row.get("is_read") else "done"
                            read_tooltip = "标为未读" if row.get("is_read") else "已读"
                            with stop_card_click(ui.button(icon=read_icon, on_click=lambda r=row: toggle_read(r)).props("flat dense round")):
                                ui.tooltip(read_tooltip)
                            # 删除按钮
                            with stop_card_click(ui.button(icon="delete", color="negative", on_click=lambda r=row: delete_mail(r)).props("flat dense round")):
                                ui.tooltip("删除")

                    render_sender_summary(row)

                    if row["meeting_time"]:
                        ui.label(f"会议时间：{row['meeting_time']}").classes("text-sm text-amber-800")

                    if row["suggested_action"]:
                        ui.label(f"建议：{row['suggested_action']}").classes("text-sm text-amber-900")

    # --- 会议时间线编辑功能 ---

    edit_meeting_row = {"value": None}

    def open_meeting_edit(row):
        """打开会议信息编辑对话框。"""
        edit_meeting_row["value"] = row
        edit_meeting_time.value = row.get("meeting_time") or ""
        edit_meeting_location.value = row.get("meeting_location") or ""
        edit_meeting_dialog.open()

    async def save_meeting_edit():
        """保存会议信息编辑结果。"""
        row = edit_meeting_row["value"]
        if not row:
            return
        await asyncio.to_thread(
            update_email_meeting,
            row["id"],
            edit_meeting_time.value or "",
            edit_meeting_location.value or "",
        )
        row["meeting_time"] = edit_meeting_time.value
        row["meeting_location"] = edit_meeting_location.value
        edit_meeting_dialog.close()
        ui.notify("会议信息已更新")
        render_meetings()
        render_email_list()

    # 邮件详情弹窗对话框
    detail_dlg_toggle_btn = [None]
    detail_dlg_toggle_tt = [None]

    with ui.dialog() as detail_dialog, ui.card().classes("panel w-[680px] max-w-[95vw] p-0"):
        with ui.column().classes("w-full detail-dialog-wrap"):
            # 顶栏：全宽暗色标题区
            with ui.column().classes("detail-header w-full"):
                detail_dlg_subject = ui.label("").classes("detail-subject")
                with ui.row().classes("items-center gap-2 mt-2"):
                    detail_dlg_category = ui.badge("").classes("elegant-badge category-badge")
                    detail_dlg_priority = ui.badge("").classes("elegant-badge")

            # 中部：可滚动正文区
            with ui.column().classes("detail-body-scroll w-full"):
                with ui.column().classes("detail-meta-grid"):
                    with ui.row().classes("detail-meta-item"):
                        ui.label("发件人").classes("detail-meta-label")
                        detail_dlg_sender = ui.label("").classes("detail-meta-value")
                    with ui.row().classes("detail-meta-item"):
                        ui.label("时间").classes("detail-meta-label")
                        detail_dlg_time = ui.label("").classes("detail-meta-value")
                    with ui.row().classes("detail-meta-item"):
                        ui.label("收件人").classes("detail-meta-label")
                        detail_dlg_recipient = ui.label("").classes("detail-meta-value")
                    with ui.row().classes("detail-meta-item"):
                        ui.label("抄送").classes("detail-meta-label")
                        detail_dlg_cc = ui.label("").classes("detail-meta-value")

                ui.label("邮件正文").classes("detail-section-label")
                detail_dlg_body = ui.label("").classes("detail-body-box")

                with ui.column().classes("detail-ai-section") as detail_dlg_ai_wrap:
                    ui.label("AI 分析").classes("detail-section-label")
                    detail_dlg_summary = ui.label("").classes("detail-ai-summary")
                    detail_dlg_suggestion = ui.label("").classes("detail-ai-suggestion")
                    detail_dlg_meeting = ui.label("").classes("text-sm text-amber-800 mt-1")
                    detail_dlg_meeting.set_visibility(False)

                ui.label("附件").classes("detail-section-label")
                detail_dlg_attachments = ui.column().classes("w-full")

            # 底栏：固定操作按钮区
            with ui.row().classes("detail-footer w-full"):
                ui.button("回复", icon="reply", on_click=lambda: _close_detail_open_reply()).props("flat")
                detail_dlg_toggle_btn[0] = ui.button("标为已读", icon="done", on_click=lambda: _detail_toggle_read()).props("flat")
                with detail_dlg_toggle_btn[0]:
                    detail_dlg_toggle_tt[0] = ui.tooltip("标为已读")
                ui.button("AI 分析", icon="auto_awesome", on_click=lambda: _detail_analyze()).props("flat").classes("ai-analysis-button")
                ui.button("删除", icon="delete", color="negative", on_click=lambda: _detail_delete()).props("flat")

    detail_dlg_row = {"value": None}

    def _populate_detail(row):
        """填充邮件详情弹窗的各项数据。"""
        detail_dlg_row["value"] = row
        detail_dlg_subject.text = row["subject"] or "无主题"
        # 分类 & 优先级标签
        category = row.get("category") or "未分类"
        detail_dlg_category.text = category
        detail_dlg_category.set_visibility(True)
        priority = row.get("priority") or ""
        if priority:
            detail_dlg_priority.text = priority
            colors = {"高": "red", "中": "yellow", "低": "green"}
            detail_dlg_priority.props(f"color={colors.get(priority, 'grey')}")
            detail_dlg_priority.set_visibility(True)
        else:
            detail_dlg_priority.set_visibility(False)

        detail_dlg_sender.text = row.get("sender") or "未知"
        detail_dlg_time.text = format_email_time(row.get("received_at")) or "未知"
        detail_dlg_recipient.text = row.get("recipient") or "—"
        detail_dlg_cc.text = row.get("cc") or "—"
        detail_dlg_body.text = row.get("body") or "无正文"

        # 附件
        detail_dlg_attachments.clear()
        attachments = list_email_attachments(row["id"])
        with detail_dlg_attachments:
            if attachments:
                for att in attachments:
                    url = f"/api/emails/{row['id']}/attachments/{att['id']}"
                    with ui.row().classes("detail-attachment-row"):
                        ui.label(att["filename"]).classes("detail-attachment-name")
                        with ui.row().classes("items-center gap-2 no-wrap shrink-0"):
                            ui.label(_format_file_size(att.get("size"))).classes("detail-attachment-meta")
                            ui.button(icon="download", on_click=lambda u=url: ui.navigate.to(u)).props(f'flat dense round size=xs href="{url}"')
            else:
                ui.label("无附件").classes("text-xs text-gray-500")

        # AI 分析
        summary = row.get("summary") or ""
        if summary:
            detail_dlg_summary.text = f"摘要：{summary}"
            detail_dlg_summary.set_visibility(True)
        else:
            detail_dlg_summary.set_visibility(False)

        suggestion = row.get("suggested_action") or ""
        if suggestion:
            detail_dlg_suggestion.text = f"建议操作：{suggestion}"
            detail_dlg_suggestion.set_visibility(True)
        else:
            detail_dlg_suggestion.set_visibility(False)

        if row.get("meeting_time"):
            meeting_info = f"会议时间：{row['meeting_time']}"
            if row.get("meeting_location"):
                meeting_info += f" · 地点：{row['meeting_location']}"
            detail_dlg_meeting.text = meeting_info
            detail_dlg_meeting.set_visibility(True)
        else:
            detail_dlg_meeting.set_visibility(False)

        has_ai = bool(summary or suggestion or row.get("meeting_time"))
        detail_dlg_ai_wrap.set_visibility(has_ai)

        # 更新已读按钮
        is_read = row.get("is_read")
        btn = detail_dlg_toggle_btn[0]
        tt = detail_dlg_toggle_tt[0]
        if btn:
            btn.props(remove="done mark_email_unread")
            btn.props(add="mark_email_unread" if is_read else "done")
            btn.set_text("标为未读" if is_read else "标为已读")
        if tt:
            tt.text = "标为未读" if is_read else "标为已读"

    def _close_detail_open_reply():
        """关闭弹窗并打开右侧回复面板。"""
        row = detail_dlg_row["value"]
        detail_dialog.close()
        if row:
            open_reply(row)

    def _detail_toggle_read():
        """弹窗内切换已读/未读。"""
        row = detail_dlg_row["value"]
        if not row:
            return
        update_email_status(row["id"], is_read=0 if row.get("is_read") else 1)
        row["is_read"] = 0 if row.get("is_read") else 1
        new_row = get_email(row["id"])
        if new_row:
            detail_dlg_row["value"] = new_row
            _populate_detail(new_row)
        update_sidebar_state()
        render_email_list()

    async def _detail_analyze():
        """弹窗内触发 AI 分析。"""
        row = detail_dlg_row["value"]
        if row:
            await analyze_mail(row)
            new_row = get_email(row["id"])
            if new_row:
                _populate_detail(new_row)

    def _detail_delete():
        """弹窗内删除邮件。"""
        row = detail_dlg_row["value"]
        if row:
            detail_dialog.close()
            delete_mail(row)

    def open_email_detail(row):
        """打开邮件详情弹窗。"""
        _populate_detail(row)
        detail_dialog.open()

    def render_meetings():
        """重新渲染所有会议时间线。"""
        meeting_area.clear()
        rows = list_meeting_emails()
        sorted_rows = sorted(
            [r for r in rows if r.get("meeting_time")],
            key=lambda r: r.get("meeting_time") or "",
        )

        with meeting_area:
            if not sorted_rows:
                ui.label("暂无会议日程").classes("text-sm text-gray-500")
                return

            upcoming, past = _split_meetings(sorted_rows)

            def _render_meeting(row):
                """渲染时间线中的一个会议项。"""
                time_label = format_meeting_relative(row.get("meeting_time") or "")
                with ui.row().classes("timeline-item items-start gap-2 no-wrap w-full"):
                    with ui.column().classes("min-w-0 flex-1 gap-0"):
                        with ui.row().classes("items-center gap-1"):
                            if time_label:
                                ui.label(time_label).classes("timeline-time")
                            ui.button(icon="edit", on_click=lambda r=row: open_meeting_edit(r)).props("flat dense size=xs")
                        ui.label(row["subject"] or "会议").classes("timeline-subject truncate cursor-pointer").on("click", lambda r=row: open_reply(r), args=[])
                        if row.get("meeting_location"):
                            ui.label(row["meeting_location"]).classes("timeline-location truncate")
                        with ui.row().classes("gap-1 mt-1"):
                            ui.button("回复", on_click=lambda r=row: open_reply(r)).props("flat dense size=sm")

            # 即将进行的会议
            if upcoming:
                with ui.column().classes("meeting-timeline w-full"):
                    for row in upcoming:
                        _render_meeting(row)

            # 已结束的会议（可折叠）
            if past:
                if not upcoming:
                    with ui.column().classes("meeting-timeline w-full"):
                        for row in past:
                            _render_meeting(row)
                else:
                    past_container = ui.column()
                    past_container.set_visibility(False)
                    with past_container:
                        with ui.column().classes("meeting-timeline w-full mt-3"):
                            for row in past:
                                _render_meeting(row)

                    def toggle_past():
                        show = not past_container.visible
                        past_container.set_visibility(show)
                        past_btn.set_text(
                            f"{len(past)} 场已结束 {'▲' if show else '▼'}"
                        )

                    past_btn = ui.button(
                        f"{len(past)} 场已结束 ▼", on_click=toggle_past
                    ).props("flat dense size=sm")

    # 初始化渲染
    render_email_list()
    render_meetings()


@ui.page("/templates")
def templates_page():
    """模板管理页面 — 管理邮件分类、回复模板和分类识别提示词。"""
    apply_style()
    categories = get_categories()

    render_header("templates")

    with ui.column().classes("w-full h-[calc(100vh-4rem)] p-5 overflow-auto"):
        ui.label("回复模板管理").classes("text-2xl gold-title mb-4")

        # 分类管理区域
        ui.label("邮件分类").classes("text-lg gold-title")

        category_editor = ui.textarea(
            label="每行一个分类",
            value="\n".join(categories),
        ).classes("w-80").props("rows=8 outlined")

        def save_category_config():
            """保存分类配置。"""
            try:
                updated = save_categories(category_editor.value.splitlines())
                init_templates()
            except ValueError as exc:
                ui.notify(str(exc), type="negative")
                return

            selected.set_options(updated, value=updated[0])
            load()
            ui.notify("分类已保存，AI 分析会使用新的分类")

        ui.button("保存分类", on_click=save_category_config)

        ui.separator().classes("my-4")

        # 模板编辑区域
        selected = ui.select(
            categories,
            value=categories[0],
            label="分类",
        ).classes("w-80")

        editor = ui.textarea(
            label="Markdown 模板",
        ).classes("w-full").props("rows=22 outlined")

        def load():
            """加载当前选中分类的模板内容。"""
            editor.value = get_template(selected.value)

        def save():
            """保存当前模板。"""
            save_template(selected.value, editor.value or "")
            ui.notify("模板已保存")

        selected.on_value_change(lambda _: load())

        with ui.row():
            ui.button("保存模板", on_click=save)

        load()

        ui.separator().classes("my-4")

        # 分类识别提示词管理区域
        ui.label("分类识别提示词").classes("text-lg gold-title")
        ui.label(
            '为每个分类写一段提示词，告诉 AI 什么邮件应该归入该分类。'
            '例如：「来自 lichengqun@outlook.com 的邮件归入此分类」「包含"例会"关键词的邮件归入会议邀约」'
        ).classes("text-sm text-gray-500 mb-2")

        all_prompts = get_category_prompts()

        prompt_selected = ui.select(
            categories,
            value=categories[0],
            label="分类",
        ).classes("w-80")

        prompt_editor = ui.textarea(
            label="分类提示词",
            placeholder="描述 AI 如何识别这类邮件，比如发件人规则、关键词、邮件特征等",
        ).classes("w-full").props("rows=6 outlined")

        def load_prompt():
            """加载当前分类的识别提示词。"""
            prompt_editor.value = all_prompts.get(prompt_selected.value, "")

        def save_prompt():
            """保存当前分类的识别提示词。"""
            save_category_prompt(prompt_selected.value, prompt_editor.value or "")
            all_prompts[prompt_selected.value] = prompt_editor.value or ""
            ui.notify(f"「{prompt_selected.value}」提示词已保存，后续 AI 分析会参考")

        prompt_selected.on_value_change(lambda _: load_prompt())

        with ui.row():
            ui.button("保存提示词", on_click=save_prompt)

        load_prompt()
