"""Validation gate: decide whether a generated answer may be shown.

Checks, in order:
1. Citation numbers that match no retrieved chunk are removed (reported, not fatal).
2. A model that says the documents do not answer the question becomes the fallback.
3. Every other answer must cite at least one retrieved chunk.
4. Every number in the answer must appear in the cited chunks.
5. Every sentence must share enough key words with the cited chunks.
Failing 3-5 replaces the answer with the fallback; the reasons are returned as issues.
"""
import re
from dataclasses import dataclass, field

from app import config
from app.retriever import Chunk

_CITATION = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")
_REFUSAL = re.compile(r"couldn.?t find|could not find|can.?t find|cannot find|no information|"
                      r"(?:do|does)(?:n.?t| not) (?:contain|mention|include|specify|provide|say|state)|"
                      r"not (?:mentioned|covered|specified|stated|provided) in", re.I)
_TOKEN = re.compile(r"[a-z0-9]+(?:[.@'-][a-z0-9]+)*")
_NUMBER = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?")
STOPWORDS = set("""a about above after again against all also am an and any are as at be because been
before being below between both but by can could did do does doing down during each few for from
further had has have having he her here hers him his how i if in into is it its itself just me more
most my no nor not of off on once only or other our ours out over own same she should so some such
than that the their theirs them then there these they this those through to too under until up
very was we were what when where which while who whom why will with would you your yours yes may
must per please need needs according document documents organization organization's policy
policies context block blocks states stated says mentions mentioned provided information based
also however therefore""".split())


@dataclass
class Validation:
    passed: bool
    fallback: bool
    answer: str
    cited: list[int] = field(default_factory=list)
    issues: list[str] = field(default_factory=list)


def check_citations(answer: str, n_chunks: int) -> tuple[str, list[int], list[int]]:
    """Remove citation numbers outside 1..n_chunks. Returns (answer, cited, removed)."""
    cited: set[int] = set()
    removed: set[int] = set()

    def fix(match: re.Match) -> str:
        numbers = [int(x) for x in re.split(r"\s*,\s*", match.group(1))]
        valid = [v for v in numbers if 1 <= v <= n_chunks]
        removed.update(v for v in numbers if v not in valid)
        cited.update(valid)
        return "[" + ", ".join(str(v) for v in valid) + "]" if valid else ""

    cleaned = _CITATION.sub(fix, answer)
    cleaned = re.sub(r"[ \t]+([.,;:!?])", r"\1", cleaned)   # "text [9]." -> "text."
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned).strip()
    return cleaned, sorted(cited), sorted(removed)


def _stem(word: str) -> str:
    word = word.removesuffix("'s")
    return word[:5] if len(word) > 5 else word           # crude, but tolerant of rephrasing


def key_words(text: str) -> set[str]:
    return {_stem(w) for w in _TOKEN.findall(text.lower()) if w not in STOPWORDS and not w.isdigit()}


def numbers(text: str) -> set[str]:
    return {n.replace(",", "").rstrip(".") for n in _NUMBER.findall(text)}


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [p.strip(" -*•\t") for p in parts if p.strip(" -*•\t")]


def is_refusal(text: str) -> bool:
    return config.NO_ANSWER in text or bool(_REFUSAL.search(text))


def validate(raw_answer: str, chunks: list[Chunk]) -> Validation:
    answer, cited, removed = check_citations(raw_answer.strip(), len(chunks))
    issues = [f"removed citation(s) to non-retrieved passages: {removed}"] if removed else []

    if not answer:
        return Validation(False, True, config.NO_ANSWER, [], issues + ["empty answer"])
    if not cited and is_refusal(answer):
        return Validation(True, True, config.NO_ANSWER, [], issues)   # model said "not found"
    if not cited:
        return Validation(False, True, config.NO_ANSWER, [], issues + ["answer has no citation"])

    source = " ".join(chunks[n - 1].text for n in cited)
    source_words, source_numbers = key_words(source), numbers(source)
    body = _CITATION.sub(" ", answer)
    fatal = []
    for number in sorted(numbers(body) - source_numbers):
        fatal.append(f"number '{number}' does not appear in the cited passages")
    for sentence in _sentences(body):
        words = key_words(sentence)
        if len(words) < 3 or is_refusal(sentence):
            continue
        support = len(words & source_words) / len(words)
        if support < config.MIN_SENTENCE_SUPPORT:
            fatal.append(f"sentence not supported by cited passages ({support:.0%} key words found): "
                         f"\"{sentence[:120]}\"")
    if fatal:
        return Validation(False, True, config.NO_ANSWER, [], issues + fatal)
    return Validation(True, False, answer, cited, issues)
