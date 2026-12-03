from collections.abc import Iterable, Sequence

from ml.datasets.assembly.splitter import DatasetSplitter
from ml.datasets.preprocessing.bio import BIOEncoder
from ml.domain.models import AnnotationSample, DatasetSample, DatasetSplits
from ml.domain.protocols import DatasetSource


class DatasetAssemblyService:
    def __init__(
        self, encoder: BIOEncoder, splitter: DatasetSplitter, sources: Sequence[DatasetSource]
    ) -> None:
        raise NotImplementedError

    def prepare_synthetic(self, samples: Iterable[AnnotationSample]) -> Iterable[DatasetSample]:
        raise NotImplementedError

    def load_external(self) -> Iterable[DatasetSample]:
        raise NotImplementedError

    def deduplicate(self, samples: Iterable[DatasetSample]) -> list[DatasetSample]:
        """Detect duplicate text and flag conflicting labels or fixed splits."""
        raise NotImplementedError

    def build(self, synthetic: Iterable[AnnotationSample]) -> DatasetSplits:
        raise NotImplementedError
