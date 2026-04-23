"""Application bootstrap: bot, dispatcher, admin panel wiring."""

from __future__ import annotations

import asyncio

import uvicorn
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand

from app.admin.web import create_admin_app
from app.config import Settings, get_settings
from app.db.session import init_models
from app.handlers import register_handlers
from app.logger import get_logger, setup_logging
from app.middlewares.user import UserMiddleware
from app.services.yookassa_service import YooKassaService

logger = get_logger("bot")


COMMANDS = [
    BotCommand(command="start", description="Начать работу / моя ссылка"),
    BotCommand(command="link", description="Получить личную ссылку"),
    BotCommand(command="inbox", description="Входящие вопросы"),
    BotCommand(command="profile", description="Профиль и лимиты"),
    BotCommand(command="buy", description="Купить Premium"),
    BotCommand(command="ref", description="Реферальная программа"),
    BotCommand(command="help", description="Справка"),
    BotCommand(command="cancel", description="Отменить действие"),
]


async def _on_startup(bot: Bot) -> None:
    await init_models()
    await bot.set_my_commands(COMMANDS)
    me = await bot.get_me()
    logger.info("bot_started", username=me.username, id=me.id)


async def _run_admin_web(settings: Settings, bot: Bot) -> None:
    app = create_admin_app(settings, bot)
    config = uvicorn.Config(
        app,
        host=settings.admin_web_host,
        port=settings.admin_web_port,
        log_level=settings.log_level.lower(),
        access_log=False,
    )
    server = uvicorn.Server(config)
    logger.info(
        "admin_web_started",
        host=settings.admin_web_host,
        port=settings.admin_web_port,
    )
    await server.serve()


async def run() -> None:
    settings = get_settings()
    setup_logging(settings.log_level)
    logger.info("starting_up")

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dispatcher = Dispatcher(storage=MemoryStorage())

    yookassa = YooKassaService(settings)

    dispatcher["settings"] = settings
    dispatcher["yookassa"] = yookassa

    user_mw = UserMiddleware(settings)
    dispatcher.message.middleware(user_mw)
    dispatcher.callback_query.middleware(user_mw)
    dispatcher.pre_checkout_query.middleware(user_mw)

    register_handlers(dispatcher)
    dispatcher.startup.register(_on_startup)

    tasks: list[asyncio.Task] = []
    if settings.admin_web_enabled:
        tasks.append(asyncio.create_task(_run_admin_web(settings, bot)))

    try:
        await dispatcher.start_polling(
            bot,
            settings=settings,
            yookassa=yookassa,
            allowed_updates=dispatcher.resolve_used_update_types(),
        )
    finally:
        for t in tasks:
            t.cancel()
        await bot.session.close()
        logger.info("stopped")
