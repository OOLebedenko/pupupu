from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, TypeAlias

if TYPE_CHECKING:
    from llmclient import AsyncLLMClient


RequestFunction: TypeAlias = Callable[["AsyncLLMClient", str], Awaitable[str]]


class AsyncLLMClientAdapter:
    """Normalize responses and optionally handle concurrency/retries."""

    def __init__(
        self,
        client: AsyncLLMClient,
        request: RequestFunction,
        concurrency: int = 4,
        retries: int = 3,
    ) -> None:
        raise NotImplementedError

    async def generate(self, prompt: str) -> str:
        raise NotImplementedError
