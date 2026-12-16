"""Find the chunks most relevant to a question. There is no distance cut-off: the model
decides whether the chunks answer the question, and the validation gate checks it."""
from dataclasses import dataclass

from app import config, embedder
from app.ingest import get_collection


@dataclass
class Chunk:
    id: str
    text: str
    file: str
    page: int | None
    chunk_index: int
    file_hash: str
    distance: float


def previous_user_question(history: list[dict]) -> str | None:
    for message in reversed(history or []):
        if message.get("role") == "user" and message.get("content", "").strip():
            return message["content"].strip()
    return None


def retrieval_queries(question: str, history: list[dict]) -> list[str]:
    """The question alone, plus the question joined with the previous user question, so a
    short follow-up ("and for contractors?") still finds the right chunks. Searching both
    keeps a change of topic from being dragged back to the old one."""
    queries = [question]
    previous = previous_user_question(history)
    if previous:
        queries.append(f"{previous} {question}")
    return queries


def retrieve(question: str, history: list[dict] | None = None, collection=None,
             top_k: int = config.TOP_K, query_vectors: list[list[float]] | None = None) -> list[Chunk]:
    """The top_k closest chunks, closest first. Empty only when nothing is indexed."""
    collection = collection if collection is not None else get_collection()
    count = collection.count()
    if count == 0:
        return []
    queries = retrieval_queries(question, history or [])
    vectors = query_vectors or embedder.embed_queries(queries)
    result = collection.query(query_embeddings=vectors, n_results=min(top_k, count),
                              include=["documents", "metadatas", "distances"])
    best: dict[str, Chunk] = {}                            # chunk id -> closest match
    for ids, docs, metas, dists in zip(result["ids"], result["documents"],
                                       result["metadatas"], result["distances"]):
        for chunk_id, doc, meta, dist in zip(ids, docs, metas, dists):
            if chunk_id not in best or dist < best[chunk_id].distance:
                best[chunk_id] = Chunk(id=chunk_id, text=doc, file=meta["file"], page=meta.get("page"),
                                       chunk_index=meta["chunk_index"], file_hash=meta["file_hash"],
                                       distance=dist)
    return sorted(best.values(), key=lambda c: c.distance)[:top_k]
