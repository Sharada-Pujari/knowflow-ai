"""Admin decisions for delete and reindex."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import require_admin
from app.db.models import Approval, User
from app.db.session import get_db
from app.services.approvals import approve, reject
from app.services.documents import UploadRejected

router = APIRouter(prefix="/approvals", tags=["approvals"])


def _payload(approval: Approval) -> dict:
    return {
        "id": approval.id,
        "action": approval.action,
        "resource_id": approval.resource_id,
        "status": approval.status,
        "requester_id": approval.requester_id,
        "created_at": approval.created_at.isoformat(),
    }


@router.get("")
def list_approvals(db: Session = Depends(get_db), _: User = Depends(require_admin)) -> list[dict]:
    rows = db.scalars(select(Approval).order_by(Approval.created_at.desc()).limit(100)).all()
    return [_payload(row) for row in rows]


@router.post("/{approval_id}/approve")
def approve_request(
    approval_id: str,
    db: Session = Depends(get_db),
    actor: User = Depends(require_admin),
) -> dict:
    approval = db.get(Approval, approval_id)
    if approval is None:
        raise HTTPException(status_code=404, detail="Approval not found")
    if approval.status != "pending":
        raise HTTPException(status_code=409, detail="This request was already resolved")
    try:
        approval = approve(db, actor, approval)
    except UploadRejected as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return _payload(approval)


@router.post("/{approval_id}/reject")
def reject_request(
    approval_id: str,
    db: Session = Depends(get_db),
    actor: User = Depends(require_admin),
) -> dict:
    approval = db.get(Approval, approval_id)
    if approval is None:
        raise HTTPException(status_code=404, detail="Approval not found")
    if approval.status != "pending":
        raise HTTPException(status_code=409, detail="This request was already resolved")
    return _payload(reject(db, actor, approval))
