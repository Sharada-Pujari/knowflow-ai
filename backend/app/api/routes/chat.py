"""One supervised turn, plus that user's own history."""

import time

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.deps import get_current_user
from app.db.models import Conversation, Message, User
from app.db.session import get_db
from app.services.assistant import run_assistant

router = APIRouter(prefix="/chat", tags=["chat"])


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    conversation_id: str | None = None


def _message_payload(message: Message) -> dict:
    return {
        "role": message.role,
        "content": message.content,
        "citations": message.citations or [],
        "trace": message.trace or [],
        "analytics": message.analytics,
        "latency_ms": message.latency_ms,
        "token_usage": message.token_usage,
        "created_at": message.created_at.isoformat(),
    }


def _conversation_payload(conversation: Conversation) -> dict:
    return {
        "id": conversation.id,
        "title": conversation.title,
        "created_at": conversation.created_at.isoformat(),
        "messages": [_message_payload(message) for message in conversation.messages],
    }


@router.post("")
def chat(body: ChatRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    if body.conversation_id:
        conversation = db.scalar(
            select(Conversation)
            .options(selectinload(Conversation.messages))
            .where(Conversation.id == body.conversation_id, Conversation.user_id == user.id)
        )
        if conversation is None:
            raise HTTPException(status_code=404, detail="Conversation not found")
    else:
        conversation = Conversation(user_id=user.id, title=body.message.strip()[:80] or "New conversation")
        db.add(conversation)
        db.flush()

    history = [
        {"role": message.role, "content": message.content}
        for message in conversation.messages
    ]
    started = time.perf_counter()
    result = run_assistant(user.id, body.message.strip(), history, conversation.id)
    if result.get("llm_required"):
        citations = result.get("citations") or []
        db.rollback()
        raise HTTPException(
            status_code=503,
            detail={
                "message": "No language model is connected, so this is the matching passage from your file rather than a written answer.",
                "citations": citations,
            },
        )
    latency_ms = int((time.perf_counter() - started) * 1000)
    analytics = (result.get("analytics") or {}).get("report")
    db.add(Message(conversation_id=conversation.id, role="user", content=body.message.strip()))
    db.add(
        Message(
            conversation_id=conversation.id,
            role="assistant",
            content=result.get("answer") or "",
            citations=result.get("citations") or [],
            trace=result.get("trace") or [],
            analytics=analytics,
            latency_ms=latency_ms,
            token_usage=result.get("token_usage"),
        )
    )
    db.commit()
    return {
        "conversation_id": conversation.id,
        "answer": result.get("answer") or "",
        "citations": result.get("citations") or [],
        "abstained": bool(result.get("abstained")),
        "trace": result.get("trace") or [],
        "latency_ms": latency_ms,
        "token_usage": result.get("token_usage"),
        "analytics": analytics,
        "response_kind": result.get("response_kind") or "",
    }


@router.get("/history")
def history(
    conversation_id: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[dict]:
    query = (
        select(Conversation)
        .options(selectinload(Conversation.messages))
        .where(Conversation.user_id == user.id)
        .order_by(Conversation.created_at.desc())
    )
    if conversation_id:
        query = query.where(Conversation.id == conversation_id)
    rows = db.scalars(query).all()
    if conversation_id and not rows:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return [_conversation_payload(row) for row in rows]
