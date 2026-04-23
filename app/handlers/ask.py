"""Handler for sending anonymous questions through /start deep-link."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from app.config import Settings
from app.db import repositories as repo
from app.db.models import User
from app.db.session import SessionLocal
from app.fsm import AskStates
from app.i18n import translate
from app.keyboards.inline import main_menu, question_actions
from app.logger import get_logger
from app.services import limits as lim
from app.services.questions import format_question_for_recipient

router = Router(name="ask")
logger = get_logger("ask")

MAX_LEN = 2000


@router.message(AskStates.waiting_text, F.text)
async def on_question_text(
    message: Message,
    user: User,
    settings: Settings,
    state: FSMContext,
) -> None:
    text = (message.text or "").strip()
    if not text:
        await message.answer(translate(user.language, "ask_empty"))
        return
    if len(text) > MAX_LEN:
        await message.answer(
            translate(user.language, "ask_too_long", length=len(text))
        )
        return

    data = await state.get_data()
    recipient_tg_id = data.get("recipient_tg_id")
    if not recipient_tg_id:
        await state.clear()
        await message.answer(translate(user.language, "ask_recipient_blocked"))
        return

    # Проверяем дневной лимит.
    async with SessionLocal() as session:
        sender = await repo.get_user_by_id(session, user.id)
        if sender is None:
            await state.clear()
            return
        allowed, used, limit = lim.can_send_question(settings, sender)
        if not allowed:
            await session.commit()
            await message.answer(
                translate(user.language, "ask_daily_limit", used=used, limit=limit)
            )
            return

        recipient = await repo.get_user_by_telegram_id(session, recipient_tg_id)
        if recipient is None or recipient.is_blocked:
            await session.commit()
            await state.clear()
            await message.answer(translate(user.language, "ask_recipient_blocked"))
            return

        question = await repo.create_question(
            session, sender=sender, recipient=recipient, text=text
        )
        lim.consume_question(sender)
        await session.commit()

        body = format_question_for_recipient(question, sender, recipient, settings)

    await state.clear()

    # Доставляем вопрос получателю.
    try:
        sent = await message.bot.send_message(
            recipient.telegram_id,
            body,
            reply_markup=question_actions(
                question.id, revealed=False, lang=recipient.language
            ),
        )
        async with SessionLocal() as session:
            fresh_q = await repo.get_question(session, question.id)
            if fresh_q is not None:
                await repo.set_question_message_id(session, fresh_q, sent.message_id)
                await session.commit()
    except Exception as exc:
        logger.warning(
            "question_delivery_failed",
            question_id=question.id,
            recipient=recipient.telegram_id,
            error=str(exc),
        )

    await message.answer(
        translate(user.language, "ask_sent"),
        reply_markup=main_menu(user.language),
    )


@router.message(AskStates.waiting_text)
async def on_question_non_text(message: Message, user: User) -> None:
    # Принимаем только текст на этом этапе.
    await message.answer(translate(user.language, "ask_empty"))
