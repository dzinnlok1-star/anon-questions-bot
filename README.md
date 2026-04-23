# 🕵️ Anon Questions Bot

Production-ready анонимный Telegram-бот для сбора вопросов по персональной ссылке (в стиле **NGL / Tellonym / Sprayscape**), с монетизацией через **Telegram Stars** и **ЮKassa**, и полноценной **веб-админкой**. Готов к продаже и запуску «из коробки».

## ✨ Возможности

- **Личная ссылка для каждого пользователя** — формата `t.me/YourBot?start=u<TG_ID>`. Делись в сторис / BIO / чатах.
- **Анонимные вопросы** — любой переходит по ссылке → пишет вопрос → ты получаешь его в боте, не зная кто.
- **Ответы** — отвечаешь прямо из бота (кнопка «Ответить»), отправитель получает ответ в личку.
- **Раскрытие отправителя (Premium)** — кнопка «🔓 Раскрыть отправителя» показывает имя и @username автора.
- **Монетизация**:
  - 💎 **Подписки** (Premium / VIP) — безлимит вопросов, раскрытия, отключение рекламы.
  - ⭐ Оплата через **Telegram Stars** (работает везде, без дополнительной настройки).
  - 💳 Оплата картой через **ЮKassa** (с webhook-подтверждением).
  - 🎯 Разовые покупки — например, «раскрыть 1 отправителя».
- **Реферальная программа** — бонусные раскрытия за каждого приглашённого друга.
- **Веб-админка** (FastAPI + Jinja2) — статистика, пользователи, вопросы, платежи, рассылки, выдача подписок и блокировки.
- **Админ-команды в боте** — `/admin`, `/stats`, `/grant`, `/broadcast`, `/block`, `/unblock`.
- **Продакшн-готовность** — async SQLAlchemy 2.0, Alembic-миграции, structlog, Docker.

---

## 🚀 Быстрый старт (5 минут)

### 1. Клонировать

```bash
git clone https://github.com/dzinnlok1-star/anon-questions-bot.git
cd anon-questions-bot
```

### 2. Получить ключи

1. **Telegram-бот**: напишите [@BotFather](https://t.me/BotFather), команда `/newbot`, получите токен вида `123456:ABC...`. Запомните `username` бота (без `@`).
2. **Ваш Telegram ID**: [@userinfobot](https://t.me/userinfobot) — это будет `ADMIN_IDS`.
3. **ЮKassa** (опционально): [yookassa.ru](https://yookassa.ru/) → подключите магазин, получите `shopId` и `secretKey`.
4. **Telegram Stars**: включаются автоматически, никакой настройки не нужно.

### 3. Настроить `.env`

```bash
cp .env.example .env
nano .env
```

Минимальный набор переменных для запуска:

```
BOT_TOKEN=123456:ABC...
BOT_USERNAME=YourAnonBot
ADMIN_IDS=123456789
ADMIN_USERNAME=admin
ADMIN_PASSWORD=some-strong-password
ADMIN_SESSION_SECRET=$(openssl rand -hex 32)
```

### 4. Запустить через Docker (рекомендуется)

```bash
docker compose up -d
docker compose logs -f bot
```

Готово:
- Бот — найдите в Telegram по `BOT_USERNAME`, напишите `/start`.
- Веб-админка — http://localhost:8080/ (логин/пароль из `.env`).

### 5. Или запустить локально

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e .
python -m app
```

---

## 📋 Команды бота

| Команда     | Описание |
|-------------|----------|
| `/start`    | Приветствие + личная ссылка |
| `/link`     | Твоя личная ссылка |
| `/inbox`    | Входящие вопросы |
| `/profile`  | Профиль, лимиты, статус подписки |
| `/buy`      | Тарифы подписки и оплата |
| `/ref`      | Реферальная программа |
| `/help`     | Справка |
| `/cancel`   | Отменить текущее действие |

### Команды администратора

| Команда | Описание |
|---------|----------|
| `/admin`     | Ссылка на веб-админку |
| `/stats`     | Статистика |
| `/broadcast` | Рассылка всем пользователям |
| `/grant <tg_id> <tariff_code>` | Выдать тариф вручную |
| `/block <tg_id>` | Заблокировать пользователя |
| `/unblock <tg_id>` | Разблокировать |

---

## 💎 Тарифы

Тарифы настраиваются в `.env` через переменную `TARIFFS`. Формат:

```
КОД|НАЗВАНИЕ|ДНИ|ВОПРОСЫ_В_ДЕНЬ|РАСКРЫТИЙ|БЕЗ_РЕКЛАМЫ|ЗВЁЗДЫ|РУБ
```

Пояснения:
- `ДНИ=0` — одноразовая покупка (например, «Раскрыть 1 отправителя»).
- `ВОПРОСЫ_В_ДЕНЬ=-1` — безлимит отправки.
- `РАСКРЫТИЙ=-1` — безлимит раскрытий (только для подписки).
- `БЕЗ_РЕКЛАМЫ=1` / `0`.

Пример из `.env.example`:

```
TARIFFS=premium|Premium (30 дней)|30|-1|10|1|150|299;vip|VIP (30 дней)|30|-1|-1|1|400|799;reveal1|Раскрыть 1 отправителя|0|0|1|0|50|99
```

Что даёт каждый тариф:

| Тариф | Срок | Вопросы/день | Раскрытия | Без рекламы | Stars | ₽ |
|-------|------|--------------|-----------|-------------|-------|-----|
| `premium` | 30 дней | безлимит | +10 | да | 150 ⭐ | 299 ₽ |
| `vip` | 30 дней | безлимит | ∞ | да | 400 ⭐ | 799 ₽ |
| `reveal1` | разово | — | +1 | — | 50 ⭐ | 99 ₽ |

Рублевые цены указаны для ЮKassa.

---

## 🛠 Веб-админка

- **URL**: `http://<host>:8080/` (хост и порт задаются в `.env`: `ADMIN_WEB_HOST`, `ADMIN_WEB_PORT`).
- **Логин/пароль**: из переменных `ADMIN_USERNAME` / `ADMIN_PASSWORD`.
- **Разделы**:
  - **Главная** — свод по пользователям, доходам, тарифам.
  - **Пользователи** — поиск, выдача подписки, блокировка/разблокировка.
  - **Вопросы** — лента всех вопросов с ответами и статусами.
  - **Платежи** — список платежей со статусами.
  - **Рассылка** — форма массовой отправки сообщений (HTML-разметка поддерживается).
- **Защита**: HTTP-Basic-подобный логин + session cookie, подписанный `ADMIN_SESSION_SECRET`.

> ⚠️ Для продакшна обязательно поставьте **HTTPS** через reverse-proxy (Caddy/Nginx/Traefik) и смените `ADMIN_PASSWORD` + `ADMIN_SESSION_SECRET` на случайные значения.

---

## 💳 Вебхуки ЮKassa

1. Выставьте публичный URL вашего сервера в `.env`:

   ```
   WEBHOOK_HOST=https://your-bot.example.com
   ```

2. В ЮKassa (Настройки → HTTP-уведомления) добавьте URL:

   ```
   https://your-bot.example.com/yookassa/webhook
   ```

3. Подписка автоматически выдаётся по событию `payment.succeeded`, пользователь получает уведомление в боте.

Если webhook не настроен — бот всё равно работает: пользователь после оплаты жмёт кнопку «Проверить оплату», и бот проверяет статус платежа напрямую через API.

---

## 🧩 Архитектура

```
app/
├── __main__.py          # python -m app
├── bot.py               # запуск aiogram + админки
├── config.py            # pydantic-settings из .env
├── fsm.py               # состояния FSM
├── logger.py            # structlog
├── db/
│   ├── base.py          # DeclarativeBase
│   ├── models.py        # User, Question, Payment
│   ├── session.py       # async-движок
│   └── repositories.py  # data-access
├── handlers/            # роутеры aiogram
│   ├── common.py        # /start, /help, /link, /profile, /ref, /cancel
│   ├── menu.py          # inline-меню callback'и
│   ├── ask.py           # приём анонимного вопроса через deep-link
│   ├── inbox.py         # входящие, reply, reveal, delete
│   ├── billing.py       # Stars + YooKassa
│   └── admin.py         # админ-команды в чате
├── keyboards/inline.py  # inline-клавиатуры
├── middlewares/user.py  # подгружает User из БД
├── services/
│   ├── limits.py        # лимиты и подписки
│   ├── questions.py     # форматирование и deep-link
│   └── yookassa_service.py
├── i18n/locales/ru.json
└── admin/               # веб-админка (FastAPI)
    ├── web.py
    ├── static/admin.css
    └── templates/*.html
```

## 🔧 База данных

По умолчанию — **SQLite** (файл `data/bot.db`). Для production-нагрузок переключитесь на PostgreSQL:

```
DATABASE_URL=postgresql+asyncpg://user:pass@postgres:5432/anon_bot
```

Миграции Alembic создаются командой:

```bash
alembic revision --autogenerate -m "init"
alembic upgrade head
```

На старте бот также автоматически создаёт недостающие таблицы (`Base.metadata.create_all`) — это нужно для быстрого dev-сетапа. На проде оставьте Alembic.

---

## 📦 Переменные окружения

См. `.env.example` — там есть все параметры с комментариями и значения по умолчанию.

Критичные переменные, которые надо сменить на проде:
- `BOT_TOKEN` — токен Telegram-бота.
- `BOT_USERNAME` — без `@`, используется для формирования личных ссылок.
- `ADMIN_IDS` — через запятую, Telegram ID администраторов.
- `ADMIN_USERNAME`, `ADMIN_PASSWORD`, `ADMIN_SESSION_SECRET` — доступ к веб-админке.
- `YOOKASSA_SHOP_ID`, `YOOKASSA_SECRET_KEY` — если нужна оплата картой.
- `WEBHOOK_HOST` — для автоматического подтверждения ЮKassa-платежей.

---

## 🧪 Dev-тесты

```bash
pip install -e '.[dev]'
ruff check app
python -c "import app.bot"  # sanity-check
```

---

## 🧾 Лицензия

MIT. Код написан как готовый к продаже «шаблон бота» — можешь использовать, модифицировать и перепродавать.
