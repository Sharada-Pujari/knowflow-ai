"""Qdrant collection for chunk vectors. SQL remains the source of the text."""

import logging

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from app.core.config import get_settings

logger = logging.getLogger(__name__)
_client: QdrantClient | None = None


def get_qdrant() -> QdrantClient:
    global _client
    if _client is None:
        settings = get_settings()
        if settings.qdrant_mode == "memory":
            _client = QdrantClient(":memory:")
        elif settings.qdrant_url:
            _client = QdrantClient(url=settings.qdrant_url)
        else:
            _client = QdrantClient(path=settings.qdrant_path)
    return _client


def reset_qdrant() -> None:
    global _client
    if _client is not None:
        try:
            _client.close()
        except Exception:
            logger.debug("qdrant client close failed", exc_info=True)
    _client = None


def ensure_collection(dim: int) -> None:
    settings = get_settings()
    client = get_qdrant()
    name = settings.qdrant_collection
    exists = False
    try:
        exists = client.collection_exists(name)
    except Exception:
        try:
            client.get_collection(name)
            exists = True
        except Exception:
            exists = False
    if exists:
        info = client.get_collection(name)
        vectors = info.config.params.vectors
        size = vectors.size if hasattr(vectors, "size") else None
        if size == dim:
            return
        client.delete_collection(name)
    client.create_collection(
        collection_name=name,
        vectors_config=VectorParams(size=dim, distance=Distance.COSINE),
    )


def upsert_chunks(points: list[PointStruct]) -> None:
    if not points:
        return
    settings = get_settings()
    get_qdrant().upsert(collection_name=settings.qdrant_collection, points=points)


def delete_points(point_ids: list[str]) -> None:
    if not point_ids:
        return
    from qdrant_client.models import PointIdsList

    settings = get_settings()
    get_qdrant().delete(
        collection_name=settings.qdrant_collection,
        points_selector=PointIdsList(points=point_ids),
    )


def search_vectors(vector: list[float], limit: int) -> list[tuple[str, float]]:
    settings = get_settings()
    client = get_qdrant()
    if hasattr(client, "query_points"):
        result = client.query_points(
            collection_name=settings.qdrant_collection,
            query=vector,
            limit=limit,
        )
        points = result.points
    else:
        points = client.search(
            collection_name=settings.qdrant_collection,
            query_vector=vector,
            limit=limit,
        )
    found: list[tuple[str, float]] = []
    for point in points:
        found.append((str(point.id), float(point.score)))
    return found
