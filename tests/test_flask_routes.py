from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import pymupdf
from docx import Document as DocxDocument

from app import create_app

class FlaskSearchRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.dataset = Path(self.temporary_directory.name) / "dataset"
        self.app = create_app(self.dataset)
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def _create_sample_corpus(self) -> None:
        pdf_path = self.dataset / "pdf" / "artikel_ai.pdf"
        pdf = pymupdf.open()
        page = pdf.new_page()
        page.insert_text((72, 72), "Pembelajaran mesin dan kecerdasan buatan di Indonesia.")
        pdf.save(pdf_path)
        pdf.close()

        docx_path = self.dataset / "docx" / "panduan.docx"
        docx = DocxDocument()
        docx.add_paragraph("Paragraf pertama mengenai sistem informasi.")
        docx.add_paragraph("Paragraf kedua membahas klasifikasi dokumen.")
        docx.save(docx_path)

        (self.dataset / "txt" / "catatan.txt").write_text(
            "Baris pertama catatan penelitian.\n\nBaris kedua mengenai pendidikan.",
            encoding="utf-8",
        )

    def test_home_page_is_search_focused_and_collection_has_own_route(self) -> None:
        self._create_sample_corpus()
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        html = response.data.decode("utf-8")

        self.assertIn("Temukan Dokumen yang Anda Butuhkan", html)
        self.assertIn("Cari Dokumen", html)
        self.assertIn('href="/koleksi"', html)
        self.assertNotIn('href="/tentang"', html)
        self.assertNotIn("collectionTable", html)
        self.assertNotIn("Find What Matters.", html)

        col_resp = self.client.get("/koleksi")
        self.assertEqual(col_resp.status_code, 200)
        col_html = col_resp.data.decode("utf-8")
        self.assertIn("Koleksi Dokumen", col_html)
        self.assertIn("koleksi.png", col_html)
        self.assertNotIn("<th>Status</th>", col_html)
        self.assertNotIn("Buka PDF", col_html)
        self.assertIn("Buka Dokumen", col_html)
        self.assertIn("artikel_ai.pdf", col_html)
        self.assertIn("panduan.docx", col_html)
        self.assertIn("catatan.txt", col_html)

        self.assertEqual(self.client.get("/tentang").status_code, 404)

    def test_query_returns_ranked_results_and_similarity_analysis(self) -> None:
        self._create_sample_corpus()
        response = self.client.get("/?q=pembelajaran+mesin")
        self.assertEqual(response.status_code, 200)
        html = response.data.decode("utf-8")

        self.assertIn("Hasil Pencarian", html)
        self.assertIn("Analisis Kemiripan Dokumen", html)
        self.assertIn("artikel_ai.pdf", html)
        self.assertIn("Peringkat 1", html)
        self.assertIn('role="progressbar"', html)
        self.assertIn("Nazief-Adriani", html)
        self.assertIn("TF-IDF", html)
        self.assertIn("Cosine Similarity", html)
        self.assertNotIn('aria-label="Metode temu balik"', html)
        self.assertIn("Waktu pencarian", html)

    def test_query_without_match_shows_standard_indonesian_message(self) -> None:
        self._create_sample_corpus()
        response = self.client.get("/?q=astronomi+kuantum")
        self.assertEqual(response.status_code, 200)
        html = response.data.decode("utf-8")
        self.assertIn("Tidak ditemukan dokumen yang sesuai dengan kata kunci Anda.", html)

    def test_document_detail_page_renders_pdf_docx_txt_and_four_analysis_tabs(self) -> None:
        self._create_sample_corpus()

        pdf_resp = self.client.get("/dokumen?path=dataset/pdf/artikel_ai.pdf&q=mesin")
        self.assertEqual(pdf_resp.status_code, 200)
        pdf_html = pdf_resp.data.decode("utf-8")
        self.assertIn("Kembali ke Hasil Pencarian", pdf_html)
        self.assertNotIn("Kembali ke Koleksi Dokumen", pdf_html)
        self.assertNotIn("Status Pembacaan", pdf_html)
        self.assertIn("Detail dan Analisis Dokumen", pdf_html)
        self.assertIn("Ekstraksi Teks", pdf_html)
        self.assertIn("Preprocessing", pdf_html)
        self.assertIn("Hasil Stemming", pdf_html)
        self.assertIn("Frekuensi Kata Dasar", pdf_html)
        self.assertIn("Perhitungan TF-IDF", pdf_html)
        self.assertIn("Rincian Perhitungan TF-IDF terhadap Kata Kunci", pdf_html)
        self.assertIn("Bobot TF-IDF", pdf_html)
        self.assertIn("1. Case Folding", pdf_html)
        self.assertIn("2. Tokenizing", pdf_html)
        self.assertIn("3. Filtering", pdf_html)
        self.assertIn("4. Stemming", pdf_html)
        self.assertIn("ajar", pdf_html)

        tfidf_tab_resp = self.client.get("/dokumen?path=dataset/pdf/artikel_ai.pdf&q=mesin&tab=tfidf")
        self.assertEqual(tfidf_tab_resp.status_code, 200)
        self.assertIn('data-initial-tab="tfidf"', tfidf_tab_resp.data.decode("utf-8"))

        page_img = self.client.get("/dokumen/pdf-page?path=dataset/pdf/artikel_ai.pdf&page=1&zoom=1.2")
        self.assertEqual(page_img.status_code, 200)
        self.assertEqual(page_img.mimetype, "image/png")

        raw_pdf = self.client.get("/dokumen/file?path=dataset/pdf/artikel_ai.pdf")
        self.assertEqual(raw_pdf.status_code, 200)
        self.assertEqual(raw_pdf.mimetype, "application/pdf")
        raw_pdf.close()

        docx_resp = self.client.get("/dokumen?path=dataset/docx/panduan.docx")
        self.assertEqual(docx_resp.status_code, 200)
        docx_html = docx_resp.data.decode("utf-8")
        self.assertIn("Paragraf pertama mengenai sistem informasi.", docx_html)
        self.assertIn("Paragraf kedua membahas klasifikasi dokumen.", docx_html)
        self.assertIn("Perhitungan TF-IDF", docx_html)
        self.assertIn("docTfidfTable", docx_html)

        txt_resp = self.client.get("/dokumen?path=dataset/txt/catatan.txt")
        self.assertEqual(txt_resp.status_code, 200)
        txt_html = txt_resp.data.decode("utf-8")
        self.assertIn("Baris pertama catatan penelitian.", txt_html)

        bad_resp = self.client.get("/dokumen?path=../app.py")
        self.assertEqual(bad_resp.status_code, 404)

    def test_api_endpoints_work_and_block_traversal(self) -> None:
        self._create_sample_corpus()
        resp = self.client.get("/api/document?path=dataset/txt/catatan.txt")
        self.assertEqual(resp.status_code, 200)
        payload = resp.get_json()
        self.assertEqual(payload["name"], "catatan.txt")
        self.assertIn("stemming_pairs", payload["preprocessing"])
        self.assertIn("root_words", payload["preprocessing"])

        sim_resp = self.client.get(
            "/api/similarity-detail?q=penelitian&path=dataset/txt/catatan.txt"
        )
        self.assertEqual(sim_resp.status_code, 200)
        sim_payload = sim_resp.get_json()
        self.assertGreater(sim_payload["cosine_similarity"], 0)
        self.assertTrue(sim_payload["term_weights"])

        bad = self.client.get("/api/document?path=../app.py")
        self.assertEqual(bad.status_code, 404)

    def test_corrupt_file_is_reported_in_collection_and_detail_without_crashing(self) -> None:
        self._create_sample_corpus()
        (self.dataset / "pdf" / "rusak.pdf").write_bytes(b"bukan pdf valid")

        home = self.client.get("/koleksi")
        self.assertEqual(home.status_code, 200)
        home_html = home.data.decode("utf-8")
        self.assertIn("rusak.pdf", home_html)
        self.assertIn("dokumen gagal dibaca", home_html)

        detail = self.client.get("/dokumen?path=dataset/pdf/rusak.pdf")
        self.assertEqual(detail.status_code, 200)
        detail_html = detail.data.decode("utf-8")
        self.assertIn("Dokumen Gagal Dibaca", detail_html)

    def test_search_handles_empty_dataset_and_unknown_routes(self) -> None:
        response = self.client.get("/?q=informasi")
        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "Tidak ditemukan dokumen yang sesuai dengan kata kunci Anda.",
            response.data.decode("utf-8"),
        )
        self.assertEqual(self.client.get("/preprocessing").status_code, 404)

if __name__ == "__main__":
    unittest.main()
