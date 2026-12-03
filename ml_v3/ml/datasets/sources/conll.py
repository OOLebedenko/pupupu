import hashlib
from collections.abc import Iterator
from pathlib import Path
from ml.domain.models import DatasetSample, SampleMetadata, SplitName
from ml.domain.labels import KeywordTag, LABEL2ID
from ml.datasets.preprocessing.bio import bio_to_keywords
from ml.datasets.preprocessing.validation import align_tokens, validate_sample


class ConllSource:
    def __init__(self, path: Path, source_name: str, label_mapping: dict[str, str],
                 token_column: int = 0, label_column: int = -1, separator: str | None = None,
                 source_split: SplitName | None = None) -> None:
        self.path, self.source_name = path, source_name
        self.label_mapping = label_mapping
        self.token_column, self.label_column = token_column, label_column
        self.separator, self.source_split = separator, source_split

    def load(self) -> Iterator[DatasetSample]:
        tokens, tags = [], []
        prefix = hashlib.sha256(str(self.path.resolve()).encode()).hexdigest()[:12]
        idx = 0
        doc = None
        def make_sample():
            uid = f'{self.source_name}:{prefix}:{idx}'
            text = ' '.join(tokens)
            sample = DatasetSample(id=uid, text=text, tokens=tokens.copy(), kw_tags=tags.copy(),
                keywords=bio_to_keywords(text, align_tokens(text, tokens), tags),
                metadata=SampleMetadata(source=self.source_name, document_id=doc or uid,
                                        source_split=self.source_split))
            validate_sample(sample)
            return sample
        with self.path.open(encoding='utf-8-sig') as file:
            for line_no, line in enumerate(file, 1):
                line = line.strip()
                if not line or line.startswith('-DOCSTART-'):
                    if tokens:
                        yield make_sample()
                        idx += 1
                        tokens.clear(); tags.clear()
                    if line.startswith('-DOCSTART-'):
                        doc = f'{self.source_name}:{prefix}:doc:{line_no}'
                    continue
                if line.startswith('#') and len(line.split()) == 1:
                    continue
                cols = line.split(self.separator)
                try:
                    raw = cols[self.label_column]
                    mapped = self.label_mapping.get(raw, raw)
                    tag = KeywordTag(LABEL2ID[mapped])
                    # Convert IOB1 to BIO2; keep boundary when original type changes.
                    if tag == KeywordTag.I_TERM and (not tags or tags[-1] == KeywordTag.O or
                        (raw.startswith('I-') and previous_raw.startswith(('B-', 'I-')) and raw[2:] != previous_raw[2:])):
                        tag = KeywordTag.B_TERM
                    tokens.append(cols[self.token_column]); tags.append(tag)
                    previous_raw = raw
                except (IndexError, KeyError, ValueError) as exc:
                    raise ValueError(f'{self.path}:{line_no}: invalid CoNLL row') from exc
            if tokens:
                yield make_sample()
