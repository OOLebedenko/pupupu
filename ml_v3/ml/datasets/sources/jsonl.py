from collections.abc import Iterator
from pathlib import Path
from ml.domain.models import DatasetSample, SplitName
from ml.datasets.storage import JsonlStorage
from ml.datasets.preprocessing.validation import validate_sample


class JsonlSource:
    def __init__(self, path: Path, source_name: str, source_split: SplitName | None = None) -> None:
        self.path, self.source_name, self.source_split = path, source_name, source_split

    def load(self) -> Iterator[DatasetSample]:
        for sample in JsonlStorage(self.path, DatasetSample).read():
            if self.source_split and sample.metadata.source_split and self.source_split != sample.metadata.source_split:
                raise ValueError(f'{sample.id}: conflicting source split')
            metadata = sample.metadata.model_copy(update={'source': self.source_name,
                'source_split': self.source_split or sample.metadata.source_split})
            sample = sample.model_copy(update={'metadata': metadata})
            validate_sample(sample)
            yield sample
