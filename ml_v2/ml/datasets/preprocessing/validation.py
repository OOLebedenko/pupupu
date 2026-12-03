from ml.domain.labels import KeywordTag
from ml.domain.models import DatasetSample


class DatasetValidationError(ValueError):
    pass


def validate_bio_sequence(tags: list[KeywordTag]) -> None:
    raise NotImplementedError


def validate_sample(sample: DatasetSample) -> None:
    """Check token alignment, BIO validity, and reconstructed keywords."""
    raise NotImplementedError
