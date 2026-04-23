"""Daily limits & premium accounting helpers."""

from __future__ import annotations

from datetime import UTC, datetime

from app.config import Settings
from app.db.models import User


def _reset_daily_if_needed(user: User) -> None:
    now = datetime.now(tz=UTC)
    last = user.last_daily_reset_at
    if last.tzinfo is None:
        last = last.replace(tzinfo=UTC)
    if last.date() != now.date():
        user.daily_questions_sent = 0
        user.last_daily_reset_at = now


def has_active_subscription(user: User) -> bool:
    exp = user.subscription_expires_at
    if exp is None:
        return False
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=UTC)
    return exp > datetime.now(tz=UTC)


def expire_subscription_if_needed(user: User) -> bool:
    """Если подписка истекла, сбрасывает её флаги. Возвращает True если сбросил."""
    if user.subscription_expires_at is None:
        return False
    if has_active_subscription(user):
        return False
    user.subscription_tariff = None
    user.subscription_unlimited_questions = False
    user.subscription_unlimited_reveals = False
    user.subscription_no_ads = False
    user.subscription_reveals_left = 0
    return True


def can_send_question(settings: Settings, user: User) -> tuple[bool, int, int]:
    """Возвращает (можно_ли, отправлено_сегодня, лимит)."""
    _reset_daily_if_needed(user)
    if has_active_subscription(user) and user.subscription_unlimited_questions:
        return True, user.daily_questions_sent, -1
    limit = settings.free_daily_questions
    return user.daily_questions_sent < limit, user.daily_questions_sent, limit


def consume_question(user: User) -> None:
    """Списывает 1 отправленный вопрос из бесплатного лимита.

    Подписчики с безлимитом тоже считаются для статистики, но лимит им не мешает.
    """
    _reset_daily_if_needed(user)
    user.daily_questions_sent += 1


def reveals_available(user: User) -> int:
    """Сколько раскрытий доступно пользователю.

    -1 = безлимит.
    """
    if has_active_subscription(user) and user.subscription_unlimited_reveals:
        return -1
    return user.bonus_reveals + (
        user.subscription_reveals_left if has_active_subscription(user) else 0
    )


def consume_reveal(user: User) -> bool:
    """Списывает одно раскрытие. Возвращает True если получилось."""
    if has_active_subscription(user) and user.subscription_unlimited_reveals:
        return True
    if has_active_subscription(user) and user.subscription_reveals_left > 0:
        user.subscription_reveals_left -= 1
        return True
    if user.bonus_reveals > 0:
        user.bonus_reveals -= 1
        return True
    return False


def has_no_ads(user: User) -> bool:
    return has_active_subscription(user) and user.subscription_no_ads
