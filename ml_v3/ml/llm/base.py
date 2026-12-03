from __future__ import annotations
import asyncio
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, TypeAlias
if TYPE_CHECKING:
    from llmclient import AsyncLLMClient

RequestFunction: TypeAlias = Callable[['AsyncLLMClient', str], Awaitable[str]]


class AsyncLLMClientAdapter:
    def __init__(self, client: AsyncLLMClient, request: RequestFunction,
                 concurrency: int = 4, retries: int = 3) -> None:
        self.client, self.request = client, request
        self.semaphore = asyncio.Semaphore(concurrency)
        self.retries = retries

    async def generate(self, prompt: str) -> str:
        for attempt in range(self.retries+1):
            try:
                async with self.semaphore:
                    response = await self.request(self.client, prompt)
                if not isinstance(response, str) or not response.strip():
                    raise ValueError('LLM response must be nonempty text')
                return response
            except (TimeoutError, ConnectionError) as exc:
                if attempt == self.retries:
                    raise
                await asyncio.sleep(min(2**attempt, 10))
        raise RuntimeError('Unreachable')
