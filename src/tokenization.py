from __future__ import annotations

import re

TOKEN_PATTERN = re.compile(r"[a-z0-9]{2,}")

def case_folding(text: str) -> str:
    if not text:
        return ""
    return " ".join(text.casefold().split())

def tokenize(text: str) -> list[str]:
    folded = case_folding(text)
    if not folded:
        return []
    return [
        token
        for token in TOKEN_PATTERN.findall(folded)
        if not token.isdigit() and len(token) <= 40
    ]
