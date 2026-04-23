"""Routers registration."""

from __future__ import annotations

from aiogram import Dispatcher

from app.handlers import admin, ask, billing, common, inbox, menu


def register_handlers(dp: Dispatcher) -> None:
    # Порядок важен: сначала команды/меню, потом inbox (кнопки), потом billing,
    # затем admin, наконец общий обработчик сообщения в режиме «задать вопрос».
    dp.include_router(common.router)
    dp.include_router(menu.router)
    dp.include_router(inbox.router)
    dp.include_router(billing.router)
    dp.include_router(admin.router)
    # ask — последним, поскольку он ловит любые текстовые сообщения в FSM-режиме.
    dp.include_router(ask.router)
