# Revio — Pencarian Dokumen

Revio adalah aplikasi Document Information Retrieval berbasis web menggunakan Python Flask untuk mencari informasi dalam dokumen PDF, DOCX, dan TXT. Pengguna memasukkan kata kunci pada satu halaman utama dan langsung mendapatkan peringkat dokumen berdasarkan kemiripan informasi menggunakan **Vector Space Model (VSM)**, pembobotan **TF-IDF**, dan **Cosine Similarity**.

## Menjalankan

Gunakan Python 3.10 atau yang lebih baru. Dari folder proyek, jalankan:

```powershell
pip install -r requirements.txt
python app.py
```

Buka `http://127.0.0.1:5000`. Server lokal dijalankan melalui Waitress sehingga siap dipakai secara stabil di lingkungan lokal.

## Struktur Proyek

```text
revio/
├── app.py
├── requirements.txt
├── routes/
│   └── web.py
├── src/
│   ├── document_loader.py   # Ekstraksi PDF, DOCX, dan TXT
│   ├── tokenization.py      # Case folding dan tokenisasi
│   ├── filtering.py         # Stopword removal bahasa Indonesia (Sastrawi)
│   ├── stemming.py          # Stemming bahasa Indonesia (Sastrawi / Nazief-Adriani)
│   ├── preprocessing.py     # Pipeline preprocessing berurutan
│   ├── term_frequency.py    # Perhitungan Term Frequency (TF)
│   ├── indexing.py          # Pembentukan vocabulary dan Document Frequency (DF)
│   ├── tfidf.py             # Pembobotan TF-IDF dan vektor VSM
│   ├── similarity.py        # Perhitungan Cosine Similarity
│   └── retrieval.py         # Orkestrasi pencarian & caching korpus
├── dataset/
│   ├── pdf/
│   ├── docx/
│   └── txt/
├── templates/
└── static/
```

## Menambahkan Dokumen

Letakkan dokumen langsung ke folder sesuai formatnya (`dataset/pdf/`, `dataset/docx/`, atau `dataset/txt/`). Korpus dibaca, dipreprocess, dan diindeks saat pencarian pertama, lalu diperbarui otomatis ketika file di `dataset/` berubah.

## Metode Information Retrieval

1. **Preprocessing (`preprocessing.py`)**:
   - **Case folding & tokenizing (`tokenization.py`)**: menormalisasi teks ke huruf kecil dan mengekstrak token kata.
   - **Filtering (`filtering.py`)**: menghapus kata umum menggunakan daftar stopword bahasa Indonesia dari library Sastrawi.
   - **Stemming (`stemming.py`)**: mengembalikan kata ke bentuk dasar menggunakan library **Sastrawi** (implementasi algoritma Nazief-Adriani).
2. **Indexing & Pembobotan (`term_frequency.py`, `indexing.py`, `tfidf.py`)**:
   - Dokumen dan query menggunakan vocabulary serta nilai IDF yang sama.
   - Rumus yang diterapkan:

```text
IDF(t) = ln((1 + N) / (1 + df_t)) + 1
TF-IDF(t, d) = TF(t, d) × IDF(t)
cosine(q, d) = (q · d) / (||q|| × ||d||)
```

3. **Pemeringkatan (`similarity.py`, `retrieval.py`)**:
   - Dokumen dengan Cosine Similarity > 0 diurutkan dari skor tertinggi ke terendah dan ditampilkan beserta detail preprocessing serta perhitungan TF-IDF.

## Pengujian

```powershell
python -m unittest discover -s tests -v
```
