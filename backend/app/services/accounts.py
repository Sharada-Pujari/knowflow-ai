"""The one admin account is created from settings, not from the signup form."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.models import User


def ensure_admin(db: Session) -> User:
    settings = get_settings()
    email = settings.admin_email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(
            email=email,
            name=settings.admin_name.strip() or "Admin",
            password_hash=hash_password(settings.admin_password),
            role="admin",
            status="active",
            department=settings.admin_department.strip() or "General",
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user
    changed = False
    if user.role != "admin":
        user.role = "admin"
        changed = True
    if user.status != "active":
        user.status = "active"
        changed = True
    if changed:
        db.commit()
        db.refresh(user)
    return user
