import json
import logging
from pathlib import Path
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from ml.config import PipelineConfig
from ml.datasets.annotation.service import AnnotationService
from ml.datasets.assembly.service import DatasetAssemblyService
from ml.datasets.assembly.splitter import DatasetSplitter
from ml.datasets.generation.service import GenerationService
from ml.datasets.preprocessing.bio import BIOEncoder
from ml.datasets.preprocessing.tokenizer import RegexWordTokenizer
from ml.datasets.sources.conll import ConllSource
from ml.datasets.sources.jsonl import JsonlSource
from ml.datasets.storage import JsonlStorage
from ml.domain.models import TextExample, AnnotationSample, DatasetSample, DatasetSplits
from ml.domain.labels import LABEL2ID
from ml.llm.prompts import PromptBuilder
from ml.llm.provider import create_llm_client

logger = logging.getLogger(__name__)


class DatasetPipeline:
    def __init__(self, config: PipelineConfig, assembly: DatasetAssemblyService,
                 generation: GenerationService | None = None, annotation: AnnotationService | None = None) -> None:
        self.config, self.assembly = config, assembly
        self.generation, self.annotation = generation, annotation
        self.generated = JsonlStorage(config.paths.generated, TextExample)
        self.annotated = JsonlStorage(config.paths.annotated, AnnotationSample)

    async def generate(self) -> None:
        if self.generation is None:
            raise RuntimeError('Generation requires LLM')
        if self.generated.exists() and not self.config.overwrite_generated:
            raise FileExistsError(f'{self.generated.path} exists. To regenerate, set overwrite_generated=true. To keep it, run annotate_dataset.')
        self.generated.write([])
        # Each successful example is persisted; a failed run leaves the partial file.
        count = 0
        async for record in self.generation.generate(self.config.generation):
            self.generated.append(record)
            count += 1
        logger.info('Generated %d examples', count)

    async def annotate(self) -> None:
        if self.annotation is None:
            raise RuntimeError('Annotation requires LLM')
        generated = list(self.generated.read())
        by_id = {e.id: e for e in generated}
        if len(by_id) != len(generated):
            raise ValueError('Duplicate generated IDs')
        done = {}
        if self.annotated.exists():
            for sample in self.annotated.read():
                if sample.id in done:
                    raise ValueError('Duplicate annotation ID')
                old = by_id.get(sample.id)
                if old is not None and old.text == sample.text and old.metadata == sample.metadata:
                    done[sample.id] = sample
            # Remove stale annotations when generation was replaced.
            self.annotated.write(done.values())
        else:
            self.annotated.write([])
        async for sample in self.annotation.annotate((e for e in generated if e.id not in done), self.config.annotation):
            self.annotated.append(sample)
            done[sample.id] = sample
        logger.info('Annotated %d examples', len(done))

    def build(self) -> DatasetSplits:
        synthetic = []
        if self.config.include_synthetic:
            generated = {s.id: s for s in self.generated.read()}
            synthetic = list(self.annotated.read())
            if len(synthetic) != len(generated) or {s.id for s in synthetic} != set(generated):
                raise ValueError('Annotations incomplete or stale; run annotate_dataset')
            if any(s.text != generated[s.id].text or s.metadata != generated[s.id].metadata for s in synthetic):
                raise ValueError('Annotation source mismatch')
        splits = self.assembly.build(synthetic)
        output = self.config.paths.processed
        for name in ('train', 'validation', 'test'):
            records = getattr(splits, name)
            JsonlStorage(output / f'{name}.jsonl', DatasetSample).write(records)
            logger.info('%s: %d samples', name, len(records))
        (output / 'labels.json').write_text(json.dumps(LABEL2ID, indent=2)+'\n', encoding='utf-8')
        return splits

    async def run(self) -> DatasetSplits:
        if self.config.include_synthetic:
            await self.generate()
            await self.annotate()
        return self.build()


@asynccontextmanager
async def create_pipeline(config: PipelineConfig, use_llm: bool = True) -> AsyncIterator[DatasetPipeline]:
    sources = []
    for spec in config.sources:
        if not spec.fully_annotated:
            raise ValueError(f'{spec.name}: partially annotated source cannot be used as full keyword gold')
        if spec.format == 'conll':
            sources.append(ConllSource(spec.path, spec.name, spec.label_mapping, spec.token_column,
                                       spec.label_column, spec.separator, spec.source_split))
        else:
            sources.append(JsonlSource(spec.path, spec.name, spec.source_split))
    assembly = DatasetAssemblyService(BIOEncoder(RegexWordTokenizer(), config.annotation.strict),
                                      DatasetSplitter(config.split), sources)
    if use_llm:
        prompts = PromptBuilder(Path(__file__).resolve().parents[1] / 'llm/templates')
        async with create_llm_client(config.llm) as client:
            yield DatasetPipeline(config, assembly, GenerationService(client, prompts), AnnotationService(client, prompts))
    else:
        yield DatasetPipeline(config, assembly)
