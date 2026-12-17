"""Append-only record of sensitive actions."""

from sqlalchemy.orm import Session

from app.db.models import AuditLog


def record(db: Session, action: str, resource: str = "", detail: str = "", user_id: str | None = None) -> None:
    db.add(AuditLog(user_id=user_id, action=action, resource=resource, detail=detail[:500]))
    db.commit()
