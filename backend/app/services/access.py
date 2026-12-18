"""Who can read a document. Filtering happens before any text is returned."""

from sqlalchemy.orm import Session

from app.db.models import Document, DocumentGrant, User

# UI and older uploads may say confidential; private is the canonical name.
PRIVATE_LEVELS = frozenset({"private", "confidential"})
ACCESS_LEVELS = frozenset({"internal", "restricted", "private", "confidential"})


def normalize_access_level(value: str) -> str:
    level = (value or "").strip().lower()
    if level in PRIVATE_LEVELS:
        return "private"
    return level


def can_read_document(user: User, document: Document) -> bool:
    if user.role == "admin":
        return True
    level = normalize_access_level(document.access_level)
    if level == "internal":
        return True
    if level == "restricted":
        return user.department == document.department
    if level == "private":
        return any(grant.user_id == user.id for grant in (document.grants or []))
    return False


def user_has_private_grant(db: Session, user_id: str, document_id: str) -> bool:
    return (
        db.query(DocumentGrant)
        .filter(DocumentGrant.document_id == document_id, DocumentGrant.user_id == user_id)
        .first()
        is not None
    )


def grant_private_access(db: Session, document: Document, grantee: User, actor: User) -> DocumentGrant:
    existing = (
        db.query(DocumentGrant)
        .filter(DocumentGrant.document_id == document.id, DocumentGrant.user_id == grantee.id)
        .first()
    )
    if existing is not None:
        return existing
    grant = DocumentGrant(
        document_id=document.id,
        user_id=grantee.id,
        granted_by=actor.id,
    )
    db.add(grant)
    db.commit()
    db.refresh(grant)
    return grant


def revoke_private_access(db: Session, document: Document, user_id: str) -> bool:
    grant = (
        db.query(DocumentGrant)
        .filter(DocumentGrant.document_id == document.id, DocumentGrant.user_id == user_id)
        .first()
    )
    if grant is None:
        return False
    db.delete(grant)
    db.commit()
    return True
