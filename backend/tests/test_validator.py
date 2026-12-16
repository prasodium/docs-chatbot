from app import config
from app.generator import make_sources
from app.retriever import Chunk
from app.validator import check_citations, validate


def chunk(text, i=1):
    return Chunk(id=f"c{i}", text=text, file=f"doc{i}.md", page=None, chunk_index=0,
                 file_hash="h", distance=0.1)


PTO = chunk("Full-time employees get 25 days of paid time off per year.", 1)
PWD = chunk("Passwords must be at least 14 characters long.", 2)


def test_valid_citations_kept():
    answer, cited, removed = check_citations("PTO is 25 days [1]. Passwords need 14 characters [2].", 3)
    assert answer == "PTO is 25 days [1]. Passwords need 14 characters [2]."
    assert cited == [1, 2] and removed == []


def test_invalid_citations_removed():
    answer, cited, removed = check_citations("PTO is 25 days [1][7]. Holidays are 10 [9].", 3)
    assert answer == "PTO is 25 days [1]. Holidays are 10."
    assert cited == [1] and removed == [7, 9]


def test_grouped_citations_filtered():
    answer, cited, _ = check_citations("Both apply [1, 4, 2].", 2)
    assert answer == "Both apply [1, 2]." and cited == [1, 2]


def test_supported_answer_passes():
    v = validate("Full-time employees get 25 days of paid time off per year [1].", [PTO, PWD])
    assert v.passed and not v.fallback and v.cited == [1]


def test_refusal_becomes_fallback_and_passes():
    v = validate("I couldn't find this in the organization's documents.", [PTO])
    assert v.passed and v.fallback and v.answer == config.NO_ANSWER


def test_answer_without_citation_is_blocked():
    v = validate("Full-time employees get 25 days of paid time off.", [PTO])
    assert not v.passed and v.answer == config.NO_ANSWER and "no citation" in v.issues[0]


def test_number_not_in_cited_chunk_is_blocked():
    v = validate("Full-time employees get 30 days of paid time off per year [1].", [PTO])
    assert not v.passed and any("'30'" in i for i in v.issues)


def test_number_from_wrong_chunk_is_blocked():
    v = validate("Full-time employees get 25 days of paid time off per year [2].", [PTO, PWD])
    assert not v.passed


def test_unsupported_sentence_is_blocked():
    v = validate("Employees get 25 days off [1]. Unused vacation converts into stock options "
                 "after bonuses are approved by managers [1].", [PTO])
    assert not v.passed and any("not supported" in i for i in v.issues)


def test_sources_only_for_cited_chunks():
    chunks = [chunk("text of chunk " * 40, i) for i in range(1, 5)]
    sources = make_sources(chunks, [2, 4])
    assert [s["number"] for s in sources] == [2, 4] and sources[0]["file"] == "doc2.md"
    assert len(sources[0]["snippet"]) <= config.SNIPPET_CHARS + 2 and sources[0]["snippet"].endswith("…")
