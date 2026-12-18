"""Store an uploaded file, chunk it, and index whatever search backends are available."""

import hashlib
import logging
import re
from pathlib import Path

from qdrant_client.models import PointStruct
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.db.models import Chunk, Document, User
from app.services.access import can_read_document, normalize_access_level
from app.services.chunking import chunk_pages
from app.services.embeddings import get_embedder
from app.services.extract import FileTypeError, extract_pages, sniff
from app.services.vectorstore import delete_points, ensure_collection, upsert_chunks

logger = logging.getLogger(__name__)

DOCUMENT_TYPES = {".pdf", ".docx", ".txt"}


class UploadRejected(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail
        super().__init__(detail)


def safe_filename(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", Path(name).name)
    return cleaned or "file"


def content_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _storage_path(document_id: str, filename: str) -> Path:
    root = Path(get_settings().data_dir).resolve()
    path = (root / "uploads" / document_id / safe_filename(filename)).resolve()
    if not path.is_relative_to(root):
        raise UploadRejected(400, "Invalid file name")
    return path


def document_payload(document: Document) -> dict:
    level = normalize_access_level(document.access_level)
    return {
        "id": document.id,
        "filename": document.filename,
        "department": document.department,
        "access_level": level,
        "chunk_count": len(document.chunks),
        "index_status": document.index_status,
        "created_at": document.created_at.isoformat(),
        "granted_user_ids": [grant.user_id for grant in (document.grants or [])] if level == "private" else [],
    }


def list_documents(db: Session, user: User) -> list[Document]:
    rows = db.scalars(
        select(Document)
        .options(selectinload(Document.chunks), selectinload(Document.grants))
        .order_by(Document.created_at.desc())
    ).all()
    return [document for document in rows if can_read_document(user, document)]


def get_visible_document(db: Session, user: User, document_id: str) -> Document | None:
    document = db.scalar(
        select(Document)
        .options(selectinload(Document.chunks), selectinload(Document.grants))
        .where(Document.id == document_id)
    )
    if document is None or not can_read_document(user, document):
        return None
    return document


def get_document_for_admin(db: Session, document_id: str) -> Document | None:
    return db.scalar(
        select(Document)
        .options(selectinload(Document.chunks), selectinload(Document.grants))
        .where(Document.id == document_id)
    )


def ingest_bytes(
    db: Session,
    user: User,
    filename: str,
    data: bytes,
    department: str | None,
    access_level: str,
) -> Document:
    settings = get_settings()
    if not data:
        raise UploadRejected(422, "The file is empty")
    if len(data) > settings.max_upload_bytes:
        raise UploadRejected(413, "File is larger than 20 MB")
    level = normalize_access_level(access_level)
    if level not in {"internal", "restricted", "private"}:
        raise UploadRejected(422, "Unknown access level")
    if level == "private" and user.role != "admin":
        raise UploadRejected(403, "Only an admin can upload a private document")
    try:
        kind = sniff(filename, data, DOCUMENT_TYPES)
        pages = extract_pages(kind, data)
    except FileTypeError as exc:
        raise UploadRejected(415, exc.detail) from exc
    drafts = chunk_pages(pages, settings.chunk_size, settings.chunk_overlap)
    if not drafts:
        raise UploadRejected(422, "No text found in this file")

    digest = content_hash(data)
    duplicate = db.scalar(select(Document).where(Document.content_hash == digest))
    if duplicate is not None:
        if can_read_document(user, duplicate):
            raise UploadRejected(409, f"This file was already ingested as {duplicate.id}")
        raise UploadRejected(409, "This file was already ingested")

    department_name = (department or user.department).strip() or user.department
    document = Document(
        owner_id=user.id,
        filename=safe_filename(filename),
        content_hash=digest,
        department=department_name,
        access_level=level,
        stored_path="",
        index_status="pending",
    )
    db.add(document)
    db.flush()
    path = _storage_path(document.id, filename)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    document.stored_path = str(path)
    for draft in drafts:
        db.add(
            Chunk(
                document_id=document.id,
                chunk_index=draft["chunk_index"],
                text=draft["text"],
                page_start=draft["page_start"],
                page_end=draft["page_end"],
            )
        )
    db.commit()
    db.refresh(document)
    _index_document(db, document)
    db.commit()
    db.refresh(document)
    return document


def _index_document(db: Session, document: Document) -> None:
    chunks = db.scalars(select(Chunk).where(Chunk.document_id == document.id)).all()
    try:
        embedder = get_embedder()
        vectors = embedder.embed([chunk.text for chunk in chunks])
        ensure_collection(embedder.dim)
        points = [
            PointStruct(
                id=chunk.id,
                vector=vector,
                payload={
                    "document_id": document.id,
                    "chunk_id": chunk.id,
                    "source_name": document.filename,
                    "page_start": chunk.page_start,
                    "page_end": chunk.page_end,
                    "department": document.department,
                    "access_level": normalize_access_level(document.access_level),
                    "text": chunk.text,
                },
            )
            for chunk, vector in zip(chunks, vectors)
        ]
        upsert_chunks(points)
        document.index_status = "indexed"
    except Exception:
        logger.exception("could not embed document %s", document.id)
        document.index_status = "keyword_only"


def reindex_document(db: Session, document: Document) -> Document:
    path = Path(document.stored_path)
    if not path.is_file():
        raise UploadRejected(422, "The original file is missing, so it cannot be reindexed")
    data = path.read_bytes()
    kind = sniff(document.filename, data, DOCUMENT_TYPES)
    drafts = chunk_pages(
        extract_pages(kind, data),
        get_settings().chunk_size,
        get_settings().chunk_overlap,
    )
    if not drafts:
        raise UploadRejected(422, "No text found in this file")
    old_ids = [chunk.id for chunk in document.chunks]
    for chunk in list(document.chunks):
        db.delete(chunk)
    db.flush()
    try:
        delete_points(old_ids)
    except Exception:
        logger.exception("could not delete old vectors for %s", document.id)
    for draft in drafts:
        db.add(
            Chunk(
                document_id=document.id,
                chunk_index=draft["chunk_index"],
                text=draft["text"],
                page_start=draft["page_start"],
                page_end=draft["page_end"],
            )
        )
    db.commit()
    db.refresh(document)
    _index_document(db, document)
    db.commit()
    db.refresh(document)
    return document


def delete_document(db: Session, document: Document) -> None:
    point_ids = [chunk.id for chunk in document.chunks]
    try:
        delete_points(point_ids)
    except Exception:
        logger.exception("could not delete vectors for %s", document.id)
    path = Path(document.stored_path)
    if path.is_file():
        path.unlink()
        parent = path.parent
        if parent.is_dir() and not any(parent.iterdir()):
            parent.rmdir()
    db.delete(document)
    db.commit()
