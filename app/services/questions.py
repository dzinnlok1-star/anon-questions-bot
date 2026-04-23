"""Question-related helpers: text formatting, anon id, deep-links."""

from __future__ import annotations

import hashlib

from app.config import Settings
from app.db.models import Question, User


def build_share_link(settings: Settings, user: User) -> str:
    """Личная ссылка для сбора анонимных вопросов."""
    return f"{settings.share_link}?start=u{user.telegram_id}"


def anon_code_for(question: Question, settings: Settings) -> str:
    """Короткий анонимный код отправителя (стабильный), чтобы разные вопросы
    одного пользователя группировались визуально.
    """
    raw = f"{question.sender_id}:secret".encode()
    h = hashlib.sha256(raw).hexdigest()
    return h[: max(3, settings.anon_id_length)].upper()


def format_question_for_recipient(
    question: Question,
    sender: User,
    recipient: User,
    settings: Settings,
    *,
    revealed: bool | None = None,
) -> str:
    is_revealed = question.is_revealed if revealed is None else revealed
    anon = anon_code_for(question, settings)
    text = question.text.strip()
    lines: list[str] = [
        f"💬 <b>Новый анонимный вопрос</b>  <code>#{question.id}</code>",
        "",
        text,
        "",
    ]
    if is_revealed:
        name = (sender.first_name or "").strip() or "пользователь"
        username = f"@{sender.username}" if sender.username else ""
        reveal_line = f"🔓 <b>Отправитель:</b> {name}"
        if username:
            reveal_line += f" · {username}"
        reveal_line += f" · <code>id {sender.telegram_id}</code>"
        lines.append(reveal_line)
    else:
        lines.append(f"🙈 Анонимно · код отправителя: <code>{anon}</code>")

    if not _has_no_ads_cached(recipient) and settings.ad_footer_enabled:
        lines.append("")
        lines.append(
            f"<i>Отправлено через @{settings.bot_username} — получи свою ссылку: /start</i>"
        )
    return "\n".join(lines)


def format_reply_for_sender(reply_text: str, question: Question) -> str:
    return (
        f"📩 <b>Получен ответ на твой вопрос</b>  <code>#{question.id}</code>\n"
        f"\n"
        f"<b>Твой вопрос был:</b>\n{question.text}\n"
        f"\n"
        f"<b>Ответ:</b>\n{reply_text}"
    )


def _has_no_ads_cached(user: User) -> bool:
    # Локальный утиль, чтобы не зависеть от limits.py (циклический импорт).
    from app.services.limits import has_no_ads

    return has_no_ads(user)


def parse_deep_link_payload(payload: str | None) -> tuple[str, int | None]:
    """Разбирает payload от /start deep link.

    Возвращает (type, value), где type ∈ {'user', 'ref', ''}.
    """
    if not payload:
        return "", None
    if payload.startswith("u"):
        try:
            return "user", int(payload[1:])
        except ValueError:
            return "", None
    if payload.startswith("ref"):
        try:
            return "ref", int(payload[3:])
        except ValueError:
            return "", None
    return "", None
