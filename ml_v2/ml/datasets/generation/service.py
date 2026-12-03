from collections.abc import AsyncIterator

from ml.config import GenerationConfig, GenerationTask
from ml.domain.models import TextExample
from ml.domain.protocols import LLMClient
from ml.llm.prompts import PromptBuilder


class GenerationService:
    def __init__(self, client: LLMClient, prompts: PromptBuilder) -> None:
        raise NotImplementedError

    async def generate_batch(self, task: GenerationTask, count: int) -> list[TextExample]:
        raise NotImplementedError

    def generate(self, config: GenerationConfig) -> AsyncIterator[TextExample]:
        """Return an async iterator; implementation can be an async generator."""
        raise NotImplementedError
