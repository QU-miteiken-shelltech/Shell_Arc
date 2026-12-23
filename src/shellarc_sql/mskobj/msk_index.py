from collections import UserString
from typing import Self
import string
import secrets

CHARS = string.ascii_uppercase + string.digits

class MSK_Index(UserString):
    def __init__(self, seq: str):
        s = str(seq)
        if len(s) != 6 or not all(c in CHARS for c in s):
            raise ValueError(f"A 6 digit id is needed")
        super().__init__(s)

    @classmethod
    def generate(cls) -> Self:
        return cls("".join(secrets.choice(CHARS) for _ in range(6)))