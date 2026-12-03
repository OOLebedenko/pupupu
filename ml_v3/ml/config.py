import math
import tomllib
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator

from ml.domain.models import SplitName


class LLMConfig(BaseModel):
    backend: Literal["llmclient", "openai_compatible", "demo"] = "llmclient"
    binding_module: str | None = None
    base_url: str
    model: str
    temperature: float = 0.7
    max_tokens: int = Field(default=2048, gt=0)
    timeout: float = Field(default=120.0, gt=0)
    concurrency: int = Field(default=4, gt=0)
    retries: int = Field(default=3, ge=0)


class GenerationTask(BaseModel):
    domain: str
    description: str
    count: int = Field(gt=0)


class GenerationConfig(BaseModel):
    tasks: list[GenerationTask]
    batch_size: int = Field(default=5, gt=0)


class AnnotationConfig(BaseModel):
    batch_size: int = Field(default=1, gt=0)
    strict: bool = True


class SourceConfig(BaseModel):
    name: str
    format: Literal["conll", "jsonl"]
    path: Path
    label_mapping: dict[str, str] = Field(default_factory=dict)
    token_column: int = 0
    label_column: int = -1
    separator: str | None = None
    source_split: SplitName | None = None
    fully_annotated: bool = False  # partial NER must not be used as full keyword gold


class SplitConfig(BaseModel):
    train: float = Field(default=0.8, ge=0, le=1)
    validation: float = Field(default=0.1, ge=0, le=1)
    test: float = Field(default=0.1, ge=0, le=1)
    seed: int = 42

    @model_validator(mode="after")
    def check_ratios(self) -> Self:
        if not math.isclose(self.train + self.validation + self.test, 1.0):
            raise ValueError("Split ratios must sum to 1")
        return self


class PathsConfig(BaseModel):
    generated: Path
    annotated: Path
    processed: Path


class PipelineConfig(BaseModel):
    llm: LLMConfig
    generation: GenerationConfig
    annotation: AnnotationConfig
    split: SplitConfig
    paths: PathsConfig
    sources: list[SourceConfig] = Field(default_factory=list)
    include_synthetic: bool = True
    overwrite_generated: bool = False


def load_config(path: Path) -> PipelineConfig:
    with path.open("rb") as file:
        return PipelineConfig.model_validate(tomllib.load(file))
