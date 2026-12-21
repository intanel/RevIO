from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Mapping, Sequence

import numpy as np
from scipy.sparse import csr_matrix

from src.indexing import InvertedIndex, build_index
from src.preprocessing import PreprocessedText, preprocess_text, preprocess_tokens
from src.term_frequency import compute_term_frequency

@dataclass
class TfidfIndex:

    index: InvertedIndex
    doc_matrix: csr_matrix
    feature_names: list[str]
    idf_vector: np.ndarray

    @property
    def idf(self) -> dict[str, float]:
        return dict(zip(self.feature_names, self.idf_vector.tolist()))

    @property
    def vocabulary(self) -> dict[str, int]:
        return self.index.vocabulary

    @property
    def document_frequency(self) -> dict[str, int]:
        return self.index.document_frequency

def compute_idf_value(num_documents: int, doc_frequency: int) -> float:
    if num_documents <= 0:
        return 0.0
    return round(
        math.log((1.0 + num_documents) / (1.0 + max(0, doc_frequency))) + 1.0,
        4,
    )

def compute_idf_vector(inverted_index: InvertedIndex) -> np.ndarray:
    n_docs = inverted_index.num_documents
    if not inverted_index.terms or n_docs <= 0:
        return np.array([], dtype=np.float64)
    return np.array(
        [
            compute_idf_value(n_docs, inverted_index.document_frequency.get(term, 0))
            for term in inverted_index.terms
        ],
        dtype=np.float64,
    )

def _vectorize_term_frequencies(
    doc_term_frequencies: Sequence[Mapping[str, int]],
    vocabulary: Mapping[str, int],
    idf_vector: np.ndarray,
) -> csr_matrix:
    num_rows = len(doc_term_frequencies)
    num_cols = len(vocabulary)
    if num_rows == 0 or num_cols == 0:
        return csr_matrix((num_rows, num_cols), dtype=np.float64)

    rows: list[int] = []
    cols: list[int] = []
    data: list[float] = []

    for row_idx, term_counts in enumerate(doc_term_frequencies):
        for term, tf in term_counts.items():
            col_idx = vocabulary.get(term)
            if col_idx is not None and tf > 0:
                rows.append(row_idx)
                cols.append(col_idx)
                data.append(round(float(tf) * float(idf_vector[col_idx]), 4))

    return csr_matrix(
        (data, (rows, cols)),
        shape=(num_rows, num_cols),
        dtype=np.float64,
    )

def build_tfidf_index(
    documents: Sequence[str],
    preprocessed_docs: Sequence[PreprocessedText] | None = None,
) -> TfidfIndex | None:
    if not any((document or "").strip() for document in documents):
        return None

    if preprocessed_docs is None:
        docs_tokens = [preprocess_tokens(document) for document in documents]
    else:
        docs_tokens = [item.stemmed_tokens for item in preprocessed_docs]

    inverted_index = build_index(docs_tokens)
    if not inverted_index.terms:
        return None

    idf_vector = compute_idf_vector(inverted_index)
    doc_matrix = _vectorize_term_frequencies(
        inverted_index.doc_term_frequencies,
        inverted_index.vocabulary,
        idf_vector,
    )
    return TfidfIndex(
        index=inverted_index,
        doc_matrix=doc_matrix,
        feature_names=inverted_index.terms,
        idf_vector=idf_vector,
    )

def transform_query_tokens(index: TfidfIndex, query_tokens: Sequence[str]) -> csr_matrix:
    query_tf = compute_term_frequency(query_tokens)
    return _vectorize_term_frequencies(
        [query_tf],
        index.vocabulary,
        index.idf_vector,
    )

def transform_query(index: TfidfIndex, query: str) -> csr_matrix:
    query_tokens = preprocess_text(query).stemmed_tokens
    return transform_query_tokens(index, query_tokens)
