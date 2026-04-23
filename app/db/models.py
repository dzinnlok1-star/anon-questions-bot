"""Database models."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

# BigInteger autoincrement не работает с SQLite. Делаем кросс-диалектный вариант:
# BIGINT для Postgres, INTEGER для SQLite (там это rowid-alias и автоинкрементится).
_PK_INT = BigInteger().with_variant(Integer(), "sqlite")


def _utcnow() -> datetime:
    return datetime.now(tz=UTC)


class User(Base):
    """Telegram-пользователь бота."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(_PK_INT, primary_key=True, autoincrement=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    username: Mapped[str | None] = mapped_column(String(64))
    first_name: Mapped[str | None] = mapped_column(String(128))
    last_name: Mapped[str | None] = mapped_column(String(128))
    language: Mapped[str] = mapped_column(String(5), default="ru")
    is_blocked: Mapped[bool] = mapped_column(Boolean, default=False)

    # Счётчики (сбрасываются раз в сутки)
    daily_questions_sent: Mapped[int] = mapped_column(Integer, default=0)
    last_daily_reset_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow
    )

    # Бонусы и подписка
    bonus_reveals: Mapped[int] = mapped_column(Integer, default=0)
    subscription_tariff: Mapped[str | None] = mapped_column(String(32))
    subscription_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    subscription_reveals_left: Mapped[int] = mapped_column(Integer, default=0)
    subscription_unlimited_reveals: Mapped[bool] = mapped_column(Boolean, default=False)
    subscription_unlimited_questions: Mapped[bool] = mapped_column(Boolean, default=False)
    subscription_no_ads: Mapped[bool] = mapped_column(Boolean, default=False)

    # Реферальная программа
    referrer_id: Mapped[int | None] = mapped_column(
        _PK_INT, ForeignKey("users.id", ondelete="SET NULL")
    )
    referrals_count: Mapped[int] = mapped_column(Integer, default=0)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    sent_questions: Mapped[list[Question]] = relationship(
        back_populates="sender",
        cascade="all, delete-orphan",
        foreign_keys="Question.sender_id",
    )
    received_questions: Mapped[list[Question]] = relationship(
        back_populates="recipient",
        cascade="all, delete-orphan",
        foreign_keys="Question.recipient_id",
    )
    payments: Mapped[list[Payment]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class Question(Base):
    """Анонимный вопрос от одного пользователя другому."""

    __tablename__ = "questions"

    id: Mapped[int] = mapped_column(_PK_INT, primary_key=True, autoincrement=True)
    sender_id: Mapped[int] = mapped_column(
        _PK_INT, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    recipient_id: Mapped[int] = mapped_column(
        _PK_INT, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    text: Mapped[str] = mapped_column(Text)

    # Сообщение у получателя (чтобы можно было редактировать после раскрытия)
    recipient_message_id: Mapped[int | None] = mapped_column(BigInteger)

    is_revealed: Mapped[bool] = mapped_column(Boolean, default=False)

    reply_text: Mapped[str | None] = mapped_column(Text)
    replied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, index=True
    )

    sender: Mapped[User] = relationship(
        back_populates="sent_questions", foreign_keys=[sender_id]
    )
    recipient: Mapped[User] = relationship(
        back_populates="received_questions", foreign_keys=[recipient_id]
    )


class Payment(Base):
    """Платёж пользователя (Telegram Stars или ЮKassa)."""

    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(_PK_INT, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        _PK_INT, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    provider: Mapped[str] = mapped_column(String(32))  # stars | yookassa
    tariff_code: Mapped[str] = mapped_column(String(32))
    amount: Mapped[int] = mapped_column(Integer)  # целые единицы (звёзды или рубли)
    currency: Mapped[str] = mapped_column(String(8))  # XTR | RUB
    external_id: Mapped[str | None] = mapped_column(String(128), index=True)
    status: Mapped[str] = mapped_column(String(24), default="pending")
    # pending | succeeded | canceled | failed

    # Необязательная ссылка на вопрос (для разовой покупки «раскрыть отправителя»)
    question_id: Mapped[int | None] = mapped_column(
        _PK_INT, ForeignKey("questions.id", ondelete="SET NULL")
    )

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    user: Mapped[User] = relationship(back_populates="payments")
