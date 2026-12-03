from collections.abc import AsyncIterator
from uuid import uuid4
from ml.config import GenerationConfig, GenerationTask
from ml.domain.models import SampleMetadata, TextExample
from ml.domain.protocols import LLMClient
from ml.llm.prompts import PromptBuilder
from ml.datasets.generation.parser import parse_generation_response


class GenerationService:
    def __init__(self, client: LLMClient, prompts: PromptBuilder) -> None:
        self.client = client
        self.prompts = prompts

    async def generate_batch(self, task: GenerationTask, count: int) -> list[TextExample]:
        response = await self.client.generate(self.prompts.generation(task.domain, task.description, count))
        texts = parse_generation_response(response)
        if len(texts) != count:
            raise ValueError(f'Expected {count} texts, received {len(texts)}')
        result = []
        for text in texts:
            uid = uuid4().hex
            result.append(TextExample(id=uid, text=text, metadata=SampleMetadata(
                source='synthetic', document_id=uid, domain=task.domain)))
        return result

    async def generate(self, config: GenerationConfig) -> AsyncIterator[TextExample]:
        for task in config.tasks:
            for start in range(0, task.count, config.batch_size):
                count = min(config.batch_size, task.count - start)
                for example in await self.generate_batch(task, count):
                    yield example
