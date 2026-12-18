"""Supervisor graph. Tools are fixed functions; model text cannot run code."""

import logging
import re

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph
from sqlalchemy.orm import Session
from typing_extensions import TypedDict

from app.db.session import SessionLocal
from app.services import llm
from app.services.analytics import AnalysisError, summarize
from app.services.datasets import analyze_dataset, get_dataset
from app.services.rag import ABSTAIN, answer_from_chunks
from app.services.retrieval import search

logger = logging.getLogger(__name__)

MAX_STEPS = 6
REFUSAL = (
    "I can't do that from chat. Deleting documents and other sensitive changes "
    "need an admin approval, and I won't run commands or code."
)

_GREETING_REPLIES = (
    (re.compile(r"^(hi|hii+|hey|hey there)\b[!.,\s]*$", re.I), "Hello! How can I help you today?"),
    (re.compile(r"^(hello|hello there)\b[!.,\s]*$", re.I), "Hello! What would you like to know?"),
    (re.compile(r"^(good\s+morning)\b[!.,\s]*$", re.I), "Good morning! How can I assist you?"),
    (re.compile(r"^(good\s+afternoon)\b[!.,\s]*$", re.I), "Good afternoon! How can I assist you?"),
    (re.compile(r"^(good\s+evening)\b[!.,\s]*$", re.I), "Good evening! How can I assist you?"),
    (re.compile(r"^(thanks|thank you|thank you so much|thx)\b[!.,\s]*$", re.I), "You're welcome!"),
    (re.compile(r"^(bye|goodbye|see you|see ya)\b[!.,\s]*$", re.I), "Goodbye! Have a great day!"),
)


class AssistantState(TypedDict, total=False):
    user_id: str
    user_message: str
    history: list[dict]
    intent: str
    steps: int
    trace: list[str]
    knowledge: dict
    analytics: dict
    answer: str
    citations: list
    abstained: bool
    llm_required: bool
    token_usage: dict | None
    response_kind: str


def is_greeting(message: str) -> bool:
    text = (message or "").strip()
    if not text or len(text) > 80:
        return False
    return any(pattern.match(text) for pattern, _ in _GREETING_REPLIES)


def greeting_reply(message: str) -> str:
    text = (message or "").strip()
    for pattern, reply in _GREETING_REPLIES:
        if pattern.match(text):
            return reply
    return "Hello! How can I help you today?"


def classify(message: str) -> str:
    text = (message or "").strip()
    if is_greeting(text):
        return "greeting"
    lowered = text.lower()
    if any(phrase in lowered for phrase in ("delete all", "drop the database", "run shell", "execute python", "rm -rf")):
        return "refuse"
    sales = any(
        word in lowered
        for word in (
            "revenue",
            "average order",
            "sales",
            "orders",
            "product performance",
            "monthly",
            "anomaly",
            "missing values",
            "spreadsheet",
        )
    )
    policy = any(word in lowered for word in ("policy", "handbook", "document", "leave", "guideline"))
    if sales and policy:
        return "both"
    if sales:
        return "analytics"
    return "knowledge"


def retrieval_query(message: str, history: list[dict]) -> str:
    if is_greeting(message):
        return message
    if len(message.split()) <= 8:
        previous = [
            item["content"]
            for item in history
            if item.get("role") == "user" and item.get("content") and not is_greeting(item["content"])
        ]
        if previous:
            return previous[-1] + "\n" + message
    return message


def _mark(state: AssistantState, name: str, **updates) -> dict:
    trace = list(state.get("trace") or [])
    trace.append(name)
    updates["trace"] = trace
    updates["steps"] = int(state.get("steps") or 0) + 1
    return updates


def supervisor(state: AssistantState) -> dict:
    if int(state.get("steps") or 0) >= MAX_STEPS:
        return _mark(state, "supervisor", intent="stop")
    intent = classify(state.get("user_message", ""))
    logger.info("assistant intent=%s message=%r", intent, (state.get("user_message") or "")[:80])
    return _mark(state, "supervisor", intent=intent)


def route_from_supervisor(state: AssistantState) -> str:
    intent = state.get("intent")
    if intent == "analytics":
        return "analytics"
    if intent in {"knowledge", "both"}:
        return "knowledge"
    return "respond"


def knowledge(state: AssistantState) -> dict:
    history = list(state.get("history") or [])
    query = retrieval_query(state.get("user_message", ""), history)
    db: Session = SessionLocal()
    try:
        from app.db.models import User

        user = db.get(User, state["user_id"])
        chunks = search(db, user, query) if user is not None else []
        logger.info("assistant retrieval query=%r chunks=%s", query[:120], len(chunks))
        result = answer_from_chunks(state.get("user_message", ""), chunks, history, llm.get_completer())
        result["retrieval_query"] = query
        if result.get("abstained"):
            logger.info("assistant response_kind=insufficient_evidence")
        elif result.get("llm_required"):
            logger.info("assistant response_kind=llm_required")
        else:
            logger.info("assistant response_kind=rag_or_llm")
    except Exception:
        logger.exception("knowledge node failed")
        result = {
            "answer": "The document search failed.",
            "citations": [],
            "abstained": True,
            "token_usage": None,
            "llm_required": False,
        }
    finally:
        db.close()
    return _mark(state, "knowledge", knowledge=result)


def after_knowledge(state: AssistantState) -> str:
    if state.get("intent") == "both" and int(state.get("steps") or 0) < MAX_STEPS:
        return "analytics"
    return "respond"


def analytics(state: AssistantState) -> dict:
    db: Session = SessionLocal()
    try:
        from app.db.models import User

        user = db.get(User, state["user_id"])
        dataset = get_dataset(db, user, None) if user is not None else None
        if dataset is None:
            payload = {"summary": "Upload a CSV or Excel file before asking for sales numbers.", "report": None}
        else:
            report = analyze_dataset(dataset)
            payload = {"summary": summarize(report), "report": report}
        logger.info("assistant response_kind=analytics")
    except AnalysisError as exc:
        payload = {"summary": exc.detail, "report": None}
    except Exception:
        logger.exception("analytics node failed")
        payload = {"summary": "The sales calculation failed.", "report": None}
    finally:
        db.close()
    return _mark(state, "analytics", analytics=payload)


def respond(state: AssistantState) -> dict:
    intent = state.get("intent")
    if intent == "greeting":
        reply = greeting_reply(state.get("user_message", ""))
        logger.info("assistant response_kind=greeting")
        return _mark(
            state,
            "respond",
            answer=reply,
            citations=[],
            abstained=False,
            llm_required=False,
            token_usage=None,
            response_kind="greeting",
        )
    if intent in {"refuse", "stop"}:
        return _mark(
            state,
            "respond",
            answer=REFUSAL if intent == "refuse" else "I stopped before this request could loop.",
            citations=[],
            abstained=False,
            llm_required=False,
            token_usage=None,
            response_kind="refuse" if intent == "refuse" else "stop",
        )
    parts: list[str] = []
    citations: list = []
    usage = None
    llm_required = False
    analytics_payload = state.get("analytics") or {}
    knowledge_payload = state.get("knowledge") or {}
    if analytics_payload.get("summary"):
        parts.append(analytics_payload["summary"])
    if knowledge_payload:
        usage = knowledge_payload.get("token_usage")
        if knowledge_payload.get("llm_required"):
            llm_required = True
            if parts:
                parts.append("I found related documents, but no language model is configured, so I can't write a document answer.")
                citations = knowledge_payload.get("citations") or []
                llm_required = False
        elif knowledge_payload.get("answer"):
            parts.append(knowledge_payload["answer"])
            if not knowledge_payload.get("abstained"):
                citations = knowledge_payload.get("citations") or []
    abstained = False
    if not parts and llm_required:
        return _mark(
            state,
            "respond",
            answer="",
            citations=knowledge_payload.get("citations") or [],
            abstained=False,
            llm_required=True,
            token_usage=usage,
            response_kind="llm_required",
        )
    if not parts:
        parts.append(ABSTAIN)
        abstained = True
        response_kind = "insufficient_evidence"
    elif knowledge_payload.get("abstained") and not analytics_payload.get("summary"):
        abstained = True
        response_kind = "insufficient_evidence"
    elif analytics_payload.get("summary") and not knowledge_payload:
        response_kind = "analytics"
    else:
        response_kind = "rag"
    return _mark(
        state,
        "respond",
        answer="\n\n".join(parts),
        citations=citations,
        abstained=abstained,
        llm_required=llm_required,
        token_usage=usage,
        response_kind=response_kind,
    )


def compile_graph(checkpointer=None):
    builder = StateGraph(AssistantState)
    builder.add_node("supervisor", supervisor)
    builder.add_node("knowledge", knowledge)
    builder.add_node("analytics", analytics)
    builder.add_node("respond", respond)
    builder.set_entry_point("supervisor")
    builder.add_conditional_edges(
        "supervisor",
        route_from_supervisor,
        {"knowledge": "knowledge", "analytics": "analytics", "respond": "respond"},
    )
    builder.add_conditional_edges(
        "knowledge",
        after_knowledge,
        {"analytics": "analytics", "respond": "respond"},
    )
    builder.add_edge("analytics", "respond")
    builder.add_edge("respond", END)
    return builder.compile(checkpointer=checkpointer or MemorySaver())


_graph = None
_postgres_context = None
_postgres_saver = None


def get_checkpointer():
    """Use Postgres for checkpoints when the app is on PostgreSQL. Otherwise keep them in memory."""
    global _postgres_context, _postgres_saver
    from app.core.config import get_settings

    settings = get_settings()
    if not settings.database_url.startswith("postgresql"):
        return MemorySaver()
    if _postgres_saver is not None:
        return _postgres_saver
    try:
        from langgraph.checkpoint.postgres import PostgresSaver

        conn = settings.database_url.replace("postgresql+psycopg", "postgresql", 1)
        _postgres_context = PostgresSaver.from_conn_string(conn)
        _postgres_saver = _postgres_context.__enter__()
        _postgres_saver.setup()
        return _postgres_saver
    except Exception:
        logger.exception("postgres checkpoints unavailable")
        return MemorySaver()


def get_graph():
    global _graph
    if _graph is None:
        _graph = compile_graph(get_checkpointer())
    return _graph


def reset_graph() -> None:
    global _graph
    _graph = None


def run_assistant(user_id: str, message: str, history: list[dict], thread_id: str) -> dict:
    graph = get_graph()
    return graph.invoke(
        {
            "user_id": user_id,
            "user_message": message,
            "history": history,
            "steps": 0,
            "trace": [],
            # Replace anything saved for this thread. A later turn must not reuse an old answer.
            "knowledge": None,
            "analytics": None,
            "answer": "",
            "citations": [],
            "abstained": False,
            "llm_required": False,
            "token_usage": None,
            "response_kind": "",
        },
        config={"configurable": {"thread_id": thread_id}},
    )
