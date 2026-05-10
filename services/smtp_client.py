"""
SMTP 邮件发送模块
负责构建回复邮件并通过 SMTP_SSL 发送。
"""

import smtplib
from email.message import EmailMessage
from email.utils import parseaddr

from config import SMTP_FROM, SMTP_HOST, SMTP_PASS, SMTP_PORT, SMTP_USER


def _reply_subject(subject: str | None) -> str:
    """生成回复邮件主题，自动添加 Re: 前缀。"""
    clean_subject = (subject or "无主题").strip() or "无主题"
    if clean_subject.lower().startswith("re:"):
        return clean_subject
    return f"Re: {clean_subject}"


def _recipient_from_sender(sender: str | None) -> str:
    """从原始邮件发件人字段中提取回复地址。"""
    name, address = parseaddr(sender or "")
    if not address:
        raise ValueError("无法从发件人中解析回复地址")
    return address


def _require_smtp_config():
    """检查 SMTP 必要配置是否都已设置。"""
    missing = [
        name for name, value in {
            "SMTP_HOST": SMTP_HOST,
            "SMTP_USER": SMTP_USER,
            "SMTP_PASS": SMTP_PASS,
            "SMTP_FROM": SMTP_FROM,
        }.items()
        if not value
    ]
    if missing:
        raise RuntimeError(f"缺少 SMTP 配置：{', '.join(missing)}")


def build_reply_message(email_data: dict, body: str) -> EmailMessage:
    """构建回复邮件对象，包含收件人、主题和正文。"""
    if not (body or "").strip():
        raise ValueError("回复内容不能为空")

    recipient = _recipient_from_sender(email_data.get("sender"))
    message = EmailMessage()
    message["From"] = SMTP_FROM
    message["To"] = recipient
    message["Subject"] = _reply_subject(email_data.get("subject"))
    message.set_content(body.strip())
    return message


def send_reply(email_data: dict, body: str) -> dict:
    """发送回复邮件并返回发送结果。"""
    _require_smtp_config()
    message = build_reply_message(email_data, body)

    with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT) as smtp:
        smtp.login(SMTP_USER, SMTP_PASS)
        smtp.send_message(message)

    return {
        "to": message["To"],
        "subject": message["Subject"],
    }
