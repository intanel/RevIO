from __future__ import annotations

import math
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pymupdf
from docx import Document as DocxDocument
from scipy.sparse import csr_matrix

from src.document_loader import (
    extract_docx_paragraphs,
    find_dataset_file,
    get_pdf_page_count,
    list_dataset_files,
    load_all_documents,
    read_txt_raw,
    render_pdf_page_png,
)
from src.filtering import get_stopwords, remove_stopwords
from src.indexing import build_index
from src.preprocessing import preprocess_text
from src.retrieval import (
    CorpusCache,
    get_collection_overview,
    get_query_document_breakdown,
    inspect_document_full,
    inspect_single_document,
    search_documents,
)
from src.similarity import compute_cosine_similarity, cosine_similarity_pair
from src.stemming import stem_tokens, stem_word
from src.term_frequency import compute_term_frequency
from src.tfidf import build_tfidf_index, compute_idf_value, transform_query
from src.tokenization import case_folding, tokenize

class DocumentLoaderTests(unittest.TestCase):
    def test_extracts_pdf_docx_and_txt(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            dataset = Path(temporary_directory) / "dataset"
            for folder in ("pdf", "docx", "txt"):
                (dataset / folder).mkdir(parents=True)

            pdf_path = dataset / "pdf" / "report.pdf"
            pdf = pymupdf.open()
            page = pdf.new_page()
            page.insert_text((72, 72), "Informasi pendidikan")
            pdf.save(pdf_path)
            pdf.close()

            word_path = dataset / "docx" / "report.docx"
            word = DocxDocument()
            word.add_paragraph("Informasi kesehatan")
            word.save(word_path)
            (dataset / "txt" / "report.txt").write_text(
                "Informasi lingkungan", encoding="utf-8"
            )

            documents = load_all_documents(dataset)
            self.assertEqual(len(documents), 3)
            self.assertTrue(all(document["text"] for document in documents))
            self.assertEqual(
                {document["format"] for document in documents},
                {"PDF", "DOCX", "TXT"},
            )

    def test_corrupt_and_empty_files_are_reported_without_stopping_loading(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            dataset = Path(temporary_directory) / "dataset"
            pdf_folder = dataset / "pdf"
            txt_folder = dataset / "txt"
            pdf_folder.mkdir(parents=True)
            txt_folder.mkdir(parents=True)
            (pdf_folder / "rusak.pdf").write_bytes(b"bukan dokumen PDF")
            (txt_folder / "kosong.txt").write_text("   \n  ", encoding="utf-8")
            (txt_folder / "valid.txt").write_text("Dokumen valid.", encoding="utf-8")

            documents = load_all_documents(dataset)
            self.assertEqual(len(documents), 3)
            errors = {d["name"]: d["error"] for d in documents}
            self.assertIn("Gagal membaca", errors["rusak.pdf"])
            self.assertIn("tidak mengandung teks", errors["kosong.txt"])
            self.assertIsNone(errors["valid.txt"])

class PreprocessingTests(unittest.TestCase):
    def test_tokenization_filtering_and_sastrawi_stemming(self) -> None:
        raw = "Pembelajaran Mesin dan Klasifikasi Data 2026!"
        folded = case_folding(raw)
        self.assertEqual(folded, "pembelajaran mesin dan klasifikasi data 2026!")

        tokens = tokenize(raw)
        self.assertEqual(tokens, ["pembelajaran", "mesin", "dan", "klasifikasi", "data"])

        self.assertIn("dan", get_stopwords())
        filtered = remove_stopwords(tokens)
        self.assertEqual(filtered, ["pembelajaran", "mesin", "klasifikasi", "data"])

        self.assertEqual(stem_word("pembelajaran"), "ajar")
        stemmed = stem_tokens(filtered)
        self.assertEqual(stemmed, ["ajar", "mesin", "klasifikasi", "data"])

        prep = preprocess_text(raw)
        self.assertEqual(prep.tokens_before_filtering, tokens)
        self.assertEqual(prep.tokens_after_filtering, filtered)
        self.assertEqual(prep.stemmed_tokens, stemmed)

    def test_stemming_exception_dictionary_and_regression_cases(self) -> None:
        expected_stems = {
            "pemrosesan": "proses",
            "pemroses": "proses",
            "dipelopori": "pelopor",
            "mempelopori": "pelopor",
            "pelopor": "pelopor",
            "pemrograman": "program",
            "mengenali": "kenal",
            "dikenali": "kenal",
            "mengenal": "kenal",
            "pengertian": "erti",
            "gambaran": "gambar",
            "kecerdasan": "cerdas",
            "memungkinkan": "mungkin",
            "menafsirkan": "tafsir",
            "bermakna": "makna",
            "jaringan": "jaring",
            "dirancang": "rancang",
            "memproses": "proses",
        }
        for original, expected in expected_stems.items():
            with self.subTest(word=original):
                self.assertEqual(stem_word(original), expected)

        sample = "Pemrosesan teks dipelopori oleh peneliti untuk kecerdasan buatan."
        prep = preprocess_text(sample)
        self.assertEqual(
            prep.case_folded,
            "pemrosesan teks dipelopori oleh peneliti untuk kecerdasan buatan.",
        )
        self.assertEqual(
            prep.tokens_before_filtering,
            ["pemrosesan", "teks", "dipelopori", "oleh", "peneliti", "untuk", "kecerdasan", "buatan"],
        )
        self.assertNotIn("oleh", prep.tokens_after_filtering)
        self.assertNotIn("untuk", prep.tokens_after_filtering)
        self.assertIn("proses", prep.stemmed_tokens)
        self.assertIn("pelopor", prep.stemmed_tokens)
        self.assertIn("cerdas", prep.stemmed_tokens)

class IndexingAndSimilarityMathTests(unittest.TestCase):
    def test_tf_df_idf_and_cosine_similarity_exact_calculation(self) -> None:
        docs = [
            "sistem temu balik informasi",
            "sistem informasi kesehatan",
        ]
        index = build_tfidf_index(docs)
        self.assertIsNotNone(index)
        assert index is not None

        self.assertEqual(index.index.num_documents, 2)
        self.assertEqual(index.document_frequency["sistem"], 2)
        self.assertEqual(index.document_frequency["temu"], 1)

        expected_idf_sistem = round(math.log((1 + 2) / (1 + 2)) + 1.0, 4)
        expected_idf_temu = round(math.log((1 + 2) / (1 + 1)) + 1.0, 4)
        self.assertAlmostEqual(index.idf["sistem"], expected_idf_sistem, places=4)
        self.assertAlmostEqual(index.idf["temu"], expected_idf_temu, places=4)

        q_vec = transform_query(index, "temu informasi")
        scores = compute_cosine_similarity(q_vec, index.doc_matrix)
        self.assertGreater(scores[0], scores[1])

        d0 = index.doc_matrix.getrow(0)
        dot, q_norm, d_norm, cosine = cosine_similarity_pair(q_vec, d0)
        self.assertAlmostEqual(cosine, scores[0], places=4)
        expected_denom = round(q_norm * d_norm, 4)
        self.assertAlmostEqual(round(dot / expected_denom, 4), cosine, places=4)

        idf_sample = compute_idf_value(400, 6)
        self.assertEqual(idf_sample, 5.0481)
        self.assertEqual(round(9 * idf_sample, 4), 45.4329)

    def test_similarity_handles_zero_and_empty_vectors(self) -> None:
        empty_matrix = csr_matrix((0, 3), dtype=np.float64)
        zero_query = csr_matrix((1, 3), dtype=np.float64)
        doc_matrix = csr_matrix([[1.0, 0.0, 0.0], [0.0, 0.0, 0.0]], dtype=np.float64)

        self.assertEqual(compute_cosine_similarity(zero_query, empty_matrix).size, 0)
        np.testing.assert_array_equal(
            compute_cosine_similarity(zero_query, doc_matrix),
            np.array([0.0, 0.0]),
        )
        non_zero_query = csr_matrix([[1.0, 0.0, 0.0]], dtype=np.float64)
        scores = compute_cosine_similarity(non_zero_query, doc_matrix)
        self.assertAlmostEqual(scores[0], 1.0, places=6)
        self.assertEqual(scores[1], 0.0)

    def test_term_frequency_and_indexing_helpers(self) -> None:
        tf = compute_term_frequency(["data", "mining", "data"])
        self.assertEqual(tf, {"data": 2, "mining": 1})

        inv = build_index([["data", "mining", "data"], ["data", "teks"]])
        self.assertEqual(inv.terms, ["data", "mining", "teks"])
        self.assertEqual(inv.document_frequency, {"data": 2, "mining": 1, "teks": 1})

class SearchTests(unittest.TestCase):
    def test_search_ranks_documents_and_returns_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            dataset = Path(temporary_directory) / "dataset"
            text_folder = dataset / "txt"
            text_folder.mkdir(parents=True)
            (text_folder / "apel.txt").write_text(
                "Apel merah merupakan buah segar.", encoding="utf-8"
            )
            (text_folder / "laut.txt").write_text(
                "Laut menyimpan ekosistem terumbu karang.", encoding="utf-8"
            )

            result = search_documents("APEL merah", dataset)

            self.assertEqual(result["results"][0]["name"], "apel.txt")
            self.assertEqual(result["results"][0]["rank"], 1)
            self.assertGreater(result["results"][0]["similarity_percent"], 0)
            self.assertEqual(result["results"][0]["matched_terms"], ["apel", "merah"])
            self.assertIn("Apel merah", result["results"][0]["text"])
            self.assertEqual(result["valid_documents"], 2)
            self.assertIn("preprocessing", result["results"][0])
            details = result["results"][0]["similarity_details"]
            self.assertEqual(details["preprocessed_query"], ["apel", "merah"])
            self.assertTrue(details["term_weights"])
            self.assertTrue(details["top_document_weights"])
            self.assertAlmostEqual(
                details["cosine_similarity"],
                result["results"][0]["similarity"],
                places=5,
            )

    def test_stemming_matches_inflected_indonesian_words(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            dataset = Path(temporary_directory) / "dataset"
            text_folder = dataset / "txt"
            text_folder.mkdir(parents=True)
            (text_folder / "penelitian.txt").write_text(
                "Para peneliti meneliti pembelajaran mesin.", encoding="utf-8"
            )

            result = search_documents("penelitian dan belajar", dataset)
            self.assertEqual(len(result["results"]), 1)
            self.assertEqual(result["results"][0]["matched_terms"], ["ajar", "teliti"])

    def test_corrected_stemming_is_consistent_across_tf_tfidf_and_cosine_similarity(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            dataset = Path(temporary_directory) / "dataset"
            text_folder = dataset / "txt"
            text_folder.mkdir(parents=True)
            (text_folder / "nlp.txt").write_text(
                "Pemrosesan bahasa alami dipelopori oleh ilmuwan untuk mengenali pola teks.",
                encoding="utf-8",
            )
            (text_folder / "umum.txt").write_text(
                "Jaringan komputer dirancang untuk menghubungkan perangkat.",
                encoding="utf-8",
            )

            result = search_documents("proses pelopor kenal", dataset)
            self.assertEqual(len(result["results"]), 1)
            top = result["results"][0]
            self.assertEqual(top["name"], "nlp.txt")
            self.assertEqual(top["matched_terms"], ["kenal", "pelopor", "proses"])
            self.assertGreater(top["similarity"], 0.0)

            details = top["similarity_details"]
            terms_map = {item["term"]: item for item in details["term_weights"]}
            self.assertEqual(terms_map["proses"]["document_tf"], 1)
            self.assertEqual(terms_map["pelopor"]["document_tf"], 1)
            self.assertEqual(terms_map["kenal"]["document_tf"], 1)
            self.assertGreater(terms_map["proses"]["contribution"], 0.0)
            self.assertGreater(terms_map["pelopor"]["contribution"], 0.0)
            self.assertGreater(terms_map["kenal"]["contribution"], 0.0)

    def test_empty_and_stopword_only_queries_are_handled_gracefully(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            dataset = Path(temporary_directory) / "dataset"
            text_folder = dataset / "txt"
            text_folder.mkdir(parents=True)
            (text_folder / "info.txt").write_text("Sistem informasi.", encoding="utf-8")

            empty_q = search_documents("   ", dataset)
            self.assertEqual(empty_q["results"], [])
            self.assertEqual(empty_q["message"], "Masukkan kata kunci pencarian.")

            stopword_q = search_documents("yang dan di untuk", dataset)
            self.assertEqual(stopword_q["results"], [])
            self.assertIn("stopword removal", stopword_q["message"])

            punct_q = search_documents("!!! ??? 1234", dataset)
            self.assertEqual(punct_q["results"], [])
            self.assertIsNotNone(punct_q["message"])

    def test_no_match_empty_dataset_and_dataset_change_invalidation(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            dataset = Path(temporary_directory) / "dataset"
            text_folder = dataset / "txt"
            text_folder.mkdir(parents=True)
            (text_folder / "apel.txt").write_text("Buah merah.", encoding="utf-8")

            result = search_documents("planet", dataset)
            self.assertEqual(result["results"], [])
            self.assertIn("Query tidak memuat istilah", result["message"])

            (text_folder / "planet.txt").write_text("Planet tata surya.", encoding="utf-8")
            updated = search_documents("planet", dataset)
            self.assertEqual(len(updated["results"]), 1)
            self.assertEqual(updated["results"][0]["name"], "planet.txt")

            empty_result = search_documents(
                "informasi", Path(temporary_directory) / "kosong"
            )
            self.assertEqual(empty_result["results"], [])
            self.assertIn("Belum ada dokumen", empty_result["message"])

    def test_disk_cache_reuses_index_across_instances_and_top_k_limits_results(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            dataset = Path(temporary_directory) / "dataset"
            text_folder = dataset / "txt"
            text_folder.mkdir(parents=True)
            for idx in range(5):
                (text_folder / f"doc_{idx}.txt").write_text(
                    "Sistem temu balik informasi " + ("informasi " * idx),
                    encoding="utf-8",
                )

            limited = search_documents("informasi", dataset, top_k=2)
            self.assertEqual(limited["total_matches"], 5)
            self.assertEqual(len(limited["results"]), 2)
            self.assertEqual(limited["results"][0]["rank"], 1)
            self.assertEqual(limited["results"][1]["rank"], 2)

            fresh_cache = CorpusCache(use_disk_cache=True)
            state = fresh_cache.get(dataset)
            self.assertEqual(len(state["valid_documents"]), 5)

    def test_list_files_and_inspect_single_document(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            dataset = Path(temporary_directory) / "dataset"
            txt_folder = dataset / "txt"
            txt_folder.mkdir(parents=True)
            (txt_folder / "artikel.txt").write_text(
                "Pembelajaran mesin membantu pengklasifikasian dokumen secara otomatis.",
                encoding="utf-8",
            )

            files = list_dataset_files(dataset)
            self.assertEqual(len(files), 1)
            self.assertEqual(files[0]["name"], "artikel.txt")
            self.assertIsNotNone(find_dataset_file(dataset, files[0]["relative_path"]))
            self.assertIsNone(find_dataset_file(dataset, "../outside.txt"))

            inspected = inspect_single_document(dataset, files[0]["relative_path"])
            self.assertIsNotNone(inspected)
            assert inspected is not None
            self.assertEqual(inspected["name"], "artikel.txt")
            prep = inspected["preprocessing"]
            self.assertGreater(prep["unique_stemmed_count"], 0)
            self.assertTrue(any(pair["changed"] for pair in prep["stemming_pairs"]))
            self.assertTrue(prep["root_words"])
            self.assertIn("ajar", [row["term"] for row in prep["root_words"]])

    def test_collection_overview_updates_dynamically_and_inspect_full_returns_complete_analysis(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            dataset = Path(temporary_directory) / "dataset"
            for folder in ("pdf", "docx", "txt"):
                (dataset / folder).mkdir(parents=True)

            pdf_path = dataset / "pdf" / "buku.pdf"
            pdf = pymupdf.open()
            page = pdf.new_page()
            page.insert_text((72, 72), "Pembelajaran mesin sangat bermanfaat.")
            pdf.save(pdf_path)
            pdf.close()

            docx_path = dataset / "docx" / "ringkasan.docx"
            word = DocxDocument()
            word.add_paragraph("Paragraf satu.")
            word.add_paragraph("Paragraf dua.")
            word.save(docx_path)

            txt_path = dataset / "txt" / "catatan.txt"
            txt_path.write_text("Baris satu\nBaris dua", encoding="utf-8")

            overview = get_collection_overview(dataset)
            self.assertEqual(overview["counts"], {"all": 3, "pdf": 1, "docx": 1, "txt": 1})

            extra_txt = dataset / "txt" / "tambahan.txt"
            extra_txt.write_text("Dokumen tambahan untuk pengujian.", encoding="utf-8")
            self.assertEqual(get_collection_overview(dataset)["counts"]["txt"], 2)
            extra_txt.unlink()
            self.assertEqual(get_collection_overview(dataset)["counts"]["txt"], 1)

            self.assertEqual(get_pdf_page_count(pdf_path), 1)
            self.assertTrue(render_pdf_page_png(pdf_path, 1).startswith(b"\x89PNG"))
            self.assertEqual(extract_docx_paragraphs(docx_path), ["Paragraf satu.", "Paragraf dua."])
            self.assertEqual(read_txt_raw(txt_path), "Baris satu\nBaris dua")

            full = inspect_document_full(dataset, "dataset/pdf/buku.pdf", query="belajar mesin")
            self.assertIsNotNone(full)
            assert full is not None
            self.assertEqual(full["pdf_page_count"], 1)
            self.assertEqual(full["word_count"], 4)
            self.assertTrue(full["analysis"]["stemming_pairs"])
            self.assertTrue(full["analysis"]["root_words"])
            self.assertIsNotNone(full["similarity_info"])

            breakdown = get_query_document_breakdown(
                dataset, "belajar mesin", "dataset/pdf/buku.pdf"
            )
            self.assertIsNotNone(breakdown)
            assert breakdown is not None
            self.assertGreater(breakdown["cosine_similarity"], 0)

if __name__ == "__main__":
    unittest.main()
