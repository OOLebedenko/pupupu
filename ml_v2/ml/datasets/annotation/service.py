from collections.abc import AsyncIterator, Iterable

from ml.config import AnnotationConfig
from ml.domain.models import AnnotationSample, TextExample
from ml.domain.protocols import LLMClient
from ml.llm.prompts import PromptBuilder


class AnnotationService:
    def __init__(self, client: LLMClient, prompts: PromptBuilder) -> None:
        raise NotImplementedError

    async def annotate_batch(self, examples: list[TextExample]) -> list[AnnotationSample]:
        raise NotImplementedError

    def annotate(
        self, examples: Iterable[TextExample], config: AnnotationConfig
    ) -> AsyncIterator[AnnotationSample]:
        """Return an async iterator; ensure returned IDs match requested IDs."""
        raise NotImplementedError
