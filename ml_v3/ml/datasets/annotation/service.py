from collections.abc import AsyncIterator, Iterable
from itertools import islice
from ml.config import AnnotationConfig
from ml.domain.models import AnnotationSample, TextExample
from ml.domain.protocols import LLMClient
from ml.llm.prompts import PromptBuilder
from ml.datasets.annotation.parser import parse_annotation_response


class AnnotationService:
    def __init__(self, client: LLMClient, prompts: PromptBuilder) -> None:
        self.client = client
        self.prompts = prompts

    async def annotate_batch(self, examples: list[TextExample]) -> list[AnnotationSample]:
        if not examples:
            return []
        result = parse_annotation_response(await self.client.generate(self.prompts.annotation(examples)))
        ids = {e.id for e in examples}
        if len(ids) != len(examples) or set(result) != ids:
            raise ValueError('Annotation response IDs do not match request')
        return [AnnotationSample(**e.model_dump(), keywords=result[e.id]) for e in examples]

    async def annotate(self, examples: Iterable[TextExample], config: AnnotationConfig) -> AsyncIterator[AnnotationSample]:
        iterator = iter(examples)
        while batch := list(islice(iterator, config.batch_size)):
            for sample in await self.annotate_batch(batch):
                yield sample
