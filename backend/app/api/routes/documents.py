"""Document upload, listing, grants, and approval-gated delete or reindex."""

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import get_current_user, require_admin
from app.db.models import User
from app.db.session import get_db
from app.services.access import grant_private_access, normalize_access_level, revoke_private_access
from app.services.approvals import request_approval
from app.services.audit import record
from app.services.documents import (
    UploadRejected,
    document_payload,
    get_document_for_admin,
    get_visible_document,
    ingest_bytes,
    list_documents,
)

router = APIRouter(prefix="/documents", tags=["documents"])


class GrantRequest(BaseModel):
    email: EmailStr


def _reject(exc: UploadRejected) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=exc.detail)


def _require_private_document(db: Session, document_id: str):
    document = get_document_for_admin(db, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    if normalize_access_level(document.access_level) != "private":
        raise HTTPException(status_code=400, detail="Only private documents use explicit grants")
    return document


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


@router.get("/{document_id}/grants")
def list_grants(
    document_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> list[dict]:
    document = _require_private_document(db, document_id)
    if not document.grants:
        return []
    user_ids = [grant.user_id for grant in document.grants]
    users = {
        user.id: user
        for user in db.scalars(select(User).where(User.id.in_(user_ids))).all()
    }
    return [
        {
            "user_id": grant.user_id,
            "email": users[grant.user_id].email if grant.user_id in users else "",
            "name": users[grant.user_id].name if grant.user_id in users else "",
            "granted_at": grant.created_at.isoformat(),
        }
        for grant in document.grants
    ]


@router.post("/{document_id}/grants", status_code=201)
def create_grant(
    document_id: str,
    body: GrantRequest,
    db: Session = Depends(get_db),
    actor: User = Depends(require_admin),
) -> dict:
    document = _require_private_document(db, document_id)
    grantee = db.scalar(select(User).where(User.email == body.email.lower()))
    if grantee is None or grantee.status != "active" or grantee.role == "admin":
        raise HTTPException(status_code=404, detail="Active employee not found")
    grant = grant_private_access(db, document, grantee, actor)
    record(db, "document_grant", document.id, grantee.email, actor.id)
    return {
        "user_id": grant.user_id,
        "email": grantee.email,
        "name": grantee.name,
        "granted_at": grant.created_at.isoformat(),
    }


@router.delete("/{document_id}/grants/{user_id}", status_code=200)
def delete_grant(
    document_id: str,
    user_id: str,
    db: Session = Depends(get_db),
    actor: User = Depends(require_admin),
) -> dict:
    document = _require_private_document(db, document_id)
    removed = revoke_private_access(db, document, user_id)
    if not removed:
        raise HTTPException(status_code=404, detail="Grant not found")
    record(db, "document_revoke", document.id, user_id, actor.id)
    return {"status": "revoked", "user_id": user_id}
