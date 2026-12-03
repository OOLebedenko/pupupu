from ml.domain.models import Token


class RegexWordTokenizer:
    def tokenize(self, text: str) -> list[Token]:
        """Word-level tokens with offsets, independent of the model tokenizer."""
        raise NotImplementedError
