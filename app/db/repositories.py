"""Data access helpers."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import cast, desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.types import String as SQLAString

from app.db.models import Payment, Question, User


async def get_or_create_user(
    session: AsyncSession,
    telegram_id: int,
    *,
    username: str | None = None,
    first_name: str | None = None,
    last_name: str | None = None,
    language: str = "ru",
    referrer_telegram_id: int | None = None,
) -> tuple[User, bool]:
    """Возвращает (user, is_new)."""
    stmt = select(User).where(User.telegram_id == telegram_id)
    res = await session.execute(stmt)
    user = res.scalar_one_or_none()
    if user is not None:
        changed = False
        if username != user.username:
            user.username = username
            changed = True
        if first_name and first_name != user.first_name:
            user.first_name = first_name
            changed = True
        if last_name and last_name != user.last_name:
            user.last_name = last_name
            changed = True
        if changed:
            await session.flush()
        return user, False

    referrer = None
    if referrer_telegram_id and referrer_telegram_id != telegram_id:
        ref_stmt = select(User).where(User.telegram_id == referrer_telegram_id)
        referrer = (await session.execute(ref_stmt)).scalar_one_or_none()

    user = User(
        telegram_id=telegram_id,
        username=username,
        first_name=first_name,
        last_name=last_name,
        language=language,
        referrer_id=referrer.id if referrer else None,
    )
    session.add(user)
    await session.flush()
    return user, True


async def get_user_by_telegram_id(
    session: AsyncSession, telegram_id: int
) -> User | None:
    stmt = select(User).where(User.telegram_id == telegram_id)
    return (await session.execute(stmt)).scalar_one_or_none()


async def get_user_by_id(session: AsyncSession, user_id: int) -> User | None:
    return await session.get(User, user_id)


async def create_question(
    session: AsyncSession,
    *,
    sender: User,
    recipient: User,
    text: str,
) -> Question:
    question = Question(
        sender_id=sender.id,
        recipient_id=recipient.id,
        text=text,
    )
    session.add(question)
    await session.flush()
    return question


async def get_question(session: AsyncSession, question_id: int) -> Question | None:
    return await session.get(Question, question_id)


async def set_question_message_id(
    session: AsyncSession, question: Question, message_id: int
) -> None:
    question.recipient_message_id = message_id
    await session.flush()


async def mark_question_replied(
    session: AsyncSession, question: Question, reply_text: str
) -> None:
    question.reply_text = reply_text
    question.replied_at = datetime.now(tz=UTC)
    await session.flush()


async def reveal_question(session: AsyncSession, question: Question) -> None:
    question.is_revealed = True
    await session.flush()


async def delete_question(session: AsyncSession, question: Question) -> None:
    question.is_deleted = True
    await session.flush()


async def count_questions_sent_today(session: AsyncSession, user: User) -> int:
    today_start = datetime.now(tz=UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    stmt = select(func.count(Question.id)).where(
        Question.sender_id == user.id,
        Question.created_at >= today_start,
    )
    return int((await session.execute(stmt)).scalar_one())


async def get_user_questions(
    session: AsyncSession,
    user: User,
    *,
    limit: int = 20,
    offset: int = 0,
) -> list[Question]:
    """Входящие вопросы пользователя (как получателя)."""
    stmt = (
        select(Question)
        .where(Question.recipient_id == user.id, Question.is_deleted.is_(False))
        .order_by(desc(Question.id))
        .limit(limit)
        .offset(offset)
    )
    return list((await session.execute(stmt)).scalars().all())


async def count_user_questions(session: AsyncSession, user: User) -> int:
    stmt = select(func.count(Question.id)).where(
        Question.recipient_id == user.id, Question.is_deleted.is_(False)
    )
    return int((await session.execute(stmt)).scalar_one())


async def create_payment(
    session: AsyncSession,
    user: User,
    *,
    provider: str,
    tariff_code: str,
    amount: int,
    currency: str,
    external_id: str | None = None,
    question_id: int | None = None,
) -> Payment:
    payment = Payment(
        user_id=user.id,
        provider=provider,
        tariff_code=tariff_code,
        amount=amount,
        currency=currency,
        external_id=external_id,
        question_id=question_id,
        status="pending",
    )
    session.add(payment)
    await session.flush()
    return payment


async def get_payment_by_external_id(
    session: AsyncSession, external_id: str
) -> Payment | None:
    stmt = select(Payment).where(Payment.external_id == external_id)
    return (await session.execute(stmt)).scalar_one_or_none()


async def count_users(session: AsyncSession) -> int:
    return int((await session.execute(select(func.count(User.id)))).scalar_one())


async def count_active_users(session: AsyncSession, since: datetime) -> int:
    # «Активный» — тот, кто отправил или получил вопрос за период.
    stmt_sent = select(func.distinct(Question.sender_id)).where(Question.created_at >= since)
    stmt_recv = select(func.distinct(Question.recipient_id)).where(Question.created_at >= since)
    sent_ids = {row[0] for row in (await session.execute(stmt_sent)).all()}
    recv_ids = {row[0] for row in (await session.execute(stmt_recv)).all()}
    return len(sent_ids | recv_ids)


async def count_premium_users(session: AsyncSession) -> int:
    now = datetime.now(tz=UTC)
    stmt = select(func.count(User.id)).where(
        User.subscription_expires_at.is_not(None),
        User.subscription_expires_at > now,
    )
    return int((await session.execute(stmt)).scalar_one())


async def count_questions_total(session: AsyncSession) -> int:
    stmt = select(func.count(Question.id))
    return int((await session.execute(stmt)).scalar_one())


async def sum_revenue(session: AsyncSession, currency: str) -> int:
    stmt = select(func.coalesce(func.sum(Payment.amount), 0)).where(
        Payment.status == "succeeded", Payment.currency == currency
    )
    return int((await session.execute(stmt)).scalar_one())


async def iter_all_telegram_ids(session: AsyncSession) -> list[int]:
    stmt = select(User.telegram_id).where(User.is_blocked.is_(False))
    return [row[0] for row in (await session.execute(stmt)).all()]


async def set_blocked(session: AsyncSession, telegram_id: int, blocked: bool) -> bool:
    user = await get_user_by_telegram_id(session, telegram_id)
    if user is None:
        return False
    user.is_blocked = blocked
    return True


async def apply_tariff(
    session: AsyncSession,
    user: User,
    *,
    tariff_code: str,
    days: int,
    questions_per_day: int,
    reveals: int,
    no_ads: bool,
) -> None:
    """Применить тариф к пользователю.

    Правила:
    - days>0 — подписка продлевается (от текущего окончания, если активно, иначе от now).
    - questions_per_day == -1 — безлимит сообщений включается на время подписки.
    - reveals == -1 — безлимит раскрытий включается на время подписки.
    - reveals >= 0 — начисляются к subscription_reveals_left (аддитивно).
    - no_ads — включается на время подписки.
    - days == 0 и reveals > 0 — одноразовое начисление bonus_reveals.
    """
    now = datetime.now(tz=UTC)
    if days > 0:
        exp = user.subscription_expires_at
        if exp is not None and exp.tzinfo is None:
            exp = exp.replace(tzinfo=UTC)
        base = exp if (exp and exp > now) else now
        user.subscription_tariff = tariff_code
        user.subscription_expires_at = base + timedelta(days=days)
        if questions_per_day == -1:
            user.subscription_unlimited_questions = True
        if reveals == -1:
            user.subscription_unlimited_reveals = True
        elif reveals > 0:
            user.subscription_reveals_left += reveals
        if no_ads:
            user.subscription_no_ads = True
    else:
        # Разовая покупка — кидаем бонусные раскрытия.
        if reveals > 0:
            user.bonus_reveals += reveals
    await session.flush()


async def list_users(
    session: AsyncSession,
    *,
    limit: int = 50,
    offset: int = 0,
    search: str | None = None,
) -> list[User]:
    stmt = select(User)
    if search:
        like = f"%{search}%"
        stmt = stmt.where(
            or_(
                User.username.ilike(like),
                User.first_name.ilike(like),
                User.last_name.ilike(like),
                cast(User.telegram_id, SQLAString).like(f"%{search}%"),
            )
        )
    stmt = stmt.order_by(desc(User.id)).limit(limit).offset(offset)
    return list((await session.execute(stmt)).scalars().all())


async def count_all_users(session: AsyncSession, search: str | None = None) -> int:
    stmt = select(func.count(User.id))
    if search:
        like = f"%{search}%"
        stmt = stmt.where(
            or_(
                User.username.ilike(like),
                User.first_name.ilike(like),
                User.last_name.ilike(like),
                cast(User.telegram_id, SQLAString).like(f"%{search}%"),
            )
        )
    return int((await session.execute(stmt)).scalar_one())


async def list_payments(
    session: AsyncSession,
    *,
    limit: int = 50,
    offset: int = 0,
) -> list[Payment]:
    stmt = select(Payment).order_by(desc(Payment.id)).limit(limit).offset(offset)
    return list((await session.execute(stmt)).scalars().all())


async def recent_questions(
    session: AsyncSession,
    *,
    limit: int = 50,
    offset: int = 0,
) -> list[Question]:
    stmt = (
        select(Question)
        .order_by(desc(Question.id))
        .limit(limit)
        .offset(offset)
    )
    return list((await session.execute(stmt)).scalars().all())


async def count_all_payments(session: AsyncSession) -> int:
    return int((await session.execute(select(func.count(Payment.id)))).scalar_one())
