"""Хендлеры администратора."""
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from config import Config, today
from database import Database

router = Router()


@router.message(Command("stats"))
async def cmd_stats(message: Message, db: Database, config: Config):
    if message.from_user.id != config.admin_id:
        return
    stats = await db.get_stats(today(config))
    await message.answer(
        "📊 <b>Статистика бота</b>\n\n"
        f"👥 Пользователей: <b>{stats['users']}</b>\n"
        f"💬 Сообщений в диалогах: <b>{stats['messages']}</b>\n"
        f"⚡ Запросов к нейросети сегодня: <b>{stats['today']}</b> "
        f"из {config.global_daily_limit}"
    )
