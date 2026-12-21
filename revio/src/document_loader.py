from __future__ import annotations

from pathlib import Path
from typing import Any

import pymupdf
from docx import Document as DocxDocument

SUPPORTED_FOLDERS: dict[str, str] = {
    "pdf": ".pdf",
    "docx": ".docx",
    "txt": ".txt",
}

def extract_text_from_pdf(file_path: Path) -> str:
    with pymupdf.open(file_path) as document:
        return "\n".join(
            page_text.strip()
            for page in document
            if (page_text := page.get_text("text").strip())
        )

def extract_text_from_docx(file_path: Path) -> str:
    document = DocxDocument(str(file_path))
    parts = [
        paragraph.text.strip()
        for paragraph in document.paragraphs
        if paragraph.text.strip()
    ]
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                parts.append(" ".join(cells))
    return "\n".join(parts)

def extract_text_from_txt(file_path: Path) -> str:
    return read_txt_raw(file_path).strip()

def read_txt_raw(file_path: Path) -> str:
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return file_path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError("Encoding TXT tidak didukung.")

def extract_docx_paragraphs(file_path: Path) -> list[str]:
    document = DocxDocument(str(file_path))
    paragraphs = [
        paragraph.text.strip()
        for paragraph in document.paragraphs
        if paragraph.text.strip()
    ]
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                paragraphs.append(" | ".join(cells))
    return paragraphs

def get_pdf_page_count(file_path: Path) -> int:
    with pymupdf.open(file_path) as document:
        return document.page_count

def render_pdf_page_png(file_path: Path, page_number: int, zoom: float = 1.4) -> bytes:
    safe_zoom = max(0.5, min(3.0, float(zoom)))
    with pymupdf.open(file_path) as document:
        if page_number < 1 or page_number > document.page_count:
            raise IndexError("Nomor halaman PDF di luar jangkauan.")
        page = document.load_page(page_number - 1)
        matrix = pymupdf.Matrix(safe_zoom, safe_zoom)
        pixmap = page.get_pixmap(matrix=matrix, alpha=False)
        return pixmap.tobytes("png")

def load_document(file_path: Path, dataset_dir: Path) -> dict[str, Any]:
    extension = file_path.suffix.lower()
    relative_path = file_path.relative_to(dataset_dir.parent).as_posix()
    try:
        size_bytes = file_path.stat().st_size
    except OSError as exc:
        return {
            "doc_id": relative_path,
            "name": file_path.name,
            "format": extension.lstrip(".").upper(),
            "relative_path": relative_path,
            "size_bytes": 0,
            "text": "",
            "error": f"Gagal membaca metadata dokumen: {exc}",
        }

    record: dict[str, Any] = {
        "doc_id": relative_path,
        "name": file_path.name,
        "format": extension.lstrip(".").upper(),
        "relative_path": relative_path,
        "size_bytes": size_bytes,
        "text": "",
        "error": None,
    }

    try:
        if extension == ".pdf":
            text = extract_text_from_pdf(file_path)
        elif extension == ".docx":
            text = extract_text_from_docx(file_path)
        elif extension == ".txt":
            text = extract_text_from_txt(file_path)
        else:
            raise ValueError(f"Format {extension or '(tanpa ekstensi)'} tidak didukung.")

        if not text:
            record["error"] = "Dokumen tidak mengandung teks yang dapat diekstrak."
        else:
            record["text"] = text
    except Exception as exc:
        record["error"] = f"Gagal membaca atau mengekstrak dokumen: {exc}"
    return record

def load_all_documents(dataset_dir: Path) -> list[dict[str, Any]]:
    documents: list[dict[str, Any]] = []
    for folder_name, extension in SUPPORTED_FOLDERS.items():
        folder = dataset_dir / folder_name
        if not folder.is_dir():
            continue
        for file_path in sorted(folder.iterdir(), key=lambda path: path.name.casefold()):
            if file_path.is_file() and file_path.suffix.lower() == extension:
                documents.append(load_document(file_path, dataset_dir))
    return documents

def list_dataset_files(dataset_dir: Path) -> list[dict[str, Any]]:
    files: list[dict[str, Any]] = []
    for folder_name, extension in SUPPORTED_FOLDERS.items():
        folder = dataset_dir / folder_name
        if not folder.is_dir():
            continue
        for file_path in sorted(folder.iterdir(), key=lambda path: path.name.casefold()):
            if file_path.is_file() and file_path.suffix.lower() == extension:
                relative_path = file_path.relative_to(dataset_dir.parent).as_posix()
                try:
                    size_bytes = file_path.stat().st_size
                except OSError:
                    size_bytes = 0
                files.append(
                    {
                        "name": file_path.name,
                        "format": extension.lstrip(".").upper(),
                        "folder": folder_name,
                        "relative_path": relative_path,
                        "size_bytes": size_bytes,
                    }
                )
    return files

def find_dataset_file(dataset_dir: Path, relative_path: str) -> Path | None:
    if not relative_path:
        return None
    base_parent = dataset_dir.parent.resolve()
    resolved_dataset = dataset_dir.resolve()
    try:
        candidate = (base_parent / relative_path).resolve()
        candidate.relative_to(resolved_dataset)
    except (ValueError, OSError):
        return None

    if not candidate.is_file():
        return None
    folder_name = candidate.parent.name.lower()
    expected_ext = SUPPORTED_FOLDERS.get(folder_name)
    if expected_ext and candidate.suffix.lower() == expected_ext:
        return candidate
    return None
