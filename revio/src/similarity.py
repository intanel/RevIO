from __future__ import annotations

import math
import numpy as np
from scipy.sparse import csr_matrix

ROUND_DIGITS = 4

def compute_cosine_similarity(
    query_vector: csr_matrix,
    doc_matrix: csr_matrix,
) -> np.ndarray:
    if doc_matrix is None or doc_matrix.shape[0] == 0:
        return np.array([], dtype=np.float64)
    if query_vector is None or query_vector.nnz == 0:
        return np.zeros(doc_matrix.shape[0], dtype=np.float64)

    query_norm_sq = round(float(np.sum(np.square(query_vector.data))), ROUND_DIGITS)
    query_norm = round(math.sqrt(query_norm_sq), ROUND_DIGITS) if query_norm_sq > 0.0 else 0.0
    if query_norm <= 0.0:
        return np.zeros(doc_matrix.shape[0], dtype=np.float64)

    doc_norm_sq = np.round(doc_matrix.multiply(doc_matrix).sum(axis=1).A1, ROUND_DIGITS)
    doc_norms = np.round(np.sqrt(np.maximum(doc_norm_sq, 0.0)), ROUND_DIGITS)
    dot_products = np.round(
        doc_matrix.dot(query_vector.T).toarray().ravel(),
        ROUND_DIGITS,
    )
    denominators = np.round(query_norm * doc_norms, ROUND_DIGITS)

    similarities = np.divide(
        dot_products,
        denominators,
        out=np.zeros_like(dot_products, dtype=np.float64),
        where=denominators > 0.0,
    )
    clipped = np.clip(
        np.nan_to_num(similarities, nan=0.0, posinf=0.0, neginf=0.0),
        0.0,
        1.0,
    )
    return np.round(clipped, ROUND_DIGITS)

def cosine_similarity_pair(
    query_vector: csr_matrix,
    document_vector: csr_matrix,
) -> tuple[float, float, float, float]:
    q_sq = (
        round(float(np.sum(np.square(query_vector.data))), ROUND_DIGITS)
        if query_vector is not None and query_vector.nnz > 0
        else 0.0
    )
    d_sq = (
        round(float(np.sum(np.square(document_vector.data))), ROUND_DIGITS)
        if document_vector is not None and document_vector.nnz > 0
        else 0.0
    )
    query_norm = round(math.sqrt(q_sq), ROUND_DIGITS) if q_sq > 0.0 else 0.0
    document_norm = round(math.sqrt(d_sq), ROUND_DIGITS) if d_sq > 0.0 else 0.0

    if query_norm <= 0.0 or document_norm <= 0.0:
        return 0.0, query_norm, document_norm, 0.0

    dot_product = round(float(query_vector.multiply(document_vector).sum()), ROUND_DIGITS)
    denominator = round(query_norm * document_norm, ROUND_DIGITS)
    cosine = (
        round(float(np.clip(dot_product / denominator, 0.0, 1.0)), ROUND_DIGITS)
        if denominator > 0.0
        else 0.0
    )
    return dot_product, query_norm, document_norm, cosine
