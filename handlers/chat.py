"""Хендлеры пользователя: /start, /reset и сам диалог с нейросетью."""
from services.gate import RequestGate
import re

from aiogram import F, Router
from aiogram.enums import ChatAction
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

from config import Config, today
from database import Database
from services.ai import AIService

router = Router()

TG_LIMIT = 4000  # лимит Telegram — 4096 символов, берём с запасом

# Пока боту генерируется ответ, новые сообщения того же пользователя ждут
# своей очереди — иначе история в БД перемешается.
gate = RequestGate()


def _split(text: str, size: int = TG_LIMIT) -> list[str]:
    """Режет длинный ответ на части под лимит Telegram."""
    return [text[i:i + size] for i in range(0, len(text), size)] or [""]


def _clean(text: str) -> str:
    """Убирает Markdown, который модели любят вставлять, даже если просили не надо.

    Ответ отправляется обычным текстом, поэтому **жирный**, ### заголовки
    и «* пункты» иначе показались бы пользователю как есть, со звёздочками.
    """
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)              # **жирный** -> жирный
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.M)          # ### Заголовок
    text = re.sub(r"^(\s*)[*•]\s+", r"\1— ", text, flags=re.M)  # * пункт -> — пункт
    return text.strip()


@router.message(CommandStart())
async def cmd_start(message: Message, db: Database, config: Config):
    await db.upsert_user(
        message.from_user.id, message.from_user.username, message.from_user.first_name
    )
    await message.answer(
        "🤖 Привет! Я ИИ-ассистент.\n\n"
        "Просто напишите вопрос — я отвечу. Я помню контекст диалога, "
        "поэтому можно задавать уточняющие вопросы.\n\n"
        "Команды:\n"
        "/reset — начать диалог заново (очистить память)\n\n"
        f"ℹ️ Это демо-версия: до {config.daily_limit} сообщений в день."
    )


@router.message(Command("reset"))
async def cmd_reset(message: Message, db: Database):
    async with gate.dialogue(message.from_user.id):
        await db.clear_history(message.from_user.id)
        await message.answer("🧹 История очищена. Начнём с чистого листа!")


@router.message(F.text)
async def chat(message: Message, db: Database, ai: AIService, config: Config):
    user_id = message.from_user.id
    async with gate.dialogue(user_id):
        denial = await gate.reserve(db, user_id, today(config), config)
        if denial:
            await message.answer(denial)
            return
        # Регистрируем пользователя (на случай, если /start не нажимали).
        await db.upsert_user(user_id, message.from_user.username, message.from_user.first_name)

        # 1. Сохраняем вопрос.
        await db.add_message(user_id, "user", message.text)


        # 2. Показываем «печатает…», пока ждём нейросеть.
        await message.bot.send_chat_action(message.chat.id, ChatAction.TYPING)

        # 3. Собираем контекст и спрашиваем модель.
        history = await db.get_history(user_id, config.history_limit)
        answer = _clean(await ai.generate(history))

        # 4. Сохраняем ответ и отправляем (с разбивкой, если длинный).
        # parse_mode=None: ответ модели — обычный текст. С HTML любой символ «<»
        # в ответе (например, «a < b») ломал бы отправку сообщения.
        await db.add_message(user_id, "assistant", answer)
        for chunk in _split(answer):
            await message.answer(chunk, parse_mode=None)
