"""FastAPI web admin panel.

Объединён с aiohttp-вебхуком ЮKassa в один HTTP-сервер (FastAPI отдаёт сам
эндпоинт `/yookassa/webhook` как обычный POST).
"""

from __future__ import annotations

import asyncio
import secrets
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from aiogram import Bot
from fastapi import (
    Depends,
    FastAPI,
    Form,
    HTTPException,
    Query,
    Request,
    status,
)
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from itsdangerous import BadSignature, URLSafeSerializer

from app.config import Settings
from app.db import repositories as repo
from app.db.models import User
from app.db.session import SessionLocal
from app.i18n import translate
from app.logger import get_logger

logger = get_logger("admin_web")

TEMPLATES_DIR = Path(__file__).parent / "templates"
STATIC_DIR = Path(__file__).parent / "static"

SESSION_COOKIE = "anon_bot_admin_session"


def _serializer(secret: str) -> URLSafeSerializer:
    return URLSafeSerializer(secret, salt="anon-bot-admin")


def _is_authenticated(request: Request) -> bool:
    settings: Settings = request.app.state.settings
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return False
    try:
        data = _serializer(settings.admin_session_secret).loads(token)
    except BadSignature:
        return False
    return data.get("u") == settings.admin_username


def _require_auth(request: Request) -> None:
    if not _is_authenticated(request):
        raise HTTPException(status_code=status.HTTP_303_SEE_OTHER, headers={"Location": "/login"})


def create_admin_app(settings: Settings, bot: Bot) -> FastAPI:
    app = FastAPI(title="Anon Bot Admin", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.settings = settings
    app.state.bot = bot

    templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
    templates.env.globals["bot_username"] = settings.bot_username

    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    # ---------- Auth ----------

    @app.get("/login", response_class=HTMLResponse)
    async def login_get(request: Request) -> Response:
        if _is_authenticated(request):
            return RedirectResponse("/", status_code=303)
        return templates.TemplateResponse(
            request, "login.html", {"error": None}
        )

    @app.post("/login")
    async def login_post(
        request: Request,
        username: str = Form(...),
        password: str = Form(...),
    ) -> Response:
        ok_u = secrets.compare_digest(username, settings.admin_username)
        ok_p = secrets.compare_digest(password, settings.admin_password)
        if not (ok_u and ok_p):
            return templates.TemplateResponse(
                request,
                "login.html",
                {"error": "Неверный логин или пароль"},
                status_code=401,
            )
        token = _serializer(settings.admin_session_secret).dumps({"u": username})
        resp = RedirectResponse("/", status_code=303)
        resp.set_cookie(
            SESSION_COOKIE,
            token,
            httponly=True,
            samesite="lax",
            max_age=60 * 60 * 24 * 7,
            secure=False,
        )
        return resp

    @app.get("/logout")
    async def logout() -> Response:
        resp = RedirectResponse("/login", status_code=303)
        resp.delete_cookie(SESSION_COOKIE)
        return resp

    # ---------- Dashboard ----------

    @app.get("/", response_class=HTMLResponse, dependencies=[Depends(_require_auth)])
    async def dashboard(request: Request) -> Response:
        now = datetime.now(tz=UTC)
        async with SessionLocal() as session:
            total = await repo.count_users(session)
            active_24h = await repo.count_active_users(session, now - timedelta(days=1))
            active_7d = await repo.count_active_users(session, now - timedelta(days=7))
            premium = await repo.count_premium_users(session)
            questions = await repo.count_questions_total(session)
            stars_rev = await repo.sum_revenue(session, "XTR")
            rub_rev = await repo.sum_revenue(session, settings.yookassa_currency)
        return templates.TemplateResponse(
            request,
            "dashboard.html",
            {
                "total_users": total,
                "active_24h": active_24h,
                "active_7d": active_7d,
                "premium": premium,
                "questions": questions,
                "stars_rev": stars_rev,
                "rub_rev": rub_rev,
                "tariffs": settings.tariffs,
                "active": "dashboard",
            },
        )

    # ---------- Users ----------

    @app.get("/users", response_class=HTMLResponse, dependencies=[Depends(_require_auth)])
    async def users_list(
        request: Request,
        search: str | None = Query(default=None),
        page: int = Query(default=1, ge=1),
    ) -> Response:
        per_page = 25
        offset = (page - 1) * per_page
        async with SessionLocal() as session:
            users = await repo.list_users(
                session, limit=per_page, offset=offset, search=search
            )
            total = await repo.count_all_users(session, search=search)
        pages = max(1, (total + per_page - 1) // per_page)
        return templates.TemplateResponse(
            request,
            "users.html",
            {
                "users": users,
                "search": search or "",
                "page": page,
                "pages": pages,
                "total": total,
                "tariffs": settings.tariffs,
                "active": "users",
                "has_subscription": _has_subscription,
            },
        )

    @app.post("/users/{user_id}/block", dependencies=[Depends(_require_auth)])
    async def users_block(user_id: int) -> Response:
        async with SessionLocal() as session:
            u = await repo.get_user_by_id(session, user_id)
            if u is not None:
                u.is_blocked = True
                await session.commit()
        return RedirectResponse("/users", status_code=303)

    @app.post("/users/{user_id}/unblock", dependencies=[Depends(_require_auth)])
    async def users_unblock(user_id: int) -> Response:
        async with SessionLocal() as session:
            u = await repo.get_user_by_id(session, user_id)
            if u is not None:
                u.is_blocked = False
                await session.commit()
        return RedirectResponse("/users", status_code=303)

    @app.post("/users/{user_id}/grant", dependencies=[Depends(_require_auth)])
    async def users_grant(user_id: int, tariff_code: str = Form(...)) -> Response:
        tariff = settings.tariff_by_code(tariff_code)
        if tariff is None:
            raise HTTPException(404, "Tariff not found")
        async with SessionLocal() as session:
            u = await repo.get_user_by_id(session, user_id)
            if u is None:
                raise HTTPException(404, "User not found")
            await repo.apply_tariff(
                session,
                u,
                tariff_code=tariff.code,
                days=tariff.days,
                questions_per_day=tariff.questions_per_day,
                reveals=tariff.reveals,
                no_ads=tariff.no_ads,
            )
            await session.commit()
        return RedirectResponse("/users", status_code=303)

    # ---------- Payments ----------

    @app.get("/payments", response_class=HTMLResponse, dependencies=[Depends(_require_auth)])
    async def payments_list(
        request: Request,
        page: int = Query(default=1, ge=1),
    ) -> Response:
        per_page = 50
        offset = (page - 1) * per_page
        async with SessionLocal() as session:
            payments = await repo.list_payments(session, limit=per_page, offset=offset)
            total = await repo.count_all_payments(session)
            # Загрузим пользователей одним запросом (простой способ — по одному).
            user_ids = {p.user_id for p in payments}
            if user_ids:
                from sqlalchemy import select as sa_select

                users_rows = (
                    await session.execute(
                        sa_select(User).where(User.id.in_(user_ids))
                    )
                ).scalars().all()
                users_map = {u.id: u for u in users_rows}
            else:
                users_map = {}
        pages = max(1, (total + per_page - 1) // per_page)
        return templates.TemplateResponse(
            request,
            "payments.html",
            {
                "payments": payments,
                "users_map": users_map,
                "page": page,
                "pages": pages,
                "total": total,
                "active": "payments",
            },
        )

    # ---------- Questions ----------

    @app.get("/questions", response_class=HTMLResponse, dependencies=[Depends(_require_auth)])
    async def questions_list(
        request: Request,
        page: int = Query(default=1, ge=1),
    ) -> Response:
        per_page = 50
        offset = (page - 1) * per_page
        async with SessionLocal() as session:
            questions = await repo.recent_questions(
                session, limit=per_page, offset=offset
            )
            total = await repo.count_questions_total(session)
            user_ids: set[int] = set()
            for q in questions:
                user_ids.add(q.sender_id)
                user_ids.add(q.recipient_id)
            if user_ids:
                from sqlalchemy import select as sa_select

                users_rows = (
                    await session.execute(
                        sa_select(User).where(User.id.in_(user_ids))
                    )
                ).scalars().all()
                users_map = {u.id: u for u in users_rows}
            else:
                users_map = {}
        pages = max(1, (total + per_page - 1) // per_page)
        return templates.TemplateResponse(
            request,
            "questions.html",
            {
                "questions": questions,
                "users_map": users_map,
                "page": page,
                "pages": pages,
                "total": total,
                "active": "questions",
            },
        )

    # ---------- Broadcast ----------

    @app.get("/broadcast", response_class=HTMLResponse, dependencies=[Depends(_require_auth)])
    async def broadcast_form(request: Request) -> Response:
        return templates.TemplateResponse(
            request, "broadcast.html", {"result": None, "active": "broadcast"}
        )

    @app.post("/broadcast", response_class=HTMLResponse, dependencies=[Depends(_require_auth)])
    async def broadcast_send(request: Request, text: str = Form(...)) -> Response:
        text = text.strip()
        if not text:
            return templates.TemplateResponse(
                request,
                "broadcast.html",
                {
                    "result": {"ok": 0, "fail": 0, "error": "Пустое сообщение"},
                    "active": "broadcast",
                },
            )
        async with SessionLocal() as session:
            ids = await repo.iter_all_telegram_ids(session)
        ok = 0
        fail = 0
        for tg_id in ids:
            try:
                await bot.send_message(tg_id, text)
                ok += 1
            except Exception:
                fail += 1
            await asyncio.sleep(0.05)
        return templates.TemplateResponse(
            request,
            "broadcast.html",
            {
                "result": {"ok": ok, "fail": fail, "total": len(ids), "error": None},
                "active": "broadcast",
            },
        )

    # ---------- YooKassa webhook ----------

    @app.post(settings.webhook_path)
    async def yookassa_webhook(request: Request) -> Response:
        try:
            data: dict[str, Any] = await request.json()
        except Exception:
            return Response("bad json", status_code=400)

        event = data.get("event")
        obj = (data.get("object") or {})
        payment_id = obj.get("id")
        status_ = obj.get("status")
        logger.info("yookassa_webhook", event=event, status=status_, payment_id=payment_id)

        if event != "payment.succeeded" or not payment_id:
            return Response("ok")

        async with SessionLocal() as session:
            payment = await repo.get_payment_by_external_id(session, payment_id)
            if payment is None:
                logger.warning("payment_not_found", payment_id=payment_id)
                return Response("ok")
            if payment.status == "succeeded":
                return Response("ok")
            tariff = settings.tariff_by_code(payment.tariff_code)
            user = await repo.get_user_by_id(session, payment.user_id)
            if tariff is None or user is None:
                return Response("ok")
            await repo.apply_tariff(
                session,
                user,
                tariff_code=tariff.code,
                days=tariff.days,
                questions_per_day=tariff.questions_per_day,
                reveals=tariff.reveals,
                no_ads=tariff.no_ads,
            )
            payment.status = "succeeded"
            await session.commit()
            exp = user.subscription_expires_at
            until = exp.strftime("%Y-%m-%d") if exp else "-"
            if tariff.is_one_time:
                msg = translate(
                    user.language, "pay_success_one_time", reveals=tariff.reveals
                )
            else:
                msg = translate(
                    user.language, "pay_success_sub", tariff=tariff.title, until=until
                )
            try:
                await bot.send_message(user.telegram_id, msg)
            except Exception as exc:
                logger.warning("notify_failed", error=str(exc))

        return Response("ok")

    @app.get("/health")
    async def health() -> Response:
        return Response("ok")

    return app


def _has_subscription(user: User) -> bool:
    exp = user.subscription_expires_at
    if exp is None:
        return False
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=UTC)
    return exp > datetime.now(tz=UTC)
