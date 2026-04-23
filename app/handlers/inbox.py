"""Inbox: list questions, reply, reveal, delete."""

from __future__ import annotations

from datetime import UTC

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.config import Settings
from app.db import repositories as repo
from app.db.models import User
from app.db.session import SessionLocal
from app.fsm import ReplyStates
from app.i18n import translate
from app.keyboards.inline import (
    main_menu,
    question_actions,
    reply_cancel_keyboard,
)
from app.logger import get_logger
from app.services import limits as lim
from app.services.questions import (
    format_question_for_recipient,
    format_reply_for_sender,
)

router = Router(name="inbox")
logger = get_logger("inbox")

MAX_REPLY_LEN = 2000
INBOX_PAGE_SIZE = 10


def _inbox_text(user: User, questions: list, total: int, settings: Settings) -> str:
    if not questions:
        from app.services.questions import build_share_link

        return translate(
            user.language, "inbox_empty", link=build_share_link(settings, user)
        )

    items: list[str] = []
    for q in questions:
        dt = q.created_at
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        date_str = dt.strftime("%d.%m %H:%M")
        if q.reply_text:
            rd = q.replied_at
            if rd and rd.tzinfo is None:
                rd = rd.replace(tzinfo=UTC)
            r_str = rd.strftime("%d.%m %H:%M") if rd else "—"
            status = translate(user.language, "inbox_status_replied", date=r_str)
        elif q.is_revealed:
            status = translate(user.language, "inbox_status_revealed")
        else:
            status = translate(user.language, "inbox_status_new")
        text = q.text.strip()
        if len(text) > 120:
            text = text[:117] + "…"
        items.append(
            translate(
                user.language,
                "inbox_item",
                id=q.id,
                date=date_str,
                text=text,
                status=status,
            )
        )
    return translate(
        user.language,
        "inbox_title",
        total=total,
        items="\n\n".join(items),
    )


@router.message(Command("inbox"))
async def cmd_inbox(message: Message, user: User, settings: Settings) -> None:
    async with SessionLocal() as session:
        fresh = await repo.get_user_by_id(session, user.id)
        if fresh is None:
            return
        questions = await repo.get_user_questions(
            session, fresh, limit=INBOX_PAGE_SIZE, offset=0
        )
        total = await repo.count_user_questions(session, fresh)
    await message.answer(_inbox_text(user, questions, total, settings))


# === Reply flow ===


@router.callback_query(F.data.startswith("q:reply:"))
async def cb_reply(
    call: CallbackQuery,
    user: User,
    state: FSMContext,
) -> None:
    assert call.data is not None
    try:
        qid = int(call.data.split(":", 2)[2])
    except ValueError:
        await call.answer()
        return
    async with SessionLocal() as session:
        question = await repo.get_question(session, qid)
        if question is None or question.recipient_id != user.id:
            await call.answer(translate(user.language, "question_not_found"), show_alert=True)
            return
        if question.is_deleted:
            await call.answer(translate(user.language, "question_not_found"), show_alert=True)
            return
        q_text = question.text
    await call.answer()
    await state.set_state(ReplyStates.waiting_reply)
    await state.update_data(question_id=qid)
    await call.message.answer(
        translate(user.language, "reply_prompt", id=qid, text=q_text[:200]),
        reply_markup=reply_cancel_keyboard(user.language),
    )


@router.callback_query(F.data == "reply:cancel")
async def cb_reply_cancel(call: CallbackQuery, user: User, state: FSMContext) -> None:
    cur = await state.get_state()
    if cur == ReplyStates.waiting_reply.state:
        await state.clear()
    await call.answer(translate(user.language, "canceled"))
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass


@router.message(ReplyStates.waiting_reply, F.text)
async def on_reply_text(
    message: Message,
    user: User,
    state: FSMContext,
) -> None:
    text = (message.text or "").strip()
    if not text:
        await message.answer(translate(user.language, "reply_empty"))
        return
    if len(text) > MAX_REPLY_LEN:
        await message.answer(translate(user.language, "reply_too_long"))
        return

    data = await state.get_data()
    qid = data.get("question_id")
    await state.clear()
    if not qid:
        return

    async with SessionLocal() as session:
        question = await repo.get_question(session, int(qid))
        if question is None or question.recipient_id != user.id or question.is_deleted:
            await message.answer(translate(user.language, "question_not_found"))
            return
        sender = await repo.get_user_by_id(session, question.sender_id)
        await repo.mark_question_replied(session, question, text)
        await session.commit()

    # Пытаемся доставить.
    delivered = False
    if sender is not None:
        try:
            await message.bot.send_message(
                sender.telegram_id,
                translate(
                    user.language,
                    "reply_notify",
                    body=format_reply_for_sender(text, question),
                ),
            )
            delivered = True
        except Exception as exc:
            logger.warning(
                "reply_delivery_failed",
                question_id=qid,
                sender=sender.telegram_id,
                error=str(exc),
            )

    if delivered:
        await message.answer(
            translate(user.language, "reply_sent"),
            reply_markup=main_menu(user.language),
        )
    else:
        await message.answer(
            translate(user.language, "reply_delivery_failed"),
            reply_markup=main_menu(user.language),
        )


@router.message(ReplyStates.waiting_reply)
async def on_reply_non_text(message: Message, user: User) -> None:
    await message.answer(translate(user.language, "reply_empty"))


# === Reveal flow ===


@router.callback_query(F.data.startswith("q:reveal:"))
async def cb_reveal(
    call: CallbackQuery,
    user: User,
    settings: Settings,
) -> None:
    assert call.data is not None
    try:
        qid = int(call.data.split(":", 2)[2])
    except ValueError:
        await call.answer()
        return
    async with SessionLocal() as session:
        question = await repo.get_question(session, qid)
        if question is None or question.recipient_id != user.id or question.is_deleted:
            await call.answer(translate(user.language, "question_not_found"), show_alert=True)
            return
        if question.is_revealed:
            await call.answer(translate(user.language, "reveal_already"), show_alert=True)
            return

        fresh_user = await repo.get_user_by_id(session, user.id)
        if fresh_user is None:
            await call.answer()
            return
        if not lim.consume_reveal(fresh_user):
            await call.answer()
            await call.message.answer(translate(user.language, "reveal_no_budget"))
            return

        await repo.reveal_question(session, question)
        sender = await repo.get_user_by_id(session, question.sender_id)
        recipient = fresh_user
        await session.commit()
        new_text = format_question_for_recipient(
            question, sender, recipient, settings, revealed=True
        )
        left = lim.reveals_available(recipient)

    try:
        await call.message.edit_text(
            new_text,
            reply_markup=question_actions(qid, revealed=True, lang=user.language),
        )
    except Exception:
        # Возможно, сообщение устарело — отправим новое.
        await call.message.answer(new_text)

    left_str = (
        translate(user.language, "reveals_left_unlimited") if left == -1 else str(left)
    )
    await call.answer(
        translate(user.language, "reveal_done", left=left_str), show_alert=True
    )


# === Delete flow ===


@router.callback_query(F.data.startswith("q:delete:"))
async def cb_delete(
    call: CallbackQuery,
    user: User,
) -> None:
    assert call.data is not None
    try:
        qid = int(call.data.split(":", 2)[2])
    except ValueError:
        await call.answer()
        return
    async with SessionLocal() as session:
        question = await repo.get_question(session, qid)
        if question is None or question.recipient_id != user.id:
            await call.answer(translate(user.language, "question_not_found"), show_alert=True)
            return
        await repo.delete_question(session, question)
        await session.commit()
    await call.answer(translate(user.language, "deleted"), show_alert=False)
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    try:
        await call.message.edit_text(f"🗑 {call.message.html_text}")
    except Exception:
        pass
