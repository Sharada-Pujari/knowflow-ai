"""Accounts. The first registered user becomes the admin."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, get_optional_user, require_admin
from app.core.security import create_access_token, hash_password, verify_password
from app.db.models import AuditLog, User
from app.db.session import get_db
from app.schemas.auth import AuditOut, LoginRequest, RegisterRequest, TokenOut, UserOut
from app.services.audit import record

router = APIRouter(prefix="/auth", tags=["auth"])


def user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        name=user.name,
        role=user.role,
        department=user.department,
    )


@router.post("/register", response_model=TokenOut, status_code=201)
def register(
    body: RegisterRequest,
    db: Session = Depends(get_db),
    actor: User | None = Depends(get_optional_user),
) -> TokenOut:
    email = body.email.lower()
    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        raise HTTPException(status_code=409, detail="An account with that email already exists")

    user_count = db.query(User).count()
    if user_count == 0:
        role = "admin"
    elif actor is None or actor.role != "admin":
        raise HTTPException(status_code=403, detail="Only an admin can create accounts")
    else:
        role = body.role or "employee"

    user = User(
        email=email,
        name=body.name.strip(),
        password_hash=hash_password(body.password),
        role=role,
        department=body.department.strip(),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    record(db, "register", user.id, email, actor.id if actor else user.id)
    return TokenOut(access_token=create_access_token(user.id), user=user_out(user))


@router.post("/login", response_model=TokenOut)
def login(body: LoginRequest, db: Session = Depends(get_db)) -> TokenOut:
    email = body.email.lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(body.password, user.password_hash):
        record(db, "login_failed", "", email, None)
        raise HTTPException(status_code=401, detail="Invalid email or password")
    record(db, "login", user.id, email, user.id)
    return TokenOut(access_token=create_access_token(user.id), user=user_out(user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> UserOut:
    return user_out(user)


@router.get("/users", response_model=list[UserOut])
def list_users(db: Session = Depends(get_db), _: User = Depends(require_admin)) -> list[UserOut]:
    rows = db.scalars(select(User).order_by(User.created_at.asc())).all()
    return [user_out(row) for row in rows]


@router.get("/audit", response_model=list[AuditOut])
def audit_log(db: Session = Depends(get_db), _: User = Depends(require_admin)) -> list[AuditOut]:
    rows = db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(100)).all()
    return [
        AuditOut(
            id=row.id,
            user_id=row.user_id,
            action=row.action,
            resource=row.resource,
            detail=row.detail,
            created_at=row.created_at.isoformat(),
        )
        for row in rows
    ]
