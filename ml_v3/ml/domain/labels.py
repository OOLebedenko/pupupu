from enum import IntEnum


class KeywordTag(IntEnum):
    O = 0
    B_TERM = 1
    I_TERM = 2


LABEL2ID = {"O": 0, "B-TERM": 1, "I-TERM": 2}
ID2LABEL = {value: key for key, value in LABEL2ID.items()}
