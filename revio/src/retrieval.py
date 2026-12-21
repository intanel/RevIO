from __future__ import annotations

import hashlib
import math
import pickle
import threading
import time
from pathlib import Path
from typing import Any

import numpy as np
from scipy.sparse import csr_matrix

from src.document_loader import (
    SUPPORTED_FOLDERS,
    extract_docx_paragraphs,
    find_dataset_file,
    get_pdf_page_count,
    load_all_documents,
    load_document,
    read_txt_raw,
)
from src.preprocessing import (
    PreprocessedText,
    build_stemming_pairs,
    count_root_words,
    preprocess_text,
)
from src.similarity import compute_cosine_similarity, cosine_similarity_pair
from src.stemming import get_stemming_signature
from src.term_frequency import compute_term_frequency
from src.tfidf import TfidfIndex, build_tfidf_index, transform_query_tokens

PREVIEW_TOKEN_LIMIT = 60
DEFAULT_TOP_K = 20
_CACHE_SCHEMA_VERSION = 6

def _dataset_signature(dataset_dir: Path) -> tuple[tuple[str, int, int], ...]:
    entries: list[tuple[str, int, int]] = []
    for folder_name, extension in SUPPORTED_FOLDERS.items():
        folder = dataset_dir / folder_name
        if not folder.is_dir():
            continue
        for path in sorted(folder.iterdir()):
            if path.is_file() and path.suffix.lower() == extension:
                stat = path.stat()
                entries.append((str(path.resolve()), stat.st_mtime_ns, stat.st_size))
    return tuple(entries)

def _disk_cache_path(dataset_dir: Path) -> Path:
    digest = hashlib.sha256(str(dataset_dir.resolve()).encode("utf-8")).hexdigest()[:12]
    return dataset_dir.parent / ".revio_cache" / f"corpus_{digest}.pkl"

class CorpusCache:

    def __init__(self, use_disk_cache: bool = True) -> None:
        self._lock = threading.RLock()
        self._use_disk_cache = use_disk_cache
        self._states: dict[
            Path,
            tuple[tuple[tuple[str, int, int], ...], dict[str, Any]],
        ] = {}

    def _load_from_disk(
        self,
        dataset_dir: Path,
        signature: tuple[tuple[str, int, int], ...],
    ) -> dict[str, Any] | None:
        if not self._use_disk_cache or not signature:
            return None
        cache_path = _disk_cache_path(dataset_dir)
        if not cache_path.is_file():
            return None
        try:
            with cache_path.open("rb") as handle:
                payload = pickle.load(handle)
            if (
                isinstance(payload, dict)
                and payload.get("version") == _CACHE_SCHEMA_VERSION
                and payload.get("stemming_signature") == get_stemming_signature()
                and payload.get("signature") == signature
                and isinstance(payload.get("state"), dict)
            ):
                return payload["state"]
        except Exception:
            return None
        return None

    def _save_to_disk(
        self,
        dataset_dir: Path,
        signature: tuple[tuple[str, int, int], ...],
        state: dict[str, Any],
    ) -> None:
        if not self._use_disk_cache or not signature:
            return
        cache_path = _disk_cache_path(dataset_dir)
        tmp_path = cache_path.with_suffix(".tmp")
        try:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            with tmp_path.open("wb") as handle:
                pickle.dump(
                    {
                        "version": _CACHE_SCHEMA_VERSION,
                        "stemming_signature": get_stemming_signature(),
                        "signature": signature,
                        "state": state,
                    },
                    handle,
                    protocol=pickle.HIGHEST_PROTOCOL,
                )
            tmp_path.replace(cache_path)
        except OSError:
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)

    def get(self, dataset_dir: Path) -> dict[str, Any]:
        dataset_dir = dataset_dir.resolve()
        signature = _dataset_signature(dataset_dir)

        with self._lock:
            cached = self._states.get(dataset_dir)
            if cached is not None and cached[0] == signature:
                return cached[1]

            disk_state = self._load_from_disk(dataset_dir, signature)
            if disk_state is not None:
                self._states[dataset_dir] = (signature, disk_state)
                return disk_state

            documents = load_all_documents(dataset_dir)
            valid_documents = [doc for doc in documents if not doc["error"]]
            errors = [doc for doc in documents if doc["error"]]

            preprocessed_docs = [
                preprocess_text(doc["text"]) for doc in valid_documents
            ]
            index = build_tfidf_index(
                [doc["text"] for doc in valid_documents],
                preprocessed_docs=preprocessed_docs,
            )

            state = {
                "documents": documents,
                "valid_documents": valid_documents,
                "errors": errors,
                "preprocessed_docs": preprocessed_docs,
                "index": index,
            }
            self._states[dataset_dir] = (signature, state)
            self._save_to_disk(dataset_dir, signature, state)
            return state

_CORPUS_CACHE = CorpusCache()

def warm_corpus_cache(dataset_dir: Path) -> dict[str, Any]:
    return _CORPUS_CACHE.get(dataset_dir)

def format_file_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    return f"{size_bytes / (1024 * 1024):.2f} MB"

_format_size = format_file_size

def _build_snippet(text: str, hints: list[str], max_length: int = 260) -> str:
    compact_text = " ".join(text.split())
    if len(compact_text) <= max_length:
        return compact_text
    lowered_text = compact_text.casefold()
    position = next(
        (
            lowered_text.find(hint.casefold())
            for hint in hints
            if lowered_text.find(hint.casefold()) >= 0
        ),
        -1,
    )
    start = max(position - 70, 0) if position >= 70 else 0
    end = min(start + max_length, len(compact_text))
    return (
        ("…" if start else "")
        + compact_text[start:end].strip()
        + ("…" if end < len(compact_text) else "")
    )

def _summarize_preprocessing(prep: PreprocessedText) -> dict[str, Any]:
    all_pairs = build_stemming_pairs(prep.tokens_after_filtering, prep.stemmed_tokens)
    changed_first_pairs = sorted(all_pairs, key=lambda item: (not item["changed"], item["original"]))
    root_words = count_root_words(prep.stemmed_tokens)
    filtered_out_count = max(
        0, len(prep.tokens_before_filtering) - len(prep.tokens_after_filtering)
    )
    after_set = set(prep.tokens_after_filtering)
    removed_stopwords = []
    seen_removed: set[str] = set()
    for token in prep.tokens_before_filtering:
        if token not in after_set and token not in seen_removed:
            seen_removed.add(token)
            removed_stopwords.append(token)

    return {
        "case_folded_preview": prep.case_folded[:500]
        + ("…" if len(prep.case_folded) > 500 else ""),
        "before_filtering_count": len(prep.tokens_before_filtering),
        "after_filtering_count": len(prep.tokens_after_filtering),
        "filtered_out_count": filtered_out_count,
        "removed_stopwords": removed_stopwords[:PREVIEW_TOKEN_LIMIT],
        "stemmed_count": len(prep.stemmed_tokens),
        "unique_stemmed_count": len(root_words),
        "tokens_before_filtering": prep.tokens_before_filtering[:PREVIEW_TOKEN_LIMIT],
        "tokens_after_filtering": prep.tokens_after_filtering[:PREVIEW_TOKEN_LIMIT],
        "stemmed_tokens": prep.stemmed_tokens[:PREVIEW_TOKEN_LIMIT],
        "stemming_pairs": changed_first_pairs[:80],
        "changed_stem_count": sum(1 for item in all_pairs if item["changed"]),
        "root_words": root_words[:100],
        "is_truncated": len(prep.tokens_before_filtering) > PREVIEW_TOKEN_LIMIT,
    }

def inspect_single_document(
    dataset_dir: Path,
    relative_path: str,
) -> dict[str, Any] | None:
    file_path = find_dataset_file(dataset_dir, relative_path)
    if file_path is None:
        return None

    document = load_document(file_path, dataset_dir)
    prep = preprocess_text(document["text"]) if not document["error"] else preprocess_text("")
    return {
        "name": document["name"],
        "format": document["format"],
        "relative_path": document["relative_path"],
        "size_label": format_file_size(document["size_bytes"]),
        "error": document["error"],
        "text": document["text"],
        "text_preview": _build_snippet(document["text"], [], max_length=1200)
        if document["text"]
        else "",
        "preprocessing": _summarize_preprocessing(prep),
    }

def _build_similarity_details(
    index: TfidfIndex,
    query_vector: csr_matrix,
    document_vector: csr_matrix,
    query_prep: PreprocessedText,
    doc_tf_map: dict[str, int],
) -> dict[str, Any]:
    dot_product, query_norm, document_norm, cosine = cosine_similarity_pair(
        query_vector, document_vector
    )
    query_tf_map = compute_term_frequency(query_prep.stemmed_tokens)
    document_weights = {
        int(feature_index): float(weight)
        for feature_index, weight in zip(document_vector.indices, document_vector.data)
    }

    term_weights = []
    for feature_index, query_weight in zip(query_vector.indices, query_vector.data):
        idx = int(feature_index)
        term = index.feature_names[idx]
        q_weight = float(query_weight)
        d_weight = document_weights.get(idx, 0.0)
        term_weights.append(
            {
                "term": term,
                "query_tf": query_tf_map.get(term, 0),
                "document_tf": doc_tf_map.get(term, 0),
                "df": index.document_frequency.get(term, 0),
                "idf": float(index.idf_vector[idx]),
                "query_weight": q_weight,
                "document_weight": d_weight,
                "contribution": round(q_weight * d_weight, 4),
            }
        )
    term_weights.sort(key=lambda item: item["contribution"], reverse=True)

    top_document_weights = sorted(
        (
            {
                "term": index.feature_names[int(feature_index)],
                "tf": doc_tf_map.get(index.feature_names[int(feature_index)], 0),
                "df": index.document_frequency.get(
                    index.feature_names[int(feature_index)], 0
                ),
                "idf": float(index.idf_vector[int(feature_index)]),
                "weight": float(weight),
            }
            for feature_index, weight in zip(
                document_vector.indices, document_vector.data
            )
        ),
        key=lambda item: item["weight"],
        reverse=True,
    )[:10]

    query_norm_sq = round(float(np.sum(np.square(query_vector.data))), 4) if query_vector.nnz > 0 else 0.0
    document_norm_sq = round(float(np.sum(np.square(document_vector.data))), 4) if document_vector.nnz > 0 else 0.0

    return {
        "preprocessed_query": query_prep.stemmed_tokens,
        "query_preprocessing": {
            "case_folded": query_prep.case_folded,
            "tokens_before_filtering": query_prep.tokens_before_filtering,
            "tokens_after_filtering": query_prep.tokens_after_filtering,
            "stemmed_tokens": query_prep.stemmed_tokens,
            "stemming_pairs": build_stemming_pairs(
                query_prep.tokens_after_filtering, query_prep.stemmed_tokens
            ),
            "root_words": count_root_words(query_prep.stemmed_tokens),
        },
        "term_weights": term_weights,
        "top_document_weights": top_document_weights,
        "dot_product": dot_product,
        "query_norm_sq": query_norm_sq,
        "query_norm": query_norm,
        "document_norm_sq": document_norm_sq,
        "document_norm": document_norm,
        "document_term_count": int(document_vector.nnz),
        "cosine_similarity": cosine,
        "total_documents": index.index.num_documents,
        "vocabulary_size": len(index.feature_names),
    }

def get_collection_overview(dataset_dir: Path) -> dict[str, Any]:
    state = _CORPUS_CACHE.get(dataset_dir)
    documents = state["documents"]
    counts = {"all": len(documents), "pdf": 0, "docx": 0, "txt": 0}
    items: list[dict[str, Any]] = []

    for idx, doc in enumerate(documents, start=1):
        fmt_lower = doc["format"].lower()
        if fmt_lower in counts:
            counts[fmt_lower] += 1
        has_error = bool(doc["error"])
        items.append(
            {
                "no": idx,
                "name": doc["name"],
                "format": doc["format"],
                "folder": fmt_lower,
                "relative_path": doc["relative_path"],
                "size_bytes": doc["size_bytes"],
                "size_label": format_file_size(doc["size_bytes"]),
                "is_valid": not has_error,
                "status": "Gagal Dibaca" if has_error else "Siap Dibaca",
                "error": doc["error"],
            }
        )

    return {
        "counts": counts,
        "valid_count": len(state["valid_documents"]),
        "error_count": len(state["errors"]),
        "errors": [
            {
                "name": err["name"],
                "format": err["format"],
                "relative_path": err["relative_path"],
                "error": err["error"],
            }
            for err in state["errors"]
        ],
        "documents": items,
    }

def inspect_document_full(
    dataset_dir: Path,
    relative_path: str,
    query: str = "",
) -> dict[str, Any] | None:
    file_path = find_dataset_file(dataset_dir, relative_path)
    if file_path is None:
        return None

    document = load_document(file_path, dataset_dir)
    has_error = bool(document["error"])
    extracted_text = document["text"] or ""
    word_count = len(extracted_text.split()) if extracted_text else 0

    pdf_page_count = 0
    docx_paragraphs: list[str] = []
    txt_raw = ""
    reader_error = document["error"]

    if not has_error:
        try:
            if document["format"] == "PDF":
                pdf_page_count = get_pdf_page_count(file_path)
            elif document["format"] == "DOCX":
                docx_paragraphs = extract_docx_paragraphs(file_path)
            elif document["format"] == "TXT":
                txt_raw = read_txt_raw(file_path)
        except Exception as exc:
            reader_error = f"Gagal memuat tampilan dokumen: {exc}"

    prep = preprocess_text(extracted_text) if not has_error else preprocess_text("")
    all_pairs = build_stemming_pairs(prep.tokens_after_filtering, prep.stemmed_tokens)
    root_words = count_root_words(prep.stemmed_tokens)
    after_set = set(prep.tokens_after_filtering)
    removed_stopwords: list[str] = []
    seen_removed: set[str] = set()
    for token in prep.tokens_before_filtering:
        if token not in after_set and token not in seen_removed:
            seen_removed.add(token)
            removed_stopwords.append(token)

    similarity_info = (
        get_query_document_breakdown(dataset_dir, query, document["relative_path"])
        if query.strip() and not has_error
        else None
    )
    tfidf_info = (
        get_document_tfidf_profile(dataset_dir, document["relative_path"])
        if not has_error
        else None
    )

    return {
        "name": document["name"],
        "format": document["format"],
        "relative_path": document["relative_path"],
        "size_bytes": document["size_bytes"],
        "size_label": format_file_size(document["size_bytes"]),
        "word_count": word_count,
        "status_label": "Gagal Dibaca" if has_error else "Berhasil Dibaca",
        "is_valid": not has_error,
        "error": reader_error,
        "extracted_text": extracted_text,
        "pdf_page_count": pdf_page_count,
        "docx_paragraphs": docx_paragraphs,
        "txt_raw": txt_raw,
        "similarity_info": similarity_info,
        "tfidf_info": tfidf_info,
        "analysis": {
            "case_folded": prep.case_folded,
            "tokens_before_filtering": prep.tokens_before_filtering,
            "tokens_after_filtering": prep.tokens_after_filtering,
            "removed_stopwords": removed_stopwords,
            "stemmed_tokens": prep.stemmed_tokens,
            "before_filtering_count": len(prep.tokens_before_filtering),
            "after_filtering_count": len(prep.tokens_after_filtering),
            "filtered_out_count": max(
                0, len(prep.tokens_before_filtering) - len(prep.tokens_after_filtering)
            ),
            "stemmed_count": len(prep.stemmed_tokens),
            "changed_stem_count": sum(1 for item in all_pairs if item["changed"]),
            "stemming_pairs": all_pairs,
            "root_words": root_words,
            "unique_root_count": len(root_words),
            "total_root_occurrences": len(prep.stemmed_tokens),
        },
    }

def get_document_tfidf_profile(
    dataset_dir: Path,
    relative_path: str,
) -> dict[str, Any] | None:
    state = _CORPUS_CACHE.get(dataset_dir)
    index: TfidfIndex | None = state["index"]
    if not state["valid_documents"] or index is None:
        return None

    doc_idx = next(
        (
            idx
            for idx, doc in enumerate(state["valid_documents"])
            if doc["relative_path"] == relative_path
        ),
        None,
    )
    if doc_idx is None:
        return None

    document_vector = index.doc_matrix.getrow(doc_idx)
    doc_tf_map = index.index.doc_term_frequencies[doc_idx]
    term_weights = [
        {
            "term": index.feature_names[int(feature_index)],
            "tf": doc_tf_map.get(index.feature_names[int(feature_index)], 0),
            "df": index.document_frequency.get(
                index.feature_names[int(feature_index)], 0
            ),
            "idf": float(index.idf_vector[int(feature_index)]),
            "weight": float(weight),
        }
        for feature_index, weight in zip(document_vector.indices, document_vector.data)
    ]
    term_weights.sort(key=lambda item: (-item["weight"], item["term"]))

    document_norm_sq = round(float(np.sum(np.square(document_vector.data))), 4) if document_vector.nnz > 0 else 0.0
    return {
        "total_documents": index.index.num_documents,
        "vocabulary_size": len(index.feature_names),
        "unique_terms_count": len(term_weights),
        "document_norm_sq": document_norm_sq,
        "document_norm": round(math.sqrt(document_norm_sq), 4) if document_norm_sq > 0.0 else 0.0,
        "term_weights": term_weights,
    }

def get_query_document_breakdown(
    dataset_dir: Path,
    query: str,
    relative_path: str,
) -> dict[str, Any] | None:
    cleaned_query = (query or "").strip()
    if not cleaned_query:
        return None
    state = _CORPUS_CACHE.get(dataset_dir)
    index: TfidfIndex | None = state["index"]
    if not state["valid_documents"] or index is None:
        return None

    doc_idx = next(
        (
            idx
            for idx, doc in enumerate(state["valid_documents"])
            if doc["relative_path"] == relative_path
        ),
        None,
    )
    if doc_idx is None:
        return None

    query_prep = preprocess_text(cleaned_query)
    if not query_prep.stemmed_tokens:
        return None

    query_vector = transform_query_tokens(index, query_prep.stemmed_tokens)
    document_vector = index.doc_matrix.getrow(doc_idx)
    doc_tf_map = index.index.doc_term_frequencies[doc_idx]
    details = _build_similarity_details(
        index,
        query_vector,
        document_vector,
        query_prep,
        doc_tf_map,
    )
    details["document_name"] = state["valid_documents"][doc_idx]["name"]
    details["document_format"] = state["valid_documents"][doc_idx]["format"]
    details["relative_path"] = state["valid_documents"][doc_idx]["relative_path"]
    details["similarity_percent"] = round(details["cosine_similarity"] * 100, 2)
    return details

def search_documents(
    query: str,
    dataset_dir: Path,
    top_k: int | None = DEFAULT_TOP_K,
    include_full_details: bool = True,
) -> dict[str, Any]:
    started_at = time.perf_counter()
    cleaned_query = (query or "").strip()
    response: dict[str, Any] = {
        "query": cleaned_query,
        "query_preprocessing": None,
        "results": [],
        "all_document_scores": [],
        "total_matches": 0,
        "total_documents": 0,
        "valid_documents": 0,
        "errors": [],
        "search_time_seconds": 0.0,
        "search_time_ms": 0.0,
        "message": None,
    }
    if not cleaned_query:
        response["message"] = "Masukkan kata kunci pencarian."
        return response

    query_prep = preprocess_text(cleaned_query)
    query_after_set = set(query_prep.tokens_after_filtering)
    query_removed_stopwords = [
        token
        for token in query_prep.tokens_before_filtering
        if token not in query_after_set
    ]
    response["query_preprocessing"] = {
        "case_folded": query_prep.case_folded,
        "tokens_before_filtering": query_prep.tokens_before_filtering,
        "tokens_after_filtering": query_prep.tokens_after_filtering,
        "removed_stopwords": query_removed_stopwords,
        "stemmed_tokens": query_prep.stemmed_tokens,
        "stemming_pairs": build_stemming_pairs(
            query_prep.tokens_after_filtering, query_prep.stemmed_tokens
        ),
        "root_words": count_root_words(query_prep.stemmed_tokens),
    }

    state = _CORPUS_CACHE.get(dataset_dir)
    response["total_documents"] = len(state["documents"])
    response["valid_documents"] = len(state["valid_documents"])
    response["errors"] = state["errors"]
    index: TfidfIndex | None = state["index"]
    if not state["valid_documents"] or index is None:
        response["message"] = "Belum ada dokumen teks yang dapat dicari di folder dataset."
        elapsed = time.perf_counter() - started_at
        response["search_time_seconds"] = round(elapsed, 4)
        response["search_time_ms"] = round(elapsed * 1000, 2)
        return response

    if not query_prep.stemmed_tokens:
        response["message"] = (
            "Query tidak memuat istilah bermakna setelah tahap stopword removal dan stemming."
        )
        elapsed = time.perf_counter() - started_at
        response["search_time_seconds"] = round(elapsed, 4)
        response["search_time_ms"] = round(elapsed * 1000, 2)
        return response

    query_vector = transform_query_tokens(index, query_prep.stemmed_tokens)
    if query_vector.nnz == 0:
        response["message"] = "Query tidak memuat istilah yang ditemukan dalam dokumen."
        elapsed = time.perf_counter() - started_at
        response["search_time_seconds"] = round(elapsed, 4)
        response["search_time_ms"] = round(elapsed * 1000, 2)
        return response

    scores = compute_cosine_similarity(query_vector, index.doc_matrix)
    all_scored = [
        (document_index, float(np.clip(score, 0.0, 1.0)))
        for document_index, score in enumerate(scores)
    ]
    all_scored.sort(key=lambda pair: (-pair[1], state["valid_documents"][pair[0]]["name"].casefold()))

    query_terms = set(query_prep.stemmed_tokens)
    response["all_document_scores"] = [
        {
            "rank": rank if sim > 0.0 else None,
            "name": state["valid_documents"][doc_idx]["name"],
            "format": state["valid_documents"][doc_idx]["format"],
            "relative_path": state["valid_documents"][doc_idx]["relative_path"],
            "size_label": _format_size(state["valid_documents"][doc_idx]["size_bytes"]),
            "similarity": sim,
            "similarity_percent": round(sim * 100, 2),
            "matched_count": len(
                query_terms.intersection(index.index.doc_term_frequencies[doc_idx].keys())
            ),
        }
        for rank, (doc_idx, sim) in enumerate(all_scored, start=1)
    ]

    ranked_matches = [(doc_idx, sim) for doc_idx, sim in all_scored if sim > 0.0]
    response["total_matches"] = len(ranked_matches)

    if not ranked_matches:
        response["message"] = "Tidak ditemukan dokumen yang sesuai dengan kata kunci Anda."
        elapsed = time.perf_counter() - started_at
        response["search_time_seconds"] = round(elapsed, 4)
        response["search_time_ms"] = round(elapsed * 1000, 2)
        return response

    selected_matches = (
        ranked_matches[:top_k] if top_k is not None and top_k > 0 else ranked_matches
    )
    preprocessed_docs: list[PreprocessedText] = state["preprocessed_docs"]
    snippet_hints = sorted(
        set(
            query_prep.stemmed_tokens
            + query_prep.tokens_after_filtering
            + query_prep.tokens_before_filtering
        ),
        key=len,
        reverse=True,
    )

    for rank, (document_index, similarity) in enumerate(selected_matches, start=1):
        document = state["valid_documents"][document_index]
        doc_prep = preprocessed_docs[document_index]
        doc_tf_map = index.index.doc_term_frequencies[document_index]
        matched_terms = sorted(query_terms.intersection(doc_tf_map.keys()))
        item: dict[str, Any] = {
            "rank": rank,
            "name": document["name"],
            "format": document["format"],
            "relative_path": document["relative_path"],
            "size_label": _format_size(document["size_bytes"]),
            "similarity": similarity,
            "similarity_percent": round(similarity * 100, 2),
            "matched_terms": matched_terms,
            "snippet": _build_snippet(document["text"], snippet_hints),
        }
        if include_full_details:
            document_vector = index.doc_matrix.getrow(document_index)
            item["text"] = document["text"]
            item["preprocessing"] = _summarize_preprocessing(doc_prep)
            item["similarity_details"] = _build_similarity_details(
                index,
                query_vector,
                document_vector,
                query_prep,
                doc_tf_map,
            )
        response["results"].append(item)

    elapsed = time.perf_counter() - started_at
    response["search_time_seconds"] = round(elapsed, 4)
    response["search_time_ms"] = round(elapsed * 1000, 2)
    return response
