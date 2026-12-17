"""Pull text out of PDF, DOCX, and TXT uploads and keep page numbers."""

import io
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph
from pypdf import PdfReader


class FileTypeError(Exception):
    def __init__(self, detail: str) -> None:
        self.detail = detail
        super().__init__(detail)


def sniff(filename: str, data: bytes, allowed: set[str]) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix not in allowed:
        raise FileTypeError("Upload a supported file type")
    if suffix == ".pdf":
        if not data.startswith(b"%PDF"):
            raise FileTypeError("This file is not a PDF")
        return "pdf"
    if suffix in {".docx", ".xlsx"}:
        if not data.startswith(b"PK"):
            raise FileTypeError("This file is not a valid Office document")
        return suffix[1:]
    if suffix in {".txt", ".csv"}:
        try:
            data.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise FileTypeError("Text files must be UTF-8") from exc
        return suffix[1:]
    raise FileTypeError("Upload a supported file type")


def extract_pages(kind: str, data: bytes) -> list[tuple[int, str]]:
    if kind == "pdf":
        return _pdf_pages(data)
    if kind == "docx":
        return _docx_pages(data)
    if kind == "txt":
        return _txt_pages(data)
    raise FileTypeError("This file cannot be indexed as a document")


def _pdf_pages(data: bytes) -> list[tuple[int, str]]:
    try:
        reader = PdfReader(io.BytesIO(data))
    except Exception as exc:
        raise FileTypeError("Could not read this PDF") from exc
    pages: list[tuple[int, str]] = []
    for index, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        if text.strip():
            pages.append((index, text))
    return pages


def _has_page_break(paragraph: Paragraph) -> bool:
    xml = paragraph._p.xml
    return 'w:type="page"' in xml or "w:type='page'" in xml


def _docx_pages(data: bytes) -> list[tuple[int, str]]:
    try:
        document = Document(io.BytesIO(data))
    except Exception as exc:
        raise FileTypeError("Could not read this document") from exc
    pages: list[list[str]] = [[]]
    for child in document.element.body.iterchildren():
        if child.tag == qn("w:p"):
            paragraph = Paragraph(child, document)
            if _has_page_break(paragraph) and pages[-1]:
                pages.append([])
            if paragraph.text.strip():
                pages[-1].append(paragraph.text.strip())
        elif child.tag == qn("w:tbl"):
            table = Table(child, document)
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if cells:
                    pages[-1].append(" | ".join(dict.fromkeys(cells)))
    numbered: list[tuple[int, str]] = []
    for index, lines in enumerate(pages, start=1):
        text = "\n".join(lines).strip()
        if text:
            numbered.append((index, text))
    return numbered


def _txt_pages(data: bytes) -> list[tuple[int, str]]:
    text = data.decode("utf-8-sig")
    pages = []
    for index, part in enumerate(text.split("\f"), start=1):
        if part.strip():
            pages.append((index, part))
    return pages
