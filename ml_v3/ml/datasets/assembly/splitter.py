import random
from collections import defaultdict
from collections.abc import Sequence
from ml.config import SplitConfig
from ml.domain.models import DatasetSample, DatasetSplits


class DatasetSplitter:
    def __init__(self, config: SplitConfig) -> None:
        self.config = config

    def split(self, samples: Sequence[DatasetSample]) -> DatasetSplits:
        names = ('train', 'validation', 'test')
        groups = defaultdict(list)
        for sample in samples:
            key = ("linked", sample.metadata.split_group) if sample.metadata.split_group else ("document", sample.metadata.source, sample.metadata.document_id)
            groups[key].append(sample)
        rng = random.Random(self.config.seed)
        result = {name: [] for name in names}
        pending = []
        for key in sorted(groups):
            group = groups[key]
            fixed = {s.metadata.source_split for s in group if s.metadata.source_split}
            if len(fixed) > 1:
                raise ValueError(f'Conflicting fixed splits for document {key}')
            if fixed:
                result[fixed.pop()].extend(group)
            else:
                pending.append(group)
        rng.shuffle(pending)
        pending.sort(key=len, reverse=True)
        ratios = {name: getattr(self.config, name) for name in names}
        # Largest-remainder targets; fixed splits can override desired counts.
        targets = {name: int(ratios[name]*len(samples)) for name in names}
        rest = len(samples)-sum(targets.values())
        for name in sorted(names, key=lambda n: ratios[n]*len(samples)-targets[n], reverse=True)[:rest]:
            targets[name] += 1
        for group in pending:
            eligible = [name for name in names if ratios[name] > 0]
            name = max(eligible, key=lambda n: targets[n]-len(result[n]))
            result[name].extend(group)
        for group in result.values():
            rng.shuffle(group)
        return DatasetSplits(**result)
