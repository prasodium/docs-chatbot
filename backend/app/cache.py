"""Shared answer cache: a new question goes to the API once; the same or an equivalent
question afterwards is answered from the saved answer without any API call.

Lookup (cheapest first):
1. exact match on the normalized question text (case, punctuation and spacing ignored);
2. otherwise the nearest saved question by embedding, if within CACHE_MAX_DISTANCE, and only
   if both safety checks pass:
   - word check: the questions may differ only in filler words (articles, "please",
     "tell me", "what's", ...). Any other differing word ("maximum" vs "minimum",
     "part-time" vs "full-time", "before" vs "after"), number or negation rejects the match;
3. for every candidate, the evidence check: the passages the saved answer cited must still be
   among the passages retrieved for the new question.
A false miss only costs one API call; a false hit would show a wrong answer, so every check
errs towards a miss.
"""
import json
import re
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

import chromadb
from chromadb.config import Settings

from app import config
from app.validator import _stem, numbers

NEGATIONS = {"not", "no", "never", "without", "cannot", "can't", "cant", "isn't", "aren't", "don't",
             "doesn't", "won't", "shouldn't", "mustn't", "neither", "nor", "except"}
# Words that never change what a question asks. Everything else must match exactly
# (after light stemming) for a similar question to reuse a saved answer.
FILLER = {_stem(w) for w in """a an the is are was were be am do does did i me my we our us you your
it it's its this that please pls kindly tell show give let know want like just quick hi hello hey
thanks thank what what's whats which can could would may per""".split()}
_WORD = re.compile(r"[a-z0-9]+(?:['.@-][a-z0-9]+)*")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS answers (
  id TEXT PRIMARY KEY, normalized TEXT NOT NULL, question TEXT NOT NULL, answer TEXT NOT NULL,
  sources TEXT NOT NULL, cited_chunk_ids TEXT NOT NULL, model TEXT NOT NULL,
  input_tokens INTEGER, output_tokens INTEGER,
  created_at REAL NOT NULL, hits INTEGER NOT NULL DEFAULT 0, last_hit_at REAL);
CREATE INDEX IF NOT EXISTS answers_normalized ON answers(normalized);
CREATE TABLE IF NOT EXISTS answer_files (answer_id TEXT NOT NULL, file TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS answer_files_file ON answer_files(file);
"""


def normalize(text: str) -> str:
    text = text.lower().replace("’", "'")
    text = re.sub(r"[^\w\s'@.-]", " ", text)              # drop punctuation, keep words intact
    text = re.sub(r"(?<!\w)[.'-]|[.'-](?!\w)", " ", text)  # stray dots/quotes at word edges
    return " ".join(text.split())


def content_words(text: str) -> set[str]:
    return {_stem(w) for w in _WORD.findall(text.lower().replace("’", "'"))} - FILLER


def _negations(text: str) -> set[str]:
    return {w for w in normalize(text).split() if w in NEGATIONS}


class AnswerCache:
    def __init__(self, db_path: Path | None = None, chroma_path: Path | None = None):
        db_path = Path(db_path or config.CACHE_DB)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(db_path), check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.executescript(_SCHEMA)
        self._db_lock = threading.Lock()
        client = chromadb.PersistentClient(path=str(chroma_path or config.CHROMA_DIR),
                                           settings=Settings(anonymized_telemetry=False))
        self._vectors = client.get_or_create_collection(config.CACHE_COLLECTION,
                                                        metadata={"hnsw:space": "cosine"},
                                                        embedding_function=None)
        self._flights: dict[str, threading.Lock] = {}
        self._flights_lock = threading.Lock()

    # --- lookup ------------------------------------------------------------------
    def lookup(self, question: str, vector: list[float], retrieved_ids: set[str]) -> dict | None:
        """The saved answer for this question, or None."""
        if not config.CACHE_ENABLED:
            return None
        self._purge_expired()
        norm = normalize(question)
        with self._db_lock:
            exact = self._db.execute("SELECT * FROM answers WHERE normalized = ? ORDER BY created_at DESC",
                                     (norm,)).fetchall()
        for row in exact:
            if self._evidence_ok(row, retrieved_ids):
                return self._hit(row, "exact")
        if self._vectors.count() == 0:
            return None
        near = self._vectors.query(query_embeddings=[vector], n_results=min(3, self._vectors.count()),
                                   include=["distances"])
        for answer_id, distance in zip(near["ids"][0], near["distances"][0]):
            if distance > config.CACHE_MAX_DISTANCE:
                break
            with self._db_lock:
                row = self._db.execute("SELECT * FROM answers WHERE id = ?", (answer_id,)).fetchone()
            if row is None or row["normalized"] == norm:
                continue
            if self._words_ok(question, row["question"]) and self._evidence_ok(row, retrieved_ids):
                return self._hit(row, "similar", distance)
        return None

    @staticmethod
    def _words_ok(new: str, saved: str) -> bool:
        if numbers(new) != numbers(saved) or _negations(new) != _negations(saved):
            return False
        return content_words(new) == content_words(saved)  # only filler words may differ

    @staticmethod
    def _evidence_ok(row, retrieved_ids: set[str]) -> bool:
        return set(json.loads(row["cited_chunk_ids"])) <= retrieved_ids

    def _hit(self, row, match: str, distance: float = 0.0) -> dict:
        with self._db_lock:
            self._db.execute("UPDATE answers SET hits = hits + 1, last_hit_at = ? WHERE id = ?",
                             (time.time(), row["id"]))
            self._db.commit()
        return {"id": row["id"], "answer": row["answer"], "sources": json.loads(row["sources"]),
                "question": row["question"], "created_at": row["created_at"], "match": match,
                "distance": distance}

    # --- store -------------------------------------------------------------------
    def store(self, question: str, vector: list[float], answer: str, sources: list[dict],
              cited_chunk_ids: list[str], files: list[str], usage: dict | None = None) -> str:
        """Save a validated answer. A previous answer to the same question is replaced."""
        norm = normalize(question)
        old = self._ids_where("SELECT id FROM answers WHERE normalized = ?", (norm,))
        self._delete(old)
        answer_id = uuid.uuid4().hex
        usage = usage or {}
        with self._db_lock:
            self._db.execute(
                "INSERT INTO answers (id, normalized, question, answer, sources, cited_chunk_ids, model,"
                " input_tokens, output_tokens, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (answer_id, norm, question, answer, json.dumps(sources), json.dumps(cited_chunk_ids),
                 config.OPENAI_MODEL, usage.get("input_tokens"), usage.get("output_tokens"), time.time()))
            self._db.executemany("INSERT INTO answer_files (answer_id, file) VALUES (?, ?)",
                                 [(answer_id, f) for f in sorted(set(files))])
            self._db.commit()
        self._vectors.add(ids=[answer_id], embeddings=[vector])
        return answer_id

    # --- invalidation ------------------------------------------------------------
    def invalidate_files(self, files: list[str]) -> int:
        """Drop saved answers that cite any of these files (changed or deleted documents)."""
        if not files:
            return 0
        marks = ",".join("?" * len(files))
        ids = self._ids_where(f"SELECT DISTINCT answer_id FROM answer_files WHERE file IN ({marks})", files)
        self._delete(ids)
        return len(ids)

    def clear(self) -> int:
        ids = self._ids_where("SELECT id FROM answers", ())
        self._delete(ids)
        return len(ids)

    def stats(self) -> dict:
        with self._db_lock:
            row = self._db.execute("SELECT COUNT(*) AS n, COALESCE(SUM(hits), 0) AS hits FROM answers").fetchone()
        return {"saved_answers": row["n"], "total_hits": row["hits"]}

    def _purge_expired(self) -> None:
        cutoff = time.time() - config.CACHE_TTL_DAYS * 86400
        self._delete(self._ids_where("SELECT id FROM answers WHERE created_at < ?", (cutoff,)))

    def _ids_where(self, sql: str, params) -> list[str]:
        with self._db_lock:
            return [r[0] for r in self._db.execute(sql, params).fetchall()]

    def _delete(self, ids: list[str]) -> None:
        if not ids:
            return
        marks = ",".join("?" * len(ids))
        with self._db_lock:
            self._db.execute(f"DELETE FROM answers WHERE id IN ({marks})", ids)
            self._db.execute(f"DELETE FROM answer_files WHERE answer_id IN ({marks})", ids)
            self._db.commit()
        self._vectors.delete(ids=ids)

    # --- one API call per new question, even under concurrent requests -----------
    @contextmanager
    def single_flight(self, question: str, timeout: float = 90.0):
        """While one request answers a new question, identical requests wait here and then
        find the saved answer instead of calling the API again."""
        norm = normalize(question)
        with self._flights_lock:
            lock = self._flights.setdefault(norm, threading.Lock())
        acquired = lock.acquire(timeout=timeout)
        try:
            yield
        finally:
            if acquired:
                lock.release()


_cache: AnswerCache | None = None
_cache_lock = threading.Lock()


def get_cache() -> AnswerCache:
    global _cache
    with _cache_lock:
        if _cache is None:
            _cache = AnswerCache()
        return _cache
