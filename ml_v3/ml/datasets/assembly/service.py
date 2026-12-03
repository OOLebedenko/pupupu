import unicodedata
import hashlib
import json
from collections.abc import Iterable, Sequence
from ml.datasets.assembly.splitter import DatasetSplitter
from ml.datasets.preprocessing.bio import BIOEncoder
from ml.datasets.preprocessing.validation import validate_sample
from ml.domain.models import AnnotationSample, DatasetSample, DatasetSplits
from ml.domain.protocols import DatasetSource


def text_key(text: str) -> str:
    return ' '.join(unicodedata.normalize('NFC', text).split())


class DatasetAssemblyService:
    def __init__(self, encoder: BIOEncoder, splitter: DatasetSplitter, sources: Sequence[DatasetSource]) -> None:
        self.encoder, self.splitter, self.sources = encoder, splitter, sources

    def prepare_synthetic(self, samples: Iterable[AnnotationSample]) -> Iterable[DatasetSample]:
        for sample in samples:
            yield self.encoder.encode(sample)

    def load_external(self) -> Iterable[DatasetSample]:
        for source in self.sources:
            yield from source.load()

    def deduplicate(self, samples: Iterable[DatasetSample]) -> list[DatasetSample]:
        seen = {}
        ids = set()
        parents = {}

        def group(sample):
            md = sample.metadata
            return ('linked', md.split_group) if md.split_group else ('document', md.source, md.document_id)

        def find(key):
            parents.setdefault(key, key)
            while parents[key] != key:
                parents[key] = parents[parents[key]]
                key = parents[key]
            return key

        def union(a, b):
            a, b = find(a), find(b)
            if a != b:
                parents[max(a, b)] = min(a, b)
        for sample in samples:
            validate_sample(sample)
            key = text_key(sample.text)
            find(group(sample))
            if sample.id in ids:
                raise ValueError(f'Duplicate sample ID: {sample.id}')
            ids.add(sample.id)
            if key not in seen:
                seen[key] = sample
                continue
            old = seen[key]
            if (old.tokens != sample.tokens or old.kw_tags != sample.kw_tags or
                old.keywords != sample.keywords):
                raise ValueError(f'Conflicting annotations: {old.id}, {sample.id}')
            a, b = old.metadata.source_split, sample.metadata.source_split
            if a and b and a != b:
                raise ValueError(f'Duplicate text across fixed splits: {old.id}, {sample.id}')
            union(group(old), group(sample))
            if b and not a:
                seen[key] = sample
        linked = {find(k) for k in parents if find(k) != k}
        result = []
        for sample in seen.values():
            key = find(group(sample))
            if key in linked:
                group_id = hashlib.sha256(json.dumps(key).encode()).hexdigest()
                sample = sample.model_copy(update={'metadata': sample.metadata.model_copy(update={'split_group': group_id})})
            result.append(sample)
        return result

    def build(self, synthetic: Iterable[AnnotationSample]) -> DatasetSplits:
        from itertools import chain
        samples = self.deduplicate(chain(self.prepare_synthetic(synthetic), self.load_external()))
        if not samples:
            raise ValueError('No samples to build')
        return self.splitter.split(samples)
