"""ORM-модели (SQLAlchemy 2.0).

ВАЖНО: Telegram user_id не влезает в обычный INTEGER (int32) —
поэтому везде BigInteger. Это классическая ошибка новичков,
которая всплывает в проде на реальных пользователях.
"""
from datetime import date, datetime

from sqlalchemy import BigInteger, Date, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# На Postgres автоинкрементный PK будет BIGSERIAL, а в тестах на sqlite —
# INTEGER (только он автоинкрементится в sqlite). Стандартный приём
# для кода, который гоняют в тестах на sqlite, а в проде — на Postgres.
BigIntPK = BigInteger().with_variant(Integer, "sqlite")


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    # PK = сам Telegram ID (autoincrement не нужен).
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    username: Mapped[str | None] = mapped_column(String(64))
    first_name: Mapped[str | None] = mapped_column(String(128))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Message(Base):
    """Одно сообщение диалога: либо пользователя (role='user'),
    либо модели (role='assistant'). Из них собирается контекст для OpenAI."""
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String(16))   # 'user' | 'assistant'
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class DailyUsage(Base):
    """Сколько запросов к нейросети пользователь сделал за день.

    Отдельная таблица, а не подсчёт по messages: /reset удаляет историю,
    и лимит иначе можно было бы обнулить, просто очистив диалог.
    """
    __tablename__ = "daily_usage"

    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    count: Mapped[int] = mapped_column(Integer, default=0)
