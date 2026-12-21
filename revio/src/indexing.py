from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Mapping, Sequence

from src.term_frequency import compute_corpus_term_frequencies

@dataclass(frozen=True)
class InvertedIndex:

    vocabulary: dict[str, int]
    terms: list[str]
    document_frequency: dict[str, int]
    doc_term_frequencies: list[dict[str, int]]
    num_documents: int

def compute_document_frequency(
    doc_term_frequencies: Sequence[Mapping[str, int]],
) -> dict[str, int]:
    df_counter: Counter[str] = Counter()
    for term_counts in doc_term_frequencies:
        for term, count in term_counts.items():
            if count > 0:
                df_counter[term] += 1
    return dict(sorted(df_counter.items()))

def build_vocabulary(
    doc_term_frequencies: Sequence[Mapping[str, int]],
) -> tuple[dict[str, int], list[str]]:
    unique_terms = sorted(
        {
            term
            for term_counts in doc_term_frequencies
            for term, count in term_counts.items()
            if count > 0
        }
    )
    vocabulary = {term: idx for idx, term in enumerate(unique_terms)}
    return vocabulary, unique_terms

def build_index(documents_tokens: Sequence[Sequence[str]]) -> InvertedIndex:
    doc_tfs = compute_corpus_term_frequencies(documents_tokens)
    vocabulary, terms = build_vocabulary(doc_tfs)
    df = compute_document_frequency(doc_tfs)
    return InvertedIndex(
        vocabulary=vocabulary,
        terms=terms,
        document_frequency=df,
        doc_term_frequencies=doc_tfs,
        num_documents=len(doc_tfs),
    )
