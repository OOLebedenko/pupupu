import re
import logging
from ml.domain.labels import KeywordTag as Tag
from ml.domain.models import AnnotationSample, DatasetSample, KeywordSpan, Token
from ml.domain.protocols import WordTokenizer

logger = logging.getLogger(__name__)


def find_keyword_spans(text: str, keywords: list[str]) -> list[KeywordSpan]:
    found = {}
    for keyword in keywords:
        if not keyword or keyword != keyword.strip():
            continue
        left = r"(?<!\w)" if keyword[0].isalnum() or keyword[0] == '_' else ''
        right = r"(?!\w)" if keyword[-1].isalnum() or keyword[-1] == '_' else ''
        for m in re.finditer(left + re.escape(keyword) + right, text):
            found[m.span()] = KeywordSpan(start=m.start(), end=m.end(), text=m.group())
    return sorted(found.values(), key=lambda s: (s.start, s.end))


def resolve_overlapping_spans(spans: list[KeywordSpan]) -> list[KeywordSpan]:
    selected = []
    for span in sorted(spans, key=lambda s: (-(s.end - s.start), s.start, s.end)):
        if not any(span.start < other.end and other.start < span.end for other in selected):
            selected.append(span)
    return sorted(selected, key=lambda s: s.start)


def spans_to_bio(tokens: list[Token], spans: list[KeywordSpan]) -> list[Tag]:
    tags = [Tag.O] * len(tokens)
    for span in spans:
        indices = [i for i, t in enumerate(tokens) if t.start < span.end and t.end > span.start]
        if not indices or tokens[indices[0]].start != span.start or tokens[indices[-1]].end != span.end:
            raise ValueError(f'Span is not aligned with tokens: {span.text!r}')
        if any(tags[i] != Tag.O for i in indices):
            raise ValueError('Overlapping spans')
        for j, i in enumerate(indices):
            tags[i] = Tag.B_TERM if j == 0 else Tag.I_TERM
    return tags


def bio_to_keywords(text: str, tokens: list[Token], tags: list[Tag]) -> list[str]:
    from ml.datasets.preprocessing.validation import validate_bio_sequence
    if len(tokens) != len(tags):
        raise ValueError('Token/tag length mismatch')
    validate_bio_sequence(tags)
    keywords = []
    i = 0
    while i < len(tags):
        if tags[i] == Tag.O:
            i += 1
            continue
        j = i + 1
        while j < len(tags) and tags[j] == Tag.I_TERM:
            j += 1
        keywords.append(text[tokens[i].start:tokens[j-1].end])
        i = j
    return list(dict.fromkeys(keywords))


class BIOEncoder:
    def __init__(self, tokenizer: WordTokenizer, strict: bool = True) -> None:
        self.tokenizer = tokenizer
        self.strict = strict

    def encode(self, sample: AnnotationSample) -> DatasetSample:
        tokens = self.tokenizer.tokenize(sample.text)
        starts = {t.start for t in tokens}
        ends = {t.end for t in tokens}
        spans = find_keyword_spans(sample.text, sample.keywords)
        aligned = [s for s in spans if s.start in starts and s.end in ends]
        missing = set(sample.keywords) - {s.text for s in aligned}
        if missing:
            if self.strict:
                raise ValueError(f'{sample.id}: absent or unaligned keywords: {sorted(missing)!r}')
            logger.warning('%s: dropping %d absent/unaligned keywords', sample.id, len(missing))
        selected = resolve_overlapping_spans(aligned)
        if len(selected) != len(aligned):
            logger.warning('%s: resolved %d overlapping spans', sample.id, len(aligned)-len(selected))
        tags = spans_to_bio(tokens, selected)
        return DatasetSample(**sample.model_dump(exclude={'keywords'}),
                             keywords=bio_to_keywords(sample.text, tokens, tags),
                             tokens=[t.text for t in tokens], kw_tags=tags)
