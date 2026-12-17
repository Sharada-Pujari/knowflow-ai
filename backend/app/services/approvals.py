"""Delete and reindex wait for an admin to approve them."""

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.db.models import Approval, Document, User
from app.services.audit import record
from app.services.documents import delete_document, reindex_document


def request_approval(db: Session, user: User, action: str, document: Document) -> Approval:
    approval = Approval(requester_id=user.id, action=action, resource_id=document.id, status="pending")
    db.add(approval)
    db.commit()
    db.refresh(approval)
    record(db, "approval_requested", approval.id, f"{action}:{document.id}", user.id)
    return approval


def approve(db: Session, actor: User, approval: Approval) -> Approval:
    if approval.status != "pending":
        return approval
    document = db.get(Document, approval.resource_id)
    if document is None:
        approval.status = "rejected"
        approval.resolved_at = datetime.now(timezone.utc)
        db.commit()
        return approval
    if approval.action == "delete_document":
        delete_document(db, document)
    elif approval.action == "reindex_document":
        reindex_document(db, document)
    else:
        raise ValueError("Unknown approval action")
    approval.status = "approved"
    approval.resolved_at = datetime.now(timezone.utc)
    db.add(approval)
    db.commit()
    db.refresh(approval)
    record(db, "approval_granted", approval.id, approval.action, actor.id)
    return approval


def reject(db: Session, actor: User, approval: Approval) -> Approval:
    if approval.status != "pending":
        return approval
    approval.status = "rejected"
    approval.resolved_at = datetime.now(timezone.utc)
    db.commit()
    record(db, "approval_rejected", approval.id, approval.action, actor.id)
    return approval
