"""The full answer flow with the OpenAI API mocked: retrieval, validation, caching, API routes."""
import json
import threading

from fastapi.testclient import TestClient

from app import config, generator, ingest, main, openai_client
from app.retriever import retrieval_queries
from tests.conftest import FAKE_KEY, run

Q = "How many days of paid time off do full-time employees get?"


def test_new_question_calls_api_then_repeat_uses_cache(api, store):
    text, done = run(Q)
    assert api.calls == 1 and done["api_calls"] == 1 and done["cached"] is None
    assert done["answer"] == text.strip() and done["sources"][0]["file"] == "pto.md"
    assert done["usage"] == {"input_tokens": 100, "output_tokens": 20}

    text2, again = run("how many days of paid time off do full-time employees get")
    assert api.calls == 1 and again["api_calls"] == 0          # no second API call
    assert again["cached"]["match"] == "exact" and again["answer"] == done["answer"] == text2
    assert again["sources"] == done["sources"]


def test_different_question_still_calls_api(api, store):
    run(Q)
    api.reply = "Passwords must be at least 14 characters long [1]."
    _, done = run("What is the minimum password length?")
    assert api.calls == 2 and done["cached"] is None


def test_force_refresh_skips_and_replaces_saved_answer(api, store):
    run(Q)
    api.reply = "Full-time employees get 25 days of paid time off per year [1] ."
    _, done = run(Q, force_refresh=True)
    assert api.calls == 2 and done["cached"] is None
    _, cached = run(Q)
    assert api.calls == 2 and cached["cached"] and store[2].stats()["saved_answers"] == 1


def test_refusal_is_shown_and_not_saved(api, store):
    api.reply = "I couldn't find this in the organization's documents."
    _, done = run("What is the capital of France?")
    assert done["answer"] == config.NO_ANSWER and done["fallback"] and done["sources"] == []
    run("What is the capital of France?")
    assert api.calls == 2 and store[2].stats()["saved_answers"] == 0


def test_unsupported_answer_is_blocked_and_not_saved(api, store):
    api.reply = "Full-time employees get 40 days of paid time off per year [1]."
    _, done = run(Q)
    assert done["answer"] == config.NO_ANSWER and not done["validation"]["passed"]
    assert store[2].stats()["saved_answers"] == 0


def test_empty_index_answers_without_api(api, tmp_path, monkeypatch):
    empty = ingest.get_collection(tmp_path / "empty")
    _, done = run(Q, collection=empty, cache=None)
    assert api.calls == 0 and done["answer"] == config.NO_ANSWER


def test_concurrent_identical_questions_call_api_once(api, store):
    api.delay = 0.3
    results = []
    threads = [threading.Thread(target=lambda: results.append(run(Q)[1])) for _ in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert api.calls == 1 and len(results) == 4
    assert sum(r["cached"] is not None for r in results) == 3


def test_follow_up_uses_previous_question_for_retrieval_and_cache_key(api, store):
    history = [{"role": "user", "content": "What is the minimum password length?"},
               {"role": "assistant", "content": "14 characters [1]."}]
    assert retrieval_queries("and the maximum?", history) == \
        ["and the maximum?", "What is the minimum password length? and the maximum?"]
    api.reply = "I couldn't find this in the organization's documents."
    run("and the maximum?", history)
    assert api.last_messages[1]["content"] == "What is the minimum password length?"


def test_history_is_capped():
    history = [{"role": "user" if i % 2 == 0 else "assistant", "content": f"m{i}"} for i in range(10)]
    messages = generator.build_messages("q", [], history)
    assert [m["content"] for m in messages[1:-1]] == ["m6", "m7", "m8", "m9"]


def test_ingest_is_incremental_and_invalidates_saved_answers(api, store):
    docs, collection, cache = store
    run(Q)
    assert cache.stats()["saved_answers"] == 1
    again = ingest.ingest(docs, collection, log=lambda *_: None, on_files_changed=cache.invalidate_files)
    assert again.processed == [] and sorted(again.skipped) == ["it.txt", "pto.md"]
    assert cache.stats()["saved_answers"] == 1

    (docs / "pto.md").write_text("Full-time employees get 30 days of paid time off per year.")
    (docs / "broken.pdf").write_bytes(b"not a pdf")
    third = ingest.ingest(docs, collection, log=lambda *_: None, on_files_changed=cache.invalidate_files)
    assert third.processed == ["pto.md"] and [n for n, _ in third.failed] == ["broken.pdf"]
    assert cache.stats()["saved_answers"] == 0                 # the old "25 days" answer is gone


def test_api_streams_tokens_then_sources(api, store):
    r = TestClient(main.app).post("/api/chat", json={"question": Q, "history": []})
    events = [json.loads(line) for line in r.text.splitlines() if line]
    assert events[0]["type"] == "token" and events[-1]["type"] == "sources"
    assert events[-1]["sources"][0]["file"] == "pto.md" and events[-1]["cached"] is None
    r = TestClient(main.app).post("/api/chat", json={"question": Q})
    assert json.loads(r.text.splitlines()[-1])["cached"]["match"] == "exact"


def test_api_error_is_reported_without_the_key(store, monkeypatch, with_key):
    def failing(messages, usage=None):
        raise openai_client.ApiError("OpenAI rejected the API key. Check OPENAI_API_KEY in .env.")
        yield  # pragma: no cover
    monkeypatch.setattr(openai_client, "chat_stream", failing)
    r = TestClient(main.app).post("/api/chat", json={"question": Q})
    last = json.loads(r.text.splitlines()[-1])
    assert last["type"] == "error" and "API key" in last["message"] and FAKE_KEY not in r.text


def test_safe_error_messages_never_contain_the_key(with_key):
    import httpx
    import openai
    request = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")
    response = httpx.Response(401, request=request, json={"error": {"message": f"bad key {FAKE_KEY}"}})
    message = openai_client._safe(openai.AuthenticationError(f"bad key {FAKE_KEY}", response=response, body=None))
    assert FAKE_KEY not in message and "key" in message.lower()


def test_health_never_returns_the_key(store, monkeypatch, with_key):
    monkeypatch.setattr(openai_client, "check_model", lambda: None)
    main._model_check.update(at=0.0, error=None)
    r = TestClient(main.app).get("/api/health")
    body = r.json()
    assert body["ok"] and body["api_key_set"] and body["chunks"] == 2
    assert FAKE_KEY not in r.text and "sk-" not in r.text


def test_health_without_key(store, monkeypatch):
    monkeypatch.setattr(openai_client, "api_key", lambda: None)
    body = TestClient(main.app).get("/api/health").json()
    assert not body["ok"] and not body["api_key_set"] and "OPENAI_API_KEY" in body["error"]
