from __future__ import annotations

import hashlib
import logging
import threading
from functools import lru_cache
from types import MappingProxyType
from typing import Mapping, Sequence

from Sastrawi.Stemmer.StemmerFactory import StemmerFactory

logger = logging.getLogger(__name__)
_STEMMER_LOCK = threading.RLock()
_STEMMER = None

STEMMING_EXCEPTIONS: Mapping[str, str] = MappingProxyType(
    {
        "pemrosesan": "proses",
        "pemroses": "proses",
        "pemrograman": "program",
        "pemrogram": "program",
        "memrogram": "program",
        "dipelopori": "pelopor",
        "mempelopori": "pelopor",
        "pelopori": "pelopor",
        "mengenali": "kenal",
        "dikenali": "kenal",
    }
)

def get_stemming_signature() -> str:
    raw = "|".join(f"{k}={v}" for k, v in sorted(STEMMING_EXCEPTIONS.items()))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]

def _get_stemmer():
    global _STEMMER
    if _STEMMER is None:
        with _STEMMER_LOCK:
            if _STEMMER is None:
                stemmer = StemmerFactory().create_stemmer()
                delegated = getattr(stemmer, "delegatedStemmer", stemmer)
                dictionary = getattr(delegated, "dictionary", None)
                words = getattr(dictionary, "words", None)
                if isinstance(words, list):
                    dictionary.words = set(words)
                _STEMMER = stemmer
    return _STEMMER

@lru_cache(maxsize=65536)
def stem_word(word: str) -> str:
    cleaned = (word or "").strip().casefold()
    if not cleaned:
        return ""
    if not cleaned.isalpha() or len(cleaned) > 35:
        return cleaned

    exception_root = STEMMING_EXCEPTIONS.get(cleaned)
    if exception_root is not None:
        logger.debug(
            "[STEM] sebelum=%s | exception=%s | sastrawi=<skipped> | akhir=%s",
            cleaned,
            exception_root,
            exception_root,
        )
        return exception_root

    with _STEMMER_LOCK:
        sastrawi_root = _get_stemmer().stem(cleaned)

    logger.debug(
        "[STEM] sebelum=%s | exception=None | sastrawi=%s | akhir=%s",
        cleaned,
        sastrawi_root,
        sastrawi_root,
    )
    return sastrawi_root

def stem_tokens(tokens: Sequence[str]) -> list[str]:
    stemmed: list[str] = []
    for token in tokens:
        root = stem_word(token)
        if root:
            stemmed.append(root)
    return stemmed
