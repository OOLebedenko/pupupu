from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

from ml.config import LLMConfig
from ml.domain.protocols import LLMClient

if TYPE_CHECKING:
    from llmclient import AsyncLLMClient


def create_native_client(config: LLMConfig) -> AsyncLLMClient:
    # Keep the actual dependency lazy: importing the scaffold does not require it.
    from llmclient import AsyncLLMClient  # noqa: F401

    raise NotImplementedError("Inspect AsyncLLMClient constructor before implementing")


async def request_completion(client: AsyncLLMClient, prompt: str) -> str:
    raise NotImplementedError("Inspect AsyncLLMClient request and response API")


@asynccontextmanager
async def create_llm_client(config: LLMConfig) -> AsyncIterator[LLMClient]:
    raise NotImplementedError("Implement client lifecycle using the actual library API")
    yield  # pragma: no cover; marks this stub as an async generator
