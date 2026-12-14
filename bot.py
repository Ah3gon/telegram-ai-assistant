"""Точка входа. Перед запуском применяются миграции Alembic
(в Docker это делает команда контейнера, локально: alembic upgrade head)."""
import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from config import load_config
from database import Database
from handlers import admin, chat
from services.ai import AIService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)


async def main() -> None:
    config = load_config()

    db = Database(config.database_url)
    ai = AIService(config.openai_api_key, config.openai_model, config.system_prompt)

    bot = Bot(
        token=config.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher()
    dp["db"] = db
    dp["ai"] = ai
    dp["config"] = config

    dp.include_router(admin.router)
    dp.include_router(chat.router)

    logging.info("AI-бот запущен")
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logging.info("Бот остановлен")
