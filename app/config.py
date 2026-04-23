"""Application configuration loaded from environment / .env file."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


@dataclass(frozen=True)
class Tariff:
    """Описывает один тариф подписки или разовую покупку."""

    code: str
    title: str
    days: int  # 0 = разовая покупка
    questions_per_day: int  # -1 = безлимит, 0 = без изменений
    reveals: int  # -1 = безлимит, 0 = без изменений
    no_ads: bool
    price_stars: int
    price_rub: int

    @property
    def is_one_time(self) -> bool:
        return self.days == 0

    @property
    def price_rub_decimal(self) -> str:
        return f"{self.price_rub:.2f}"


def _parse_tariffs(raw: str) -> tuple[Tariff, ...]:
    tariffs: list[Tariff] = []
    for chunk in raw.split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        parts = chunk.split("|")
        if len(parts) != 8:
            raise ValueError(
                "Неверный формат TARIFFS. Ожидается "
                "КОД|НАЗВАНИЕ|ДНИ|ВОПРОСЫ_В_ДЕНЬ|РАСКРЫТИЙ|БЕЗ_РЕКЛАМЫ|ЗВЁЗДЫ|РУБ"
            )
        code, title, days, qpd, reveals, no_ads, stars, rub = parts
        tariffs.append(
            Tariff(
                code=code.strip(),
                title=title.strip(),
                days=int(days),
                questions_per_day=int(qpd),
                reveals=int(reveals),
                no_ads=bool(int(no_ads)),
                price_stars=int(stars),
                price_rub=int(rub),
            )
        )
    return tuple(tariffs)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Telegram
    bot_token: str = Field(alias="BOT_TOKEN")
    bot_username: str = Field(alias="BOT_USERNAME")
    admin_ids: str = Field(default="", alias="ADMIN_IDS")

    # Database
    database_url: str = Field(
        default="sqlite+aiosqlite:///./data/bot.db",
        alias="DATABASE_URL",
    )

    # Limits
    free_daily_questions: int = Field(default=5, alias="FREE_DAILY_QUESTIONS")
    free_reveals_total: int = Field(default=0, alias="FREE_REVEALS_TOTAL")

    # Tariffs
    tariffs_raw: str = Field(
        default=(
            "premium|Premium (30 дней)|30|-1|10|1|150|299;"
            "vip|VIP (30 дней)|30|-1|-1|1|400|799;"
            "reveal1|Раскрыть 1 отправителя|0|0|1|0|50|99"
        ),
        alias="TARIFFS",
    )

    # Referrals
    referral_bonus_reveals: int = Field(default=1, alias="REFERRAL_BONUS_REVEALS")

    # Admin panel
    admin_web_enabled: bool = Field(default=True, alias="ADMIN_WEB_ENABLED")
    admin_web_host: str = Field(default="0.0.0.0", alias="ADMIN_WEB_HOST")
    admin_web_port: int = Field(default=8080, alias="ADMIN_WEB_PORT")
    admin_username: str = Field(default="admin", alias="ADMIN_USERNAME")
    admin_password: str = Field(default="change-me-please", alias="ADMIN_PASSWORD")
    admin_session_secret: str = Field(
        default="change-me-change-me-change-me-32chars",
        alias="ADMIN_SESSION_SECRET",
    )

    # YooKassa
    yookassa_shop_id: str = Field(default="", alias="YOOKASSA_SHOP_ID")
    yookassa_secret_key: str = Field(default="", alias="YOOKASSA_SECRET_KEY")
    yookassa_return_url: str = Field(
        default="https://t.me/", alias="YOOKASSA_RETURN_URL"
    )
    yookassa_currency: str = Field(default="RUB", alias="YOOKASSA_CURRENCY")

    # Webhook
    webhook_host: str = Field(default="", alias="WEBHOOK_HOST")
    webhook_path: str = Field(default="/yookassa/webhook", alias="WEBHOOK_PATH")

    # Misc
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    anon_id_length: int = Field(default=6, alias="ANON_ID_LENGTH")
    ad_footer_enabled: bool = Field(default=True, alias="AD_FOOTER_ENABLED")

    @property
    def admin_id_set(self) -> frozenset[int]:
        result: set[int] = set()
        for chunk in self.admin_ids.split(","):
            chunk = chunk.strip()
            if chunk:
                result.add(int(chunk))
        return frozenset(result)

    @property
    def tariffs(self) -> tuple[Tariff, ...]:
        return _parse_tariffs(self.tariffs_raw)

    def tariff_by_code(self, code: str) -> Tariff | None:
        for t in self.tariffs:
            if t.code == code:
                return t
        return None

    @property
    def yookassa_enabled(self) -> bool:
        return bool(self.yookassa_shop_id and self.yookassa_secret_key)

    @property
    def webhook_enabled(self) -> bool:
        return bool(self.webhook_host)

    @property
    def share_link(self) -> str:
        """Базовая часть личной ссылки пользователя (без payload)."""
        return f"https://t.me/{self.bot_username}"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
