from collections.abc import Iterator
from pathlib import Path

from ml.domain.models import DatasetSample, SplitName


class ConllSource:
    def __init__(
        self,
        path: Path,
        source_name: str,
        label_mapping: dict[str, str],
        token_column: int = 0,
        label_column: int = -1,
        separator: str | None = None,
        source_split: SplitName | None = None,
    ) -> None:
        raise NotImplementedError

    def load(self) -> Iterator[DatasetSample]:
        """Preserve external token boundaries; normalize tags to BIO2."""
        raise NotImplementedError
