import re
from ml.domain.models import Token

# Keep punctuation as separate tokens; preserve offsets and every non-space character.
_PATTERN = re.compile(r"\w+|[^\w\s]", re.UNICODE)


class RegexWordTokenizer:
    def tokenize(self, text: str) -> list[Token]:
        return [Token(text=m.group(), start=m.start(), end=m.end()) for m in _PATTERN.finditer(text)]
