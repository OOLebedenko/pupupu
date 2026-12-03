from collections.abc import Iterator
from pathlib import Path

from ml.domain.models import DatasetSample


class JsonlSource:
    def __init__(self, path: Path, source_name: str) -> None:
        raise NotImplementedError

    def load(self) -> Iterator[DatasetSample]:
        """Read examples already in the canonical DatasetSample schema."""
        raise NotImplementedError
