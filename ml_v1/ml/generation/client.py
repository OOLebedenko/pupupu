"""Независимый асинхронный клиент локального сервера."""

import asyncio
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx

from .config import Config
from .prompts import build_system_prompt


class AsyncLLMClient:
    """Отправляет независимые запросы без истории диалога."""

    def __init__(self, config: Config, http: httpx.AsyncClient) -> None:
        """Сохранить настройки и открытое соединение.

        :param config: Настройки генерации.
        :param http: Клиент, управляемый внешним контекстом.
        """
        # Конфигурация определяет лимиты каждого запроса.
        self._config: Config = config
        # Пул соединений переиспользуется параллельными задачами.
        self._http: httpx.AsyncClient = http

    async def send_message(self, prompt: str, temperature: float) -> str:
        """Получить текстовый ответ через совместимый API.

        :param prompt: Пользовательский запрос.
        :param temperature: Температура генерации.
        :return: Содержимое ответа.
        """
        config: Config = self._config
        payload: dict[str, Any] = {
            "model": config.model_name,
            "messages": [
                {"role": "system", "content": build_system_prompt()},
                {"role": "user", "content": prompt},
            ],
            "temperature": temperature,
            "max_tokens": config.max_tokens,
        }
        # Не все шаблоны моделей поддерживают управление reasoning.
        if config.enable_thinking is not None:
            payload["chat_template_kwargs"] = {"enable_thinking": config.enable_thinking}
        # Повторяем только временные сетевые ошибки; 4xx обычно требуют настройки.
        for attempt in range(config.max_retries):
            try:
                response: httpx.Response = await self._http.post(
                    f"{config.llm_url.rstrip('/')}/chat/completions", json=payload
                )
                response.raise_for_status()
                content: Any = response.json()["choices"][0]["message"]["content"]
                if not isinstance(content, str):
                    raise ValueError("Сервер не вернул текстовый ответ")
                return content
            except httpx.HTTPStatusError as error:
                if error.response.status_code not in (408, 429) and error.response.status_code < 500:
                    raise
                if attempt + 1 == config.max_retries:
                    raise
            except httpx.RequestError:
                if attempt + 1 == config.max_retries:
                    raise
            await asyncio.sleep(min(2 ** attempt, 8))
        raise RuntimeError("Исчерпаны попытки сетевого запроса")


@asynccontextmanager
async def open_client(config: Config) -> AsyncIterator[Any]:
    """Открыть встроенный или существующий проектный клиент.

    :param config: Настройки подключения.
    :return: Клиент с методом отправки сообщения.
    """
    key: str | None = os.getenv(config.api_key_env)
    # Внутренний клиент сохраняется как необязательная точка интеграции.
    if config.client_backend == "project":
        from llmclient import AsyncLLMClient as ProjectClient

        client: Any = ProjectClient(
            base_url=config.llm_url, model_name=config.model_name, api_key=key,
            system_msg=build_system_prompt(), num_retries=config.max_retries,
            temperature=config.temperature, enable_thinking=False,
        )
        try:
            yield client
        finally:
            # Если библиотека предоставляет асинхронное закрытие, освобождаем ресурсы.
            close: Any = getattr(client, "aclose", None)
            if close is not None:
                await close()
        return
    headers: dict[str, str] = {"Authorization": f"Bearer {key}"} if key else {}
    async with httpx.AsyncClient(headers=headers, timeout=config.timeout, trust_env=False) as http:
        yield AsyncLLMClient(config, http)
