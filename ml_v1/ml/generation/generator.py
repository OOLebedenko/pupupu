"""Асинхронная генерация и проверка ответов модели."""

import asyncio
import logging
import re
from typing import TYPE_CHECKING

from tqdm.asyncio import tqdm

from .config import Config
from .models import AnnotatedText, GeneratedText, GenerationTask
from .prompts import build_user_prompt

if TYPE_CHECKING:
    from .client import AsyncLLMClient


async def generate_one(client: "AsyncLLMClient", task: GenerationTask, config: Config, semaphore: asyncio.Semaphore, logger: logging.Logger) -> GeneratedText | None:
    """Получить корректный текст и полную разметку."""
    prompt: str = build_user_prompt(task)
    feedback: str = ""
    # Ограничиваем одновременно выполняемые запросы к серверу.
    async with semaphore:
        for attempt in range(1, config.validation_attempts + 1):
            try:
                raw: str = await client.send_message(prompt + feedback, temperature=config.temperature)
                # Допускаем только целый JSON или одну обёртку Markdown.
                match: re.Match[str] | None = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", raw.strip(), re.DOTALL | re.IGNORECASE)
                sample: AnnotatedText = AnnotatedText.model_validate_json(match.group(1) if match else raw.strip())
                task.check_response(sample)
                return GeneratedText(**sample.model_dump(), topic=task.topic, style=task.style, keywords=task.keywords)
            except (ValueError, TypeError, AttributeError) as error:
                # Повторяем запрос, не превращая ошибки разметки в O.
                feedback = f"\nПредыдущий ответ отклонён: {error}. Сгенерируй корректный JSON заново."
                logger.warning(f"{task.topic}/{task.style}, попытка {attempt}: {error}")
            except Exception as error:
                # Сетевые повторы выполняет сам клиент.
                logger.error(f"Ошибка клиента {task.topic}/{task.style}: {type(error).__name__}")
                return None
    logger.error(f"Исчерпаны попытки: {task.topic}/{task.style}, {task.keywords}")
    return None


async def generate_batch(client: "AsyncLLMClient", tasks: list[GenerationTask], config: Config, logger: logging.Logger) -> list[GeneratedText | None]:
    """Выполнить задачи одного стиля с ограниченным параллелизмом."""
    semaphore: asyncio.Semaphore = asyncio.Semaphore(config.max_concurrent_requests)
    return list(await tqdm.gather(*(generate_one(client, task, config, semaphore, logger) for task in tasks), desc=tasks[0].style))
