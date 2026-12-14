"""Координация запросов в одном процессе polling."""
import asyncio
from weakref import WeakValueDictionary


class RequestGate:
    def __init__(self):
        self._users = WeakValueDictionary()
        self._quota = asyncio.Lock()

    def dialogue(self, user_id: int) -> asyncio.Lock:
        # Активные задачи держат сильные ссылки до выхода из async with.
        return self._users.setdefault(user_id, asyncio.Lock())

    async def reserve(self, db, user_id, day, config):
        # Вызов модели и отправка в Telegram выполняются вне общей блокировки.
        async with self._quota:
            if user_id != config.admin_id:
                used, total = await db.get_usage(user_id, day)
                if used >= config.daily_limit:
                    return "⏳ Лимит сообщений на сегодня исчерпан. Попробуйте завтра!"
                if total >= config.global_daily_limit:
                    return "⏳ Общий лимит бота исчерпан. Попробуйте завтра!"
            await db.increment_usage(user_id, day)
            return None
