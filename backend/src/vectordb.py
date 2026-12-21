from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    FilterSelector,
    MatchAny,
    MatchValue,
    VectorParams,
)
from src.config import settings

client: QdrantClient | None = None


def _create_db_client() -> QdrantClient:
    return QdrantClient(path=settings.VECTOR_DIR)


def _get_db_client() -> QdrantClient:
    global client
    if client is None:
        client = _create_db_client()
    return client

def _require_db_client() -> QdrantClient:
    return _get_db_client()


def get_db_client():
    return _require_db_client()


def close_db_client():
    global client
    active_client = _require_db_client()
    active_client.close()
    client = None

def delete_collection(collection_name: str):
    active_client = _require_db_client()
    active_client.delete_collection(collection_name=collection_name)
    return active_client

def create_collection(collection_name: str, vector_size: int, distance: Distance = Distance.COSINE):
    active_client = _require_db_client()
    active_client.recreate_collection(
        collection_name=collection_name,
        vectors_config=VectorParams(size=vector_size, distance=distance)
    )
    return active_client


def collection_exists(collection_name: str) -> bool:
    active_client = _require_db_client()
    return active_client.collection_exists(collection_name=collection_name)


def save_points(collection_name: str, points: list, batch_size: int = 50):
    active_client = _require_db_client()
    for i in range(0, len(points), batch_size):
        batch = points[i:i + batch_size]
        active_client.upsert(
            collection_name=collection_name,
            points=batch
        )
    return active_client


def delete_points_by_document_ids(collection_name: str, document_ids: list[str]):
    """Delete existing points for selected knowledge sources without touching others."""
    if not document_ids or not collection_exists(collection_name):
        return

    active_client = _require_db_client()
    active_client.delete(
        collection_name=collection_name,
        points_selector=FilterSelector(
            filter=Filter(
                must=[
                    FieldCondition(
                        key="document_id",
                        match=MatchAny(any=document_ids),
                    )
                ]
            )
        ),
    )

def search_points(collection_name: str, query_vector: list, limit: int = 3):
    active_client = _require_db_client()

    if hasattr(active_client, "search"):
        return active_client.search(
            collection_name=collection_name,
            query_vector=query_vector,
            limit=limit,
            with_payload=True,
            with_vectors=True,
        )

    response = active_client.query_points(
        collection_name=collection_name,
        query=query_vector,
        limit=limit,
        with_payload=True,
        with_vectors=True,
    )
    return list(response.points)


def getlist(
    collection_name: str,
    page_number: int = 1,
    limit: int = 20,
    document_id: str | None = None,
):
    """Get a paginated list of points, optionally filtered by payload document ID."""
    active_client = _require_db_client()

    page_number = max(1, int(page_number))
    limit = max(1, int(limit))
    scroll_filter = (
        Filter(
            must=[
                FieldCondition(
                    key="document_id",
                    match=MatchValue(value=document_id),
                )
            ]
        )
        if document_id is not None
        else None
    )

    offset = None
    for _ in range(page_number - 1):
        points, next_offset = active_client.scroll(
            collection_name=collection_name,
            scroll_filter=scroll_filter,
            limit=limit,
            with_payload=True,
            with_vectors=False,
            offset=offset,
        )
        if next_offset is None:
            break
        offset = next_offset

    points, next_offset = active_client.scroll(
        collection_name=collection_name,
        scroll_filter=scroll_filter,
        limit=limit,
        with_payload=True,
        with_vectors=False,
        offset=offset,
    )

    total = active_client.count(
        collection_name=collection_name,
        count_filter=scroll_filter,
    ).count
    return {
        "points": points,
        "total": total,
        "page_number": page_number,
        "limit": limit,
        "next_offset": next_offset,
    }


def scrolled_search(collection_name: str, document_id: str, limit: int = 100, with_payload: bool = True, with_vectors: bool = True, offset: str | None = None):
    active_client = _require_db_client()
    scroll_results, scroll_id = active_client.scroll(
        collection_name=collection_name,
        scroll_filter=Filter(
            must=[
                FieldCondition(
                    key="metadata.document_id",
                    match=MatchValue(value=document_id)
                ),
                FieldCondition(
                    key="metadata.chunk_type",
                    match=MatchAny(any=["clause", "article_provision"])
                )
            ]
        ),
        limit=limit,
        with_payload=with_payload,
        with_vectors=with_vectors,
        offset=offset
    )
    return scroll_results, scroll_id