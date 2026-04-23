"""Inline-menu callbacks."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from app.config import Settings
from app.db import repositories as repo
from app.db.models import User
from app.db.session import SessionLocal
from app.handlers.common import _format_profile
from app.i18n import translate
from app.keyboards.inline import (
    back_to_menu,
    main_menu,
    share_link_keyboard,
    tariffs_keyboard,
)
from app.services.questions import build_share_link

router = Router(name="menu")


@router.message(Command("menu"))
async def cmd_menu(message: Message, user: User) -> None:
    await message.answer(
        translate(user.language, "menu_title"),
        reply_markup=main_menu(user.language),
    )


@router.callback_query(F.data == "menu:open")
async def cb_open(call: CallbackQuery, user: User) -> None:
    await call.answer()
    try:
        await call.message.edit_text(
            translate(user.language, "menu_title"),
            reply_markup=main_menu(user.language),
        )
    except Exception:
        await call.message.answer(
            translate(user.language, "menu_title"),
            reply_markup=main_menu(user.language),
        )


@router.callback_query(F.data == "menu:close")
async def cb_close(call: CallbackQuery) -> None:
    await call.answer()
    try:
        await call.message.delete()
    except Exception:
        pass


@router.callback_query(F.data == "menu:link")
async def cb_link(call: CallbackQuery, user: User, settings: Settings) -> None:
    await call.answer()
    link = build_share_link(settings, user)
    await call.message.edit_text(
        translate(user.language, "share_link", link=link),
        reply_markup=share_link_keyboard(link, user.language),
    )


@router.callback_query(F.data == "menu:profile")
async def cb_profile(call: CallbackQuery, user: User, settings: Settings) -> None:
    await call.answer()
    async with SessionLocal() as session:
        fresh = await repo.get_user_by_id(session, user.id)
    if fresh is None:
        return
    await call.message.edit_text(
        _format_profile(fresh, settings),
        reply_markup=back_to_menu(user.language),
    )


@router.callback_query(F.data == "menu:inbox")
async def cb_inbox(call: CallbackQuery, user: User, settings: Settings) -> None:
    from app.handlers.inbox import INBOX_PAGE_SIZE, _inbox_text

    await call.answer()
    async with SessionLocal() as session:
        fresh = await repo.get_user_by_id(session, user.id)
        if fresh is None:
            return
        questions = await repo.get_user_questions(
            session, fresh, limit=INBOX_PAGE_SIZE, offset=0
        )
        total = await repo.count_user_questions(session, fresh)
    text = _inbox_text(user, questions, total, settings)
    await call.message.edit_text(text, reply_markup=back_to_menu(user.language))


@router.callback_query(F.data == "menu:buy")
async def cb_buy(call: CallbackQuery, user: User, settings: Settings) -> None:
    await call.answer()
    await call.message.edit_text(
        translate(user.language, "buy_title"),
        reply_markup=tariffs_keyboard(user.language, settings.tariffs),
    )


@router.callback_query(F.data == "menu:ref")
async def cb_ref(call: CallbackQuery, user: User, settings: Settings) -> None:
    await call.answer()
    ref_link = f"https://t.me/{settings.bot_username}?start=ref{user.telegram_id}"
    await call.message.edit_text(
        translate(
            user.language,
            "referral_info",
            bonus_reveals=settings.referral_bonus_reveals,
            link=ref_link,
            count=user.referrals_count,
        ),
        reply_markup=back_to_menu(user.language),
    )


@router.callback_query(F.data == "menu:help")
async def cb_help(call: CallbackQuery, user: User) -> None:
    await call.answer()
    await call.message.edit_text(
        translate(user.language, "help"),
        reply_markup=back_to_menu(user.language),
    )
