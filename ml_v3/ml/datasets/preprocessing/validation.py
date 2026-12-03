from ml.domain.labels import KeywordTag as Tag
from ml.domain.models import DatasetSample, Token


class DatasetValidationError(ValueError):
    pass


def validate_bio_sequence(tags: list[Tag]) -> None:
    prev = Tag.O
    for tag in tags:
        if tag not in (Tag.O, Tag.B_TERM, Tag.I_TERM):
            raise DatasetValidationError(f'Invalid tag: {tag}')
        if tag == Tag.I_TERM and prev == Tag.O:
            raise DatasetValidationError('I-TERM without preceding B/I-TERM')
        prev = tag


def align_tokens(text: str, tokens: list[str]) -> list[Token]:
    # Preserve supplied word boundaries, including external CoNLL tokenization.
    result = []
    pos = 0
    for token in tokens:
        while pos < len(text) and text[pos].isspace():
            pos += 1
        if not token or any(c.isspace() for c in token) or not text.startswith(token, pos):
            raise DatasetValidationError(f'Token mismatch at offset {pos}: {token!r}')
        result.append(Token(text=token, start=pos, end=pos + len(token)))
        pos += len(token)
    if text[pos:].strip():
        raise DatasetValidationError('Uncovered text after final token')
    return result


def validate_sample(sample: DatasetSample) -> None:
    from ml.datasets.preprocessing.bio import bio_to_keywords
    if not sample.id or not sample.metadata.document_id or not sample.metadata.source:
        raise DatasetValidationError('Missing sample/document/source ID')
    if not sample.tokens or len(sample.tokens) != len(sample.kw_tags):
        raise DatasetValidationError('Empty tokens or token/tag length mismatch')
    validate_bio_sequence(sample.kw_tags)
    tokens = align_tokens(sample.text, sample.tokens)
    if sample.keywords != bio_to_keywords(sample.text, tokens, sample.kw_tags):
        raise DatasetValidationError('Keywords inconsistent with BIO')
