"""Конфигурация. Всё берётся из переменных окружения (.env)."""
import os
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from dotenv import load_dotenv

load_dotenv()


@dataclass
class Config:
    bot_token: str
    admin_id: int
    database_url: str       
    openai_api_key: str
    openai_model: str = "gpt-4o-mini"

    # Сколько последних сообщений диалога отправлять модели как контекст.
    # Больше = бот лучше «помнит», но каждый запрос дороже.
    history_limit: int = 20

    # Лимиты защищают баланс API: бот публичный, а каждый ответ стоит денег.
    daily_limit: int = 20           # запросов в день на одного пользователя
    global_daily_limit: int = 300   # запросов в день на всех вместе
    tz_offset_hours: int = 3        # часовой пояс, по которому считается «день» (МСК)

    # Системный промпт задаёт «личность» бота — главная точка кастомизации
    # под заказчика (юрист, продавец, консультант салона и т.д.).
    system_prompt: str = (
        "Ты — дружелюбный ИИ-ассистент компании. Отвечай кратко, по делу "
        "и на языке собеседника. Если не знаешь ответа — честно скажи об этом."
    )


def load_config() -> Config:
    token = os.getenv("BOT_TOKEN")
    api_key = os.getenv("OPENAI_API_KEY")
    if not token or not api_key:
        raise RuntimeError(
            "Заполните .env: нужны BOT_TOKEN и OPENAI_API_KEY "
            "(см. .env.example)."
        )
    return Config(
        bot_token=token,
        admin_id=int(os.getenv("ADMIN_ID", "0")),
        database_url=os.environ["DATABASE_URL"],
        openai_api_key=api_key,
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        system_prompt=os.getenv("SYSTEM_PROMPT") or Config.system_prompt,
        daily_limit=int(os.getenv("DAILY_LIMIT", "20")),
        global_daily_limit=int(os.getenv("GLOBAL_DAILY_LIMIT", "300")),
        tz_offset_hours=int(os.getenv("TZ_OFFSET_HOURS", "3")),
    )


def today(config: Config) -> date:
    """Текущая дата в часовом поясе бота (сервер обычно живёт в UTC)."""
    tz = timezone(timedelta(hours=config.tz_offset_hours))
    return datetime.now(tz).date()

