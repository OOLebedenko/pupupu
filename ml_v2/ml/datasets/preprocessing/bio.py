from ml.domain.labels import KeywordTag
from ml.domain.models import AnnotationSample, DatasetSample, KeywordSpan, Token
from ml.domain.protocols import WordTokenizer


def find_keyword_spans(text: str, keywords: list[str]) -> list[KeywordSpan]:
    """Find exact occurrences; do not match substrings inside unrelated words."""
    raise NotImplementedError


def resolve_overlapping_spans(spans: list[KeywordSpan]) -> list[KeywordSpan]:
    """Choose non-overlapping spans under an explicit, deterministic policy."""
    raise NotImplementedError


def spans_to_bio(tokens: list[Token], spans: list[KeywordSpan]) -> list[KeywordTag]:
    raise NotImplementedError


def bio_to_keywords(text: str, tokens: list[Token], tags: list[KeywordTag]) -> list[str]:
    """Recover surface forms from text using offsets, in first occurrence order."""
    raise NotImplementedError


class BIOEncoder:
    def __init__(self, tokenizer: WordTokenizer, strict: bool = True) -> None:
        raise NotImplementedError

    def encode(self, sample: AnnotationSample) -> DatasetSample:
        raise NotImplementedError
