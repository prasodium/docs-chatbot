"""The answer cache on its own: exact and similar hits, and every guard against a false hit."""
import threading
import time

from app import config
from app.cache import AnswerCache, normalize

Q = "How many days of paid time off do full-time employees get?"
V = [1.0, 0.0, 0.0]


def make(tmp_path):
    cache = AnswerCache(tmp_path / "a.db", tmp_path / "chroma")
    cache.store(Q, V, "25 days [1].", [{"number": 1, "file": "pto.md"}], ["c1"], ["pto.md"],
                {"input_tokens": 100, "output_tokens": 10})
    return cache


def test_normalize_ignores_case_punctuation_spacing():
    assert normalize("  How many DAYS of PTO?? ") == normalize("how many days of pto") == "how many days of pto"
    assert normalize("full-time") != normalize("part-time")


def test_exact_hit(tmp_path):
    hit = make(tmp_path).lookup("how many days of paid time off do FULL-TIME employees get", [0, 1, 0], {"c1", "c2"})
    assert hit["match"] == "exact" and hit["answer"] == "25 days [1]."


def test_similar_hit_when_only_filler_words_differ(tmp_path):
    hit = make(tmp_path).lookup("How many days of paid time off do full-time employees get, please?",
                                [0.999, 0.04, 0.0], {"c1"})
    assert hit is not None and hit["match"] == "similar"


def test_far_vector_misses(tmp_path):
    assert make(tmp_path).lookup("Something else entirely?", [0.0, 1.0, 0.0], {"c1"}) is None


def test_meaningful_word_difference_misses(tmp_path):
    # vectors nearly identical, but "part-time" changes the question
    assert make(tmp_path).lookup("How many days of paid time off do part-time employees get?",
                                 [0.999, 0.04, 0.0], {"c1"}) is None


def test_word_absent_from_documents_still_misses(tmp_path):
    # found by scripts/validate.py: "maximum" is not in the documents but changes the question
    cache = make(tmp_path)
    cache.store("What is the minimum password length?", [0, 0, 1.0], "14 [1].", [], ["c1"], ["it.txt"])
    for q in ("What is the maximum password length?", "Change password before or after leaving?"):
        assert cache.lookup(q, [0, 0.04, 0.999], {"c1"}) is None


def test_filler_words_are_ignored():
    from app.cache import content_words
    assert content_words("Tell me the minimum password length, please.") == \
        content_words("What's the minimum password length?")
    assert content_words("How many days per week?") == content_words("How many days a week?")


def test_number_difference_misses(tmp_path):
    cache = make(tmp_path)
    cache.store("Is PTO 25 days?", [0, 0, 1.0], "Yes [1].", [], ["c1"], ["pto.md"])
    assert cache.lookup("Is PTO 30 days?", [0, 0.04, 0.999], {"c1"}) is None


def test_negation_difference_misses(tmp_path):
    cache = make(tmp_path)
    cache.store("Are contractors eligible?", [0, 0, 1.0], "No [1].", [], ["c1"], ["pto.md"])
    assert cache.lookup("Are contractors not eligible?", [0, 0.04, 0.999], {"c1"}) is None


def test_evidence_must_still_be_retrieved(tmp_path):
    assert make(tmp_path).lookup(Q, V, {"c9"}) is None


def test_store_replaces_same_question(tmp_path):
    cache = make(tmp_path)
    cache.store(Q.upper(), V, "26 days [1].", [], ["c1"], ["pto.md"])
    assert cache.stats()["saved_answers"] == 1
    assert cache.lookup(Q, V, {"c1"})["answer"] == "26 days [1]."


def test_invalidate_files(tmp_path):
    cache = make(tmp_path)
    assert cache.invalidate_files(["other.md"]) == 0
    assert cache.invalidate_files(["pto.md"]) == 1
    assert cache.lookup(Q, V, {"c1"}) is None and cache.stats()["saved_answers"] == 0


def test_expired_answers_are_dropped(tmp_path, monkeypatch):
    cache = make(tmp_path)
    future = time.time() + (config.CACHE_TTL_DAYS + 1) * 86400
    monkeypatch.setattr(time, "time", lambda: future)
    assert cache.lookup(Q, V, {"c1"}) is None


def test_hits_are_counted(tmp_path):
    cache = make(tmp_path)
    cache.lookup(Q, V, {"c1"})
    cache.lookup(Q, V, {"c1"})
    assert cache.stats()["total_hits"] == 2


def test_single_flight_serializes_same_question(tmp_path):
    cache = make(tmp_path)
    inside, overlap = [0], [False]

    def worker():
        with cache.single_flight("Same question?"):
            inside[0] += 1
            overlap[0] |= inside[0] > 1
            time.sleep(0.05)
            inside[0] -= 1
    threads = [threading.Thread(target=worker) for _ in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert not overlap[0]
