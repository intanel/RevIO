from __future__ import annotations

from functools import lru_cache
from typing import Collection, Sequence

from Sastrawi.StopWordRemover.StopWordRemoverFactory import StopWordRemoverFactory

@lru_cache(maxsize=1)
def get_stopwords() -> frozenset[str]:
    factory = StopWordRemoverFactory()
    return frozenset(word.casefold() for word in factory.get_stop_words())

def remove_stopwords(
    tokens: Sequence[str],
    stopwords: Collection[str] | None = None,
) -> list[str]:
    active_stopwords = (
        get_stopwords()
        if stopwords is None
        else frozenset(word.casefold() for word in stopwords)
    )
    return [token for token in tokens if token and token not in active_stopwords]
