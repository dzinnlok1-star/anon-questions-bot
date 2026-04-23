"""Common commands: /start, /help, /link, /profile, /ref, /cancel."""

from __future__ import annotations

from datetime import UTC

from aiogram import Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from app.config import Settings
from app.db import repositories as repo
from app.db.models import User
from app.db.session import SessionLocal
from app.fsm import AskStates, ReplyStates
from app.i18n import translate
from app.keyboards.inline import main_menu, share_link_keyboard
from app.services import limits as lim
from app.services.questions import build_share_link, parse_deep_link_payload

router = Router(name="common")


def _format_profile(user: User, settings: Settings) -> str:
    lang = user.language
    # Попробуем «проэкспайрить» подписку без записи в БД.
    lim.expire_subscription_if_needed(user)

    if lim.has_active_subscription(user):
        exp = user.subscription_expires_at
        if exp and exp.tzinfo is None:
            exp = exp.replace(tzinfo=UTC)
        until = exp.strftime("%Y-%m-%d") if exp else "—"
        if user.subscription_unlimited_reveals:
            reveals_str = translate(lang, "sub_reveals_unlimited")
        else:
            reveals_str = str(user.subscription_reveals_left)
        no_ads_str = translate(lang, "sub_yes" if user.subscription_no_ads else "sub_no")
        unlimited_q = translate(
            lang, "sub_yes" if user.subscription_unlimited_questions else "sub_no"
        )
        sub_status = translate(
            lang,
            "sub_active_full",
            tariff=user.subscription_tariff or "",
            until=until,
            reveals=reveals_str,
            no_ads=no_ads_str,
            unlimited_q=unlimited_q,
        )
    else:
        sub_status = translate(lang, "sub_inactive")

    _, sent_today, sent_limit = lim.can_send_question(settings, user)
    sent_limit_str = (
        translate(lang, "sent_limit_unlimited") if sent_limit == -1 else str(sent_limit)
    )

    return translate(
        lang,
        "profile",
        tg_id=user.telegram_id,
        link=build_share_link(settings, user),
        sent_today=sent_today,
        sent_limit=sent_limit_str,
        bonus_reveals=user.bonus_reveals,
        sub_status=sub_status,
    )


@router.message(CommandStart(deep_link=True))
async def cmd_start_with_deeplink(
    message: Message,
    command: CommandObject,
    user: User,
    settings: Settings,
    state: FSMContext,
) -> None:
    await _handle_start(message, user, settings, state, command.args)


@router.message(CommandStart())
async def cmd_start(
    message: Message, user: User, settings: Settings, state: FSMContext
) -> None:
    await _handle_start(message, user, settings, state, None)


async def _handle_start(
    message: Message,
    user: User,
    settings: Settings,
    state: FSMContext,
    payload: str | None,
) -> None:
    await state.clear()

    kind, value = parse_deep_link_payload(payload)

    if kind == "user" and value and value != user.telegram_id:
        # Открыт через чью-то ссылку — предлагаем задать анонимный вопрос.
        async with SessionLocal() as session:
            recipient = await repo.get_user_by_telegram_id(session, value)
        if recipient is None or recipient.is_blocked:
            await message.answer(translate(user.language, "ask_recipient_blocked"))
            return
        await state.set_state(AskStates.waiting_text)
        await state.update_data(recipient_tg_id=recipient.telegram_id)
        name = (recipient.first_name or "").strip() or "пользователя"
        await message.answer(
            translate(user.language, "ask_invitation", name=name)
        )
        return

    if kind == "user" and value == user.telegram_id:
        await message.answer(translate(user.language, "ask_self"))

    got_ref_bonus = False
    if kind == "ref" and value and value != user.telegram_id and user.referrer_id is None:
        async with SessionLocal() as session:
            referrer = await repo.get_user_by_telegram_id(session, value)
            target = await repo.get_user_by_telegram_id(session, user.telegram_id)
            if referrer and target and target.referrer_id is None:
                target.referrer_id = referrer.id
                target.bonus_reveals += settings.referral_bonus_reveals
                referrer.bonus_reveals += settings.referral_bonus_reveals
                referrer.referrals_count += 1
                await session.commit()
                got_ref_bonus = True
                try:
                    await message.bot.send_message(
                        referrer.telegram_id,
                        translate(
                            referrer.language,
                            "referral_reward",
                            bonus_reveals=settings.referral_bonus_reveals,
                        ),
                    )
                except Exception:
                    pass

    name = message.from_user.first_name or "друг"
    link = build_share_link(settings, user)
    text = translate(user.language, "welcome", name=name, link=link)
    if got_ref_bonus:
        text += "\n\n" + translate(
            user.language,
            "welcome_referral_bonus",
            reveals=settings.referral_bonus_reveals,
        )
    await message.answer(text, reply_markup=main_menu(user.language))


@router.message(Command("help"))
async def cmd_help(message: Message, user: User) -> None:
    await message.answer(translate(user.language, "help"))


@router.message(Command("link"))
async def cmd_link(message: Message, user: User, settings: Settings) -> None:
    link = build_share_link(settings, user)
    await message.answer(
        translate(user.language, "share_link", link=link),
        reply_markup=share_link_keyboard(link, user.language),
    )


@router.message(Command("profile"))
async def cmd_profile(message: Message, user: User, settings: Settings) -> None:
    await message.answer(_format_profile(user, settings))


@router.message(Command("ref"))
async def cmd_ref(message: Message, user: User, settings: Settings) -> None:
    ref_link = f"https://t.me/{settings.bot_username}?start=ref{user.telegram_id}"
    await message.answer(
        translate(
            user.language,
            "referral_info",
            bonus_reveals=settings.referral_bonus_reveals,
            link=ref_link,
            count=user.referrals_count,
        )
    )


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, user: User, state: FSMContext) -> None:
    current = await state.get_state()
    await state.clear()
    if current in {
        AskStates.waiting_text.state,
        ReplyStates.waiting_reply.state,
    }:
        await message.answer(translate(user.language, "canceled"))
    else:
        await message.answer(translate(user.language, "canceled"))


__all__ = ["_format_profile", "router"]
