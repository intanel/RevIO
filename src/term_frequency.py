from __future__ import annotations

from collections import Counter
from typing import Sequence

def compute_term_frequency(tokens: Sequence[str]) -> dict[str, int]:
    if not tokens:
        return {}
    return dict(Counter(token for token in tokens if token))

def compute_corpus_term_frequencies(
    documents_tokens: Sequence[Sequence[str]],
) -> list[dict[str, int]]:
    return [compute_term_frequency(tokens) for tokens in documents_tokens]
