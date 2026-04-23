"""Inline keyboards."""

from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.config import Tariff
from app.i18n import translate


def main_menu(lang: str = "ru") -> InlineKeyboardMarkup:
    t = lambda k: translate(lang, k)  # noqa: E731
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=t("btn_link"), callback_data="menu:link"),
                InlineKeyboardButton(text=t("btn_inbox"), callback_data="menu:inbox"),
            ],
            [
                InlineKeyboardButton(text=t("btn_profile"), callback_data="menu:profile"),
                InlineKeyboardButton(text=t("btn_buy"), callback_data="menu:buy"),
            ],
            [
                InlineKeyboardButton(text=t("btn_ref"), callback_data="menu:ref"),
                InlineKeyboardButton(text=t("btn_help"), callback_data="menu:help"),
            ],
            [InlineKeyboardButton(text=t("btn_close"), callback_data="menu:close")],
        ]
    )


def back_to_menu(lang: str = "ru") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=translate(lang, "btn_back"), callback_data="menu:open")]
        ]
    )


def question_actions(
    question_id: int,
    *,
    revealed: bool,
    lang: str = "ru",
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                text=translate(lang, "btn_reply"),
                callback_data=f"q:reply:{question_id}",
            )
        ]
    ]
    if not revealed:
        rows.append(
            [
                InlineKeyboardButton(
                    text=translate(lang, "btn_reveal"),
                    callback_data=f"q:reveal:{question_id}",
                )
            ]
        )
    rows.append(
        [
            InlineKeyboardButton(
                text=translate(lang, "btn_delete"),
                callback_data=f"q:delete:{question_id}",
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def reply_cancel_keyboard(lang: str = "ru") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=translate(lang, "btn_cancel_reply"),
                    callback_data="reply:cancel",
                )
            ]
        ]
    )


def tariffs_keyboard(lang: str, tariffs: tuple[Tariff, ...]) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(
                text=f"{t.title} · {t.price_stars}⭐ / {t.price_rub}₽",
                callback_data=f"buy:{t.code}",
            )
        ]
        for t in tariffs
    ]
    rows.append(
        [InlineKeyboardButton(text=translate(lang, "btn_back"), callback_data="menu:open")]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def pay_methods_keyboard(
    lang: str, tariff_code: str, *, yookassa_enabled: bool
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                text=translate(lang, "btn_pay_stars"),
                callback_data=f"pay:stars:{tariff_code}",
            )
        ]
    ]
    if yookassa_enabled:
        rows.append(
            [
                InlineKeyboardButton(
                    text=translate(lang, "btn_pay_yookassa"),
                    callback_data=f"pay:yookassa:{tariff_code}",
                )
            ]
        )
    rows.append(
        [InlineKeyboardButton(text=translate(lang, "btn_back"), callback_data="menu:buy")]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def yookassa_check_keyboard(
    lang: str, confirmation_url: str, payment_id: str
) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=translate(lang, "btn_open_invoice"),
                    url=confirmation_url,
                )
            ],
            [
                InlineKeyboardButton(
                    text=translate(lang, "btn_check_payment"),
                    callback_data=f"pay:check:{payment_id}",
                )
            ],
        ]
    )


def share_link_keyboard(link: str, lang: str = "ru") -> InlineKeyboardMarkup:
    share_url = (
        f"https://t.me/share/url?url={link}"
        f"&text=%D0%97%D0%B0%D0%B4%D0%B0%D0%B9+%D0%BC%D0%BD%D0%B5+%D0%B0%D0%BD%D0%BE%D0%BD%D0%B8%D0%BC%D0%BD%D1%8B%D0%B9+%D0%B2%D0%BE%D0%BF%D1%80%D0%BE%D1%81"
    )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📤 Поделиться", url=share_url)],
            [InlineKeyboardButton(text=translate(lang, "btn_back"), callback_data="menu:open")],
        ]
    )
