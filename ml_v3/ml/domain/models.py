from typing import Literal

from pydantic import BaseModel

from ml.domain.labels import KeywordTag


SplitName = Literal["train", "validation", "test"]


class SampleMetadata(BaseModel):
    source: str
    document_id: str
    domain: str | None = None
    language: str = "ru"
    source_split: SplitName | None = None
    split_group: str | None = None


class TextExample(BaseModel):
    id: str
    text: str
    metadata: SampleMetadata


class AnnotationSample(TextExample):
    keywords: list[str]


class DatasetSample(AnnotationSample):
    tokens: list[str]
    kw_tags: list[KeywordTag]


class Token(BaseModel):
    text: str
    start: int  # inclusive
    end: int    # exclusive


class KeywordSpan(BaseModel):
    start: int
    end: int
    text: str


class DatasetSplits(BaseModel):
    train: list[DatasetSample]
    validation: list[DatasetSample]
    test: list[DatasetSample]
