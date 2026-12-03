from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from ml.config import PipelineConfig
from ml.datasets.annotation.service import AnnotationService
from ml.datasets.assembly.service import DatasetAssemblyService
from ml.datasets.generation.service import GenerationService
from ml.domain.models import DatasetSplits


class DatasetPipeline:
    def __init__(
        self,
        config: PipelineConfig,
        assembly: DatasetAssemblyService,
        generation: GenerationService | None = None,
        annotation: AnnotationService | None = None,
    ) -> None:
        self.config = config
        self.assembly = assembly
        self.generation = generation
        self.annotation = annotation

    async def generate(self) -> None:
        raise NotImplementedError

    async def annotate(self) -> None:
        raise NotImplementedError

    def build(self) -> DatasetSplits:
        """Build and write splits plus labels.json; no LLM required."""
        raise NotImplementedError

    async def run(self) -> DatasetSplits:
        if self.config.include_synthetic:
            await self.generate()
            await self.annotate()
        return self.build()


@asynccontextmanager
async def create_pipeline(
    config: PipelineConfig, use_llm: bool = True
) -> AsyncIterator[DatasetPipeline]:
    """Composition root: instantiate components, reject partial gold, own client lifetime."""
    raise NotImplementedError("Wire the concrete services after implementing them")
    yield  # pragma: no cover; marks this stub as an async generator
