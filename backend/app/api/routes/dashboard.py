"""Counts for the signed-in user."""

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.models import Approval, Conversation, User
from app.db.session import get_db
from app.services.datasets import list_datasets
from app.services.documents import list_documents

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    pending = 0
    if user.role == "admin":
        pending = db.scalar(select(func.count()).select_from(Approval).where(Approval.status == "pending")) or 0
    conversations = db.scalar(
        select(func.count()).select_from(Conversation).where(Conversation.user_id == user.id)
    ) or 0
    return {
        "documents": len(list_documents(db, user)),
        "datasets": len(list_datasets(db, user)),
        "conversations": conversations,
        "pending_approvals": pending,
    }
