from collections.abc import Iterator
from typing import Protocol

from ml.domain.models import DatasetSample, Token


class LLMClient(Protocol):
    async def generate(self, prompt: str) -> str: ...


class DatasetSource(Protocol):
    def load(self) -> Iterator[DatasetSample]: ...


class WordTokenizer(Protocol):
    def tokenize(self, text: str) -> list[Token]: ...
