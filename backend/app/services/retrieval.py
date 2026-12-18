"""Keyword search, dense search, and reciprocal rank fusion.

RRF score for a chunk is the sum of 1 / (k + rank) across each list it appears in.
Ranks start at 1. k is 60 unless the settings change it.
"""

import logging
import re

from rank_bm25 import BM25Okapi
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.db.models import Chunk, User
from app.services.access import can_read_document
from app.services.embeddings import get_embedder
from app.services.vectorstore import search_vectors

logger = logging.getLogger(__name__)

_STOPWORDS = {
    "the",
    "a",
    "an",
    "is",
    "of",
    "to",
    "and",
    "or",
    "for",
    "in",
    "on",
    "it",
    "how",
    "what",
    "when",
    "where",
    "who",
    "does",
    "do",
    "can",
    "i",
    "we",
    "our",
    "about",
    "that",
    "this",
    "are",
    "be",
}


def tokenize(text: str) -> list[str]:
    return [token for token in re.findall(r"[a-z0-9]+", text.lower()) if token not in _STOPWORDS]


def reciprocal_rank_fusion(ranked_lists: list[list[str]], k: int = 60) -> list[str]:
    scores: dict[str, float] = {}
    for ranking in ranked_lists:
        for rank, item_id in enumerate(ranking, start=1):
            scores[item_id] = scores.get(item_id, 0.0) + 1.0 / (k + rank)
    return sorted(scores, key=lambda item_id: (-scores[item_id], item_id))


def visible_chunks(db: Session, user: User) -> list[Chunk]:
    from app.db.models import Document

    rows = db.scalars(
        select(Chunk).options(
            selectinload(Chunk.document).selectinload(Document.grants),
        )
    ).all()
    return [chunk for chunk in rows if can_read_document(user, chunk.document)]


def keyword_rank(query: str, chunks: list[Chunk], limit: int) -> list[str]:
    tokens = tokenize(query)
    corpus = []
    kept: list[Chunk] = []
    for chunk in chunks:
        chunk_tokens = tokenize(chunk.text)
        if not chunk_tokens:
            continue
        corpus.append(chunk_tokens)
        kept.append(chunk)
    if not tokens or not corpus:
        return []
    # BM25 idf is negative when a term appears in every chunk, which is common
    # for a small library. Overlap decides if a chunk is a hit; BM25 only ranks it.
    scores = BM25Okapi(corpus).get_scores(tokens)
    query_tokens = set(tokens)
    ranked = sorted(
        (
            (float(score), chunk.id)
            for score, chunk, chunk_tokens in zip(scores, kept, corpus)
            if query_tokens.intersection(chunk_tokens)
        ),
        key=lambda item: (-item[0], item[1]),
    )
    return [chunk_id for _, chunk_id in ranked[:limit]]


def dense_rank(query: str, allowed_ids: set[str], limit: int) -> list[tuple[str, float]]:
    embedder = get_embedder()
    vector = embedder.embed([query])[0]
    hits = search_vectors(vector, limit)
    return [(chunk_id, score) for chunk_id, score in hits if chunk_id in allowed_ids]


def rerank(query: str, chunks: list[Chunk], score_fn=None) -> tuple[list[Chunk], bool]:
    settings = get_settings()
    if score_fn is None:
        if not settings.rerank_enabled:
            return chunks, False
        score_fn = _cross_encoder_scores
    scores = score_fn(query, [chunk.text for chunk in chunks])
    if not scores:
        return chunks, False
    ordered = [chunk for _, chunk in sorted(zip(scores, chunks), key=lambda pair: pair[0], reverse=True)]
    return ordered, True


_cross_encoder = None
_cross_encoder_failed = False


def _cross_encoder_scores(query: str, texts: list[str]) -> list[float] | None:
    global _cross_encoder, _cross_encoder_failed
    if _cross_encoder_failed:
        return None
    try:
        if _cross_encoder is None:
            from sentence_transformers import CrossEncoder

            _cross_encoder = CrossEncoder(get_settings().rerank_model)
        raw = _cross_encoder.predict([(query, text) for text in texts])
        return [float(score) for score in raw]
    except Exception:
        logger.exception("cross encoder unavailable")
        _cross_encoder_failed = True
        return None


def reset_reranker() -> None:
    global _cross_encoder, _cross_encoder_failed
    _cross_encoder = None
    _cross_encoder_failed = False


def search(db: Session, user: User, query: str, limit: int | None = None) -> list[Chunk]:
    settings = get_settings()
    limit = limit or settings.retrieval_limit
    chunks = visible_chunks(db, user)
    if not chunks:
        return []
    by_id = {chunk.id: chunk for chunk in chunks}
    allowed = set(by_id)
    keyword_ids = keyword_rank(query, chunks, settings.retrieval_candidates)
    dense_hits: list[tuple[str, float]] = []
    try:
        dense_hits = dense_rank(query, allowed, settings.retrieval_candidates)
    except Exception:
        logger.exception("dense search failed")
    strong = [chunk_id for chunk_id, score in dense_hits if score >= settings.strong_dense_score]
    supporting = [chunk_id for chunk_id, score in dense_hits if score >= settings.min_dense_score]
    dense_ids = supporting if keyword_ids else strong
    fused = reciprocal_rank_fusion([keyword_ids, dense_ids], settings.rrf_k)
    candidates = [by_id[chunk_id] for chunk_id in fused if chunk_id in by_id]
    ordered, _ = rerank(query, candidates[: settings.retrieval_candidates])
    return ordered[:limit]
