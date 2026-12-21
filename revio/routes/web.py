from __future__ import annotations

import logging

from flask import (
    Blueprint,
    Response,
    current_app,
    jsonify,
    render_template,
    request,
    send_file,
)

from src.document_loader import find_dataset_file, render_pdf_page_png
from src.retrieval import (
    get_collection_overview,
    get_query_document_breakdown,
    inspect_document_full,
    inspect_single_document,
    search_documents,
)

logger = logging.getLogger(__name__)
web = Blueprint("web", __name__)

@web.get("/")
def search():
    dataset_dir = current_app.config["DATASET_DIR"]
    overview = get_collection_overview(dataset_dir)

    query = request.args.get("q", "")
    result = (
        search_documents(query, dataset_dir, top_k=None, include_full_details=False)
        if query.strip()
        else None
    )
    return render_template(
        "search.html",
        query=query,
        result=result,
        overview=overview,
        active_nav="beranda",
    )

@web.get("/koleksi")
def collection():
    dataset_dir = current_app.config["DATASET_DIR"]
    overview = get_collection_overview(dataset_dir)
    return render_template(
        "collection.html",
        overview=overview,
        active_nav="koleksi",
    )

@web.get("/dokumen")
def document_detail():
    dataset_dir = current_app.config["DATASET_DIR"]
    relative_path = request.args.get("path", "").strip()
    query = request.args.get("q", "").strip()
    back_source = request.args.get("from", "").strip()
    initial_tab = request.args.get("tab", "").strip().lower()
    if initial_tab not in {"ekstraksi", "preprocessing", "stemming", "frekuensi", "tfidf"}:
        initial_tab = "ekstraksi"

    doc = (
        inspect_document_full(dataset_dir, relative_path, query=query)
        if relative_path
        else None
    )
    if doc is not None and logger.isEnabledFor(logging.DEBUG):
        logger.debug(
            "[UI /dokumen] file=%s | pasangan_stemming=%d | sampel=%s",
            doc["name"],
            len(doc["analysis"]["stemming_pairs"]),
            doc["analysis"]["stemming_pairs"][:10],
        )
    status_code = 200 if doc is not None else 404
    return (
        render_template(
            "document_detail.html",
            doc=doc,
            query=query,
            back_source=back_source,
            initial_tab=initial_tab,
            active_nav="beranda" if back_source == "search" else "koleksi",
        ),
        status_code,
    )

@web.get("/dokumen/file")
def document_raw_file():
    dataset_dir = current_app.config["DATASET_DIR"]
    relative_path = request.args.get("path", "").strip()
    file_path = find_dataset_file(dataset_dir, relative_path)
    if file_path is None or file_path.suffix.lower() != ".pdf":
        return jsonify({"error": "File PDF tidak ditemukan."}), 404

    response = send_file(
        file_path,
        mimetype="application/pdf",
        as_attachment=False,
        download_name=file_path.name,
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response

@web.get("/dokumen/pdf-page")
def document_pdf_page():
    dataset_dir = current_app.config["DATASET_DIR"]
    relative_path = request.args.get("path", "").strip()
    file_path = find_dataset_file(dataset_dir, relative_path)
    if file_path is None or file_path.suffix.lower() != ".pdf":
        return jsonify({"error": "File PDF tidak ditemukan."}), 404

    try:
        page_num = int(request.args.get("page", "1"))
        zoom = float(request.args.get("zoom", "1.4"))
        png_bytes = render_pdf_page_png(file_path, page_num, zoom=zoom)
    except (ValueError, IndexError) as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": f"Gagal merender halaman PDF: {exc}"}), 500

    return Response(
        png_bytes,
        mimetype="image/png",
        headers={
            "Cache-Control": "private, max-age=300",
            "X-Content-Type-Options": "nosniff",
        },
    )

@web.get("/api/document")
def api_document():
    relative_path = request.args.get("path", "").strip()
    if not relative_path:
        return jsonify({"error": "Parameter 'path' wajib diisi."}), 400

    details = inspect_single_document(current_app.config["DATASET_DIR"], relative_path)
    if details is None:
        return jsonify({"error": "Dokumen tidak ditemukan."}), 404
    return jsonify(details)

@web.get("/api/similarity-detail")
def api_similarity_detail():
    query = request.args.get("q", "").strip()
    relative_path = request.args.get("path", "").strip()
    if not query or not relative_path:
        return jsonify({"error": "Parameter 'q' dan 'path' wajib diisi."}), 400

    details = get_query_document_breakdown(
        current_app.config["DATASET_DIR"], query, relative_path
    )
    if details is None:
        return jsonify({"error": "Rincian perhitungan tidak tersedia."}), 404
    return jsonify(details)
