from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Sequence

from src.filtering import remove_stopwords
from src.stemming import stem_tokens
from src.tokenization import case_folding, tokenize

@dataclass(frozen=True)
class PreprocessedText:

    raw_text: str
    case_folded: str
    tokens_before_filtering: list[str]
    tokens_after_filtering: list[str]
    stemmed_tokens: list[str]

def build_stemming_pairs(
    tokens_after_filtering: Sequence[str],
    stemmed_tokens: Sequence[str],
) -> list[dict[str, object]]:
    pairs: list[dict[str, object]] = []
    seen: set[tuple[str, str]] = set()
    for original, stemmed in zip(tokens_after_filtering, stemmed_tokens):
        key = (original, stemmed)
        if key in seen:
            continue
        seen.add(key)
        pairs.append(
            {
                "original": original,
                "stemmed": stemmed,
                "changed": original != stemmed,
            }
        )
    return pairs

def count_root_words(stemmed_tokens: Sequence[str]) -> list[dict[str, object]]:
    counts = Counter(token for token in stemmed_tokens if token)
    return [
        {"term": term, "count": count}
        for term, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    ]

def preprocess_text(text: str) -> PreprocessedText:
    raw = text or ""
    folded = case_folding(raw)
    tokens_before = tokenize(folded)
    tokens_after = remove_stopwords(tokens_before)
    stemmed = stem_tokens(tokens_after)
    return PreprocessedText(
        raw_text=raw,
        case_folded=folded,
        tokens_before_filtering=tokens_before,
        tokens_after_filtering=tokens_after,
        stemmed_tokens=stemmed,
    )

def preprocess_tokens(text: str) -> list[str]:
    return preprocess_text(text).stemmed_tokens
