from collections.abc import Sequence

from ml.config import SplitConfig
from ml.domain.models import DatasetSample, DatasetSplits


class DatasetSplitter:
    def __init__(self, config: SplitConfig) -> None:
        raise NotImplementedError

    def split(self, samples: Sequence[DatasetSample]) -> DatasetSplits:
        """Keep document groups together and respect source_split when present."""
        raise NotImplementedError
