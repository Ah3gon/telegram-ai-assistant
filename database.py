"""Слой БД: пользователи, история диалогов, дневные лимиты, статистика."""
from datetime import date

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from models import DailyUsage, Message, User


class Database:
    def __init__(self, url: str):
        self.engine = create_async_engine(url, echo=False)
        self.session = async_sessionmaker(self.engine, expire_on_commit=False)

    async def upsert_user(self, user_id: int, username: str | None, first_name: str | None) -> None:
        """Создаёт пользователя или обновляет username/имя (Postgres UPSERT)."""
        stmt = pg_insert(User).values(
            id=user_id, username=username, first_name=first_name
        ).on_conflict_do_update(
            index_elements=[User.id],
            set_={"username": username, "first_name": first_name},
        )
        async with self.session() as s:
            await s.execute(stmt)
            await s.commit()

    async def add_message(self, user_id: int, role: str, content: str) -> None:
        async with self.session() as s:
            s.add(Message(user_id=user_id, role=role, content=content))
            await s.commit()

    async def get_history(self, user_id: int, limit: int) -> list[dict]:
        """Последние `limit` сообщений в хронологическом порядке —
        формат сразу под OpenAI: [{'role': ..., 'content': ...}]."""
        async with self.session() as s:
            result = await s.execute(
                select(Message)
                .where(Message.user_id == user_id)
                .order_by(Message.id.desc())
                .limit(limit)
            )
            rows = list(result.scalars().all())
        rows.reverse()  # выбрали с конца — возвращаем в прямом порядке
        return [{"role": m.role, "content": m.content} for m in rows]

    async def clear_history(self, user_id: int) -> int:
        """Стирает контекст диалога (команда /reset). Возвращает число удалённых."""
        async with self.session() as s:
            result = await s.execute(delete(Message).where(Message.user_id == user_id))
            await s.commit()
            return result.rowcount

    # ---------- дневные лимиты ----------
    async def get_usage(self, user_id: int, day: date) -> tuple[int, int]:
        """(запросов пользователя за день, запросов всех пользователей за день)."""
        async with self.session() as s:
            mine = (await s.execute(
                select(DailyUsage.count).where(
                    DailyUsage.user_id == user_id, DailyUsage.day == day
                )
            )).scalar_one_or_none() or 0
            total = (await s.execute(
                select(func.coalesce(func.sum(DailyUsage.count), 0))
                .where(DailyUsage.day == day)
            )).scalar_one()
        return mine, int(total)

    async def increment_usage(self, user_id: int, day: date) -> None:
        """+1 запрос за день. UPSERT атомарен: две параллельные вставки не сломаются."""
        stmt = pg_insert(DailyUsage).values(user_id=user_id, day=day, count=1)
        stmt = stmt.on_conflict_do_update(
            index_elements=[DailyUsage.user_id, DailyUsage.day],
            set_={"count": DailyUsage.count + 1},
        )
        async with self.session() as s:
            await s.execute(stmt)
            await s.commit()

    async def get_stats(self, day: date | None = None) -> dict:
        """Статистика для админа."""
        async with self.session() as s:
            users = (await s.execute(select(func.count(User.id)))).scalar_one()
            messages = (await s.execute(select(func.count(Message.id)))).scalar_one()
            today = 0
            if day is not None:
                today = (await s.execute(
                    select(func.coalesce(func.sum(DailyUsage.count), 0))
                    .where(DailyUsage.day == day)
                )).scalar_one()
        return {"users": users, "messages": messages, "today": int(today)}
