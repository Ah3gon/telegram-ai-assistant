"""Обёртка над OpenAI API.

Вся работа с нейросетью изолирована здесь: если заказчик захочет другую
модель или провайдера — меняется только этот файл.
"""
import logging

from openai import AsyncOpenAI, OpenAIError

logger = logging.getLogger(__name__)

FALLBACK_ANSWER = (
    "⚠️ Не получилось получить ответ от нейросети. "
    "Попробуйте ещё раз через минуту."
)


class AIService:
    def __init__(self, api_key: str, model: str, system_prompt: str):
        self.client = AsyncOpenAI(api_key=api_key)
        self.model = model
        self.system_prompt = system_prompt

    async def generate(self, history: list[dict]) -> str:
        """history — список {'role': 'user'|'assistant', 'content': str}.
        Системный промпт добавляется первым сообщением."""
        messages = [{"role": "system", "content": self.system_prompt}, *history]
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=1000,
                temperature=0.7,
            )
            answer = response.choices[0].message.content
            return answer or FALLBACK_ANSWER
        except OpenAIError as e:
            # Не роняем бота из-за проблем на стороне API (лимиты, сеть и т.п.)
            logger.error("OpenAI API error: %s", e)
            return FALLBACK_ANSWER
