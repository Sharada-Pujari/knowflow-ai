"""Accounts. One admin is configured. Employees wait for approval."""

from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import get_current_user, get_optional_user, require_admin
from app.core.security import create_access_token, hash_password, verify_password
from app.db.models import AuditLog, User
from app.db.session import get_db
from app.schemas.auth import AccountRequestOut, ApproveRequest, AuditOut, LoginRequest, RegisterRequest, TokenOut, UserOut
from app.services.audit import record

router = APIRouter(prefix="/auth", tags=["auth"])


def user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        name=user.name,
        role=user.role,
        status=user.status,
        department=user.department,
    )


def _load_user(db: Session, user_id: str) -> User:
    user = db.get(User, user_id)
    if user is None or user.role == "admin":
        raise HTTPException(status_code=404, detail="Account not found")
    return user


@router.post("/register", status_code=201)
def register(
    body: RegisterRequest,
    db: Session = Depends(get_db),
    actor: User | None = Depends(get_optional_user),
) -> dict:
    email = body.email.lower()
    if email == get_settings().admin_email.strip().lower():
        raise HTTPException(status_code=409, detail="An account with that email already exists")
    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        raise HTTPException(status_code=409, detail="An account with that email already exists")

    if actor is not None and actor.role == "admin":
        role = body.role if body.role in {"employee", "analyst"} else "employee"
        user = User(
            email=email,
            name=body.name.strip(),
            password_hash=hash_password(body.password),
            role=role,
            status="active",
            department=body.department.strip(),
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        record(db, "register", user.id, email, actor.id)
        return TokenOut(access_token=create_access_token(user.id), user=user_out(user)).model_dump()

    user = User(
        email=email,
        name=body.name.strip(),
        password_hash=hash_password(body.password),
        role="employee",
        status="pending",
        department=body.department.strip(),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    record(db, "account_requested", user.id, email, None)
    return AccountRequestOut(
        status="pending",
        message="Your account is waiting for an admin to approve it.",
    ).model_dump()


@router.post("/login", response_model=TokenOut)
def login(body: LoginRequest, db: Session = Depends(get_db)) -> TokenOut:
    email = body.email.lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(body.password, user.password_hash):
        record(db, "login_failed", "", email, None)
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if user.status == "pending":
        raise HTTPException(status_code=403, detail="An admin still needs to approve this account")
    if user.status != "active":
        raise HTTPException(status_code=403, detail="An admin declined this account")
    record(db, "login", user.id, email, user.id)
    return TokenOut(access_token=create_access_token(user.id), user=user_out(user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> UserOut:
    return user_out(user)


@router.get("/users", response_model=list[UserOut])
def list_users(db: Session = Depends(get_db), _: User = Depends(require_admin)) -> list[UserOut]:
    rows = db.scalars(select(User).order_by(User.created_at.asc())).all()
    return [user_out(row) for row in rows]


@router.post("/users/{user_id}/approve", response_model=UserOut)
def approve_user(
    user_id: str,
    body: ApproveRequest = Body(default_factory=ApproveRequest),
    db: Session = Depends(get_db),
    actor: User = Depends(require_admin),
) -> UserOut:
    user = _load_user(db, user_id)
    user.status = "active"
    if user.role not in {"employee", "analyst"}:
        user.role = "employee"
    if body.department is not None:
        user.department = body.department
    db.commit()
    db.refresh(user)
    record(db, "account_approved", user.id, user.email, actor.id)
    return user_out(user)


@router.post("/users/{user_id}/reject", response_model=UserOut)
def reject_user(user_id: str, db: Session = Depends(get_db), actor: User = Depends(require_admin)) -> UserOut:
    user = _load_user(db, user_id)
    user.status = "rejected"
    db.commit()
    db.refresh(user)
    record(db, "account_rejected", user.id, user.email, actor.id)
    return user_out(user)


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
