"""
POP3 邮件同步模块
负责从邮件服务器拉取邮件、解析邮件内容（正文 + 附件）、调用 AI 分析并存入数据库。
"""

import contextlib
import email
import poplib
from email.header import decode_header
from html.parser import HTMLParser
from pathlib import Path
import re

from config import DATA_DIR, POP3_HOST, POP3_USER, POP3_PASS
from services.ai_service import analyze_email
from database import email_exists, insert_email, insert_email_attachments


# 附件文本提取限制（避免超大附件导致 AI 分析的提示词过长）
MAX_ATTACHMENT_TEXT_CHARS = 6000
MAX_TOTAL_ATTACHMENT_TEXT_CHARS = 12000
ATTACHMENT_DIR = DATA_DIR / "attachments"
# 可直接读取文本内容的附件 MIME 类型
READABLE_ATTACHMENT_TYPES = {
    "application/json",
    "application/xml",
    "text/csv",
    "text/markdown",
    "text/plain",
}


class _HTMLTextExtractor(HTMLParser):
    """从 HTML 中提取纯文本内容。"""

    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        text = data.strip()
        if text:
            self.parts.append(text)

    def text(self):
        return "\n".join(self.parts)


def decode_text(value):
    """解码邮件头中的编码文本（如 =?UTF-8?B?...?=）。"""
    if not value:
        return ""

    parts = decode_header(value)
    result = ""

    for text, charset in parts:
        if isinstance(text, bytes):
            result += text.decode(charset or "utf-8", errors="ignore")
        else:
            result += text

    return result


def _attachment_filename(part):
    """获取附件文件名。"""
    return decode_text(part.get_filename()) or "未命名附件"


def _is_attachment_part(part):
    """判断邮件部件是否为附件。"""
    content_disposition = str(part.get("Content-Disposition", ""))
    return "attachment" in content_disposition or bool(part.get_filename())


def _safe_filename(filename: str) -> str:
    """生成安全的文件名，移除非法字符和路径。"""
    name = Path(filename).name.strip() or "未命名附件"
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name)
    name = name.rstrip(" .")
    return name or "未命名附件"


def _decode_part_payload(part):
    """解码邮件部件的载荷为字符串。"""
    payload = part.get_payload(decode=True)
    if not payload:
        return ""
    return payload.decode(part.get_content_charset() or "utf-8", errors="ignore")


def _html_to_text(value: str) -> str:
    """将 HTML 内容转换为纯文本。"""
    parser = _HTMLTextExtractor()
    parser.feed(value)
    return parser.text()


def extract_attachment_texts(msg):
    """从邮件中提取所有可读附件的文本内容（用于 AI 分析）。"""
    attachments = []
    total_chars = 0

    for part in msg.walk():
        filename = _attachment_filename(part)
        if not _is_attachment_part(part):
            continue

        content_type = part.get_content_type()
        # HTML 附件先转纯文本
        if content_type == "text/html":
            text = _html_to_text(_decode_part_payload(part))
        elif content_type.startswith("text/") or content_type in READABLE_ATTACHMENT_TYPES:
            text = _decode_part_payload(part)
        else:
            text = f"暂不支持读取此类型附件：{content_type}"

        text = text.strip()
        if not text:
            continue

        # 控制总字符数，避免超出 AI 上下文
        remaining_chars = MAX_TOTAL_ATTACHMENT_TEXT_CHARS - total_chars
        if remaining_chars <= 0:
            break

        clipped = text[:min(MAX_ATTACHMENT_TEXT_CHARS, remaining_chars)]
        total_chars += len(clipped)
        attachments.append(f"附件：{filename}\n{clipped}")

    return attachments


def save_original_attachments(uid: str, msg):
    """保存邮件原始附件到本地文件系统（用于下载）。"""
    attachments = []
    target_dir = ATTACHMENT_DIR / _safe_filename(uid)
    used_names = set()

    for part in msg.walk():
        if not _is_attachment_part(part):
            continue

        payload = part.get_payload(decode=True)
        if not payload:
            continue

        filename = _safe_filename(_attachment_filename(part))
        # 处理同名文件
        stem = Path(filename).stem or "attachment"
        suffix = Path(filename).suffix
        candidate = filename
        index = 2
        while candidate in used_names:
            candidate = f"{stem}-{index}{suffix}"
            index += 1

        used_names.add(candidate)
        target_dir.mkdir(parents=True, exist_ok=True)
        path = target_dir / candidate
        path.write_bytes(payload)
        attachments.append({
            "filename": candidate,
            "content_type": part.get_content_type(),
            "path": str(path),
            "size": len(payload),
        })

    return attachments


def extract_body(msg):
    """从邮件中提取正文（优先 text/plain，其次 text/html）。"""
    if msg.is_multipart():
        html_fallback = None
        for part in msg.walk():
            content_type = part.get_content_type()
            content_disposition = str(part.get("Content-Disposition", ""))

            if content_type == "text/plain" and "attachment" not in content_disposition:
                payload = part.get_payload(decode=True)
                if payload:
                    return payload.decode(
                        part.get_content_charset() or "utf-8",
                        errors="ignore",
                    )
            if content_type == "text/html" and "attachment" not in content_disposition:
                if html_fallback is None:
                    payload = part.get_payload(decode=True)
                    if payload:
                        html_fallback = payload.decode(
                            part.get_content_charset() or "utf-8",
                            errors="ignore",
                        )

        if html_fallback:
            return _html_to_text(html_fallback)

    payload = msg.get_payload(decode=True)
    if payload:
        raw = payload.decode(msg.get_content_charset() or "utf-8", errors="ignore")
        content_type = msg.get_content_type()
        if content_type == "text/html":
            return _html_to_text(raw)
        return raw

    return ""


def combine_body_and_attachments(body, attachment_texts):
    """将邮件正文和附件文本合并为一段完整内容（供 AI 分析使用）。"""
    if not attachment_texts:
        return body

    sections = [body.strip(), "附件内容：", *attachment_texts]
    return "\n\n".join(section for section in sections if section)


def _parse_email_record(uid, raw):
    """解析原始邮件数据，提取 uid、发件人、主题、正文和附件。"""
    msg = email.message_from_bytes(raw)
    body = extract_body(msg)
    attachment_texts = extract_attachment_texts(msg)
    attachments = save_original_attachments(uid, msg)

    return {
        "uid": uid,
        "sender": decode_text(msg.get("From")),
        "recipient": decode_text(msg.get("To")),
        "cc": decode_text(msg.get("Cc")),
        "subject": decode_text(msg.get("Subject")),
        "received_at": msg.get("Date", ""),
        "body": combine_body_and_attachments(body, attachment_texts),
        "attachments": attachments,
    }


def sync_emails(limit=20):
    """同步邮件：从 POP3 服务器拉取最近 limit 封新邮件，AI 分析后存入数据库。"""
    records = []
    mail = poplib.POP3(POP3_HOST)
    try:
        # POP3 登录
        try:
            mail.user(POP3_USER)
            mail.pass_(POP3_PASS)
        except poplib.error_proto as exc:
            raise RuntimeError(f"POP3 login failed: {exc}") from exc

        # 获取邮件 UID 列表
        try:
            _, uid_lines, _ = mail.uidl()
        except poplib.error_proto as exc:
            raise RuntimeError(f"POP3 uidl failed: {exc}") from exc

        # 只处理最近 limit 封邮件
        for line in uid_lines[-limit:]:
            parts = line.decode("utf-8", errors="ignore").split(maxsplit=1)
            if len(parts) != 2:
                continue

            message_number, uid = parts
            # 跳过已存在的邮件
            if email_exists(uid):
                continue

            try:
                _, lines, _ = mail.retr(message_number)
            except poplib.error_proto as exc:
                raise RuntimeError(f"POP3 retr failed for message {message_number!r}: {exc}") from exc

            raw = b"\r\n".join(lines)
            records.append(_parse_email_record(uid, raw))
    finally:
        with contextlib.suppress(poplib.error_proto, OSError):
            mail.quit()

    count = 0

    # 对每封新邮件进行 AI 分析并入库
    for record in records:
        ai = analyze_email(record["subject"], record["body"])

        insert_email({
            "uid": record["uid"],
            "sender": record["sender"],
            "recipient": record.get("recipient", ""),
            "cc": record.get("cc", ""),
            "subject": record["subject"],
            "body": record["body"],
            "received_at": record["received_at"],
            "category": ai["category"],
            "summary": ai["summary"],
            "priority": ai["priority"],
            "meeting_time": ai.get("meeting_time", ""),
            "meeting_location": ai.get("meeting_location", ""),
            "suggested_action": ai.get("suggested_action", ""),
        })
        insert_email_attachments(record["uid"], record.get("attachments", []))

        count += 1

    return count
