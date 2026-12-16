import hashlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import config, embedder, generator, ingest, main, openai_client  # noqa: E402
from app.cache import AnswerCache  # noqa: E402

FAKE_KEY = "sk-test-SECRET-should-never-appear-0123456789"


def fake_vector(text: str) -> list[float]:
    """Deterministic stand-in for an embedding: texts sharing words share dimensions."""
    vec = [0.0] * 64
    for word in text.lower().split():
        vec[int(hashlib.md5(word.strip(".,?!").encode()).hexdigest(), 16) % 64] += 1.0
    return vec


@pytest.fixture(autouse=True)
def fake_embedder(monkeypatch):
    monkeypatch.setattr(embedder, "embed_documents", lambda texts: [fake_vector(t) for t in texts])
    monkeypatch.setattr(embedder, "embed_queries", lambda texts: [fake_vector(t) for t in texts])


class FakeApi:
    """Replaces openai_client.chat_stream; `reply` is what the 'model' says."""
    def __init__(self):
        self.calls = 0
        self.reply = "Full-time employees get 25 days of paid time off per year [1]."
        self.delay = 0.0
        self.last_messages = None

    def __call__(self, messages, usage=None):
        import time
        self.calls += 1
        self.last_messages = messages
        if usage is not None:
            usage.update(input_tokens=100, output_tokens=20)
        time.sleep(self.delay)
        words = self.reply.split(" ")
        for i, w in enumerate(words):
            yield w + (" " if i < len(words) - 1 else "")


@pytest.fixture
def api(monkeypatch):
    fake = FakeApi()
    monkeypatch.setattr(openai_client, "chat_stream", fake)
    return fake


@pytest.fixture
def store(tmp_path, monkeypatch):
    """Two small documents, ingested into a temporary Chroma; a temporary answer cache."""
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "pto.md").write_text("Full-time employees get 25 days of paid time off per year. "
                                 "Part-time employees get paid time off pro-rated to their hours.")
    (docs / "it.txt").write_text("Passwords must be at least 14 characters long.")
    collection = ingest.get_collection(tmp_path / "chroma")
    ingest.ingest(docs, collection, log=lambda *_: None)
    cache = AnswerCache(tmp_path / "answers.db", tmp_path / "chroma")
    monkeypatch.setattr(generator, "get_collection", lambda: collection)
    monkeypatch.setattr(generator, "get_cache", lambda: cache)
    monkeypatch.setattr(main, "get_collection", lambda: collection)
    monkeypatch.setattr(main, "get_cache", lambda: cache)
    return docs, collection, cache


@pytest.fixture
def with_key(monkeypatch):
    monkeypatch.setattr(openai_client, "api_key", lambda: FAKE_KEY)
    return FAKE_KEY


def run(question, history=None, **kw):
    """Collect the stream: (text streamed, done event)."""
    text, done = "", None
    for event in generator.answer_stream(question, history, **kw):
        if event["type"] == "token":
            text += event["text"]
        else:
            done = event
    return text, done


config.CACHE_ENABLED = True
