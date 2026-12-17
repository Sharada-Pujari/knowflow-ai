"""Document upload, listing, and approval-gated delete or reindex."""

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import get_current_user, require_admin
from app.db.models import User
from app.db.session import get_db
from app.services.approvals import request_approval
from app.services.audit import record
from app.services.documents import (
    UploadRejected,
    document_payload,
    get_visible_document,
    ingest_bytes,
    list_documents,
)

router = APIRouter(prefix="/documents", tags=["documents"])


def _reject(exc: UploadRejected) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=exc.detail)


@router.post("/upload", status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    department: str | None = Form(default=None),
    access_level: str = Form(default="internal"),
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
) -> dict:
    data = await file.read(get_settings().max_upload_bytes + 1)
    try:
        document = ingest_bytes(db, user, file.filename or "file.txt", data, department, access_level)
    except UploadRejected as exc:
        raise _reject(exc) from exc
    record(db, "document_upload", document.id, document.filename, user.id)
    return document_payload(document)


@router.get("")
def get_documents(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> list[dict]:
    return [document_payload(document) for document in list_documents(db, user)]


@router.delete("/{document_id}", status_code=202)
def delete_document_request(
    document_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    document = get_visible_document(db, user, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    approval = request_approval(db, user, "delete_document", document)
    return {"approval_id": approval.id, "status": approval.status, "action": approval.action}


@router.post("/{document_id}/reindex", status_code=202)
def reindex_request(
    document_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    document = get_visible_document(db, user, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    approval = request_approval(db, user, "reindex_document", document)
    return {"approval_id": approval.id, "status": approval.status, "action": approval.action}
