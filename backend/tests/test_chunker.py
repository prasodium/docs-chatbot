import re

from app.ingest import _tail, chunk_text

WORDS = ("alpha bravo charlie delta echo foxtrot golf hotel india juliet kilo lima mike "
         "november oscar papa quebec romeo sierra tango uniform victor whiskey xray yankee zulu").split()


def make_text(paragraphs: int, words_per_paragraph: int) -> str:
    out = []
    for p in range(paragraphs):
        out.append(" ".join(f"{WORDS[(p + i) % len(WORDS)]}{p}" for i in range(words_per_paragraph)))
    return "\n\n".join(out)


def test_short_text_is_one_chunk():
    assert chunk_text("Hello world.\n\nSecond paragraph.") == ["Hello world.\n\nSecond paragraph."]


def test_empty_text_has_no_chunks():
    assert chunk_text("") == [] and chunk_text("\n\n   \n") == []


def test_chunks_respect_size():
    chunks = chunk_text(make_text(30, 25), size=1000, overlap=150)
    assert len(chunks) > 1
    assert all(len(c) <= 1000 for c in chunks)


def test_never_splits_words():
    text = make_text(12, 60) + "\n\n" + " ".join(["longparagraph"] * 400)   # forces word splitting
    source_words = set(text.split())
    for chunk in chunk_text(text, size=1000, overlap=150):
        assert set(chunk.split()) <= source_words          # every token is a whole source word


def test_consecutive_chunks_overlap():
    chunks = chunk_text(make_text(20, 30), size=1000, overlap=150)
    for prev, nxt in zip(chunks, chunks[1:]):
        first_line = nxt.split("\n\n")[0]
        assert prev.endswith(first_line) and 0 < len(first_line) <= 150


def test_long_paragraph_is_split_with_overlap():
    paragraph = " ".join(f"word{i}" for i in range(600))       # ~5,000 chars, no blank lines
    chunks = chunk_text(paragraph, size=1000, overlap=150)
    assert len(chunks) >= 5
    assert all(len(c) <= 1000 for c in chunks)
    numbers = [int(n) for c in chunks for n in re.findall(r"word(\d+)", c)]
    assert set(numbers) == set(range(600))                      # nothing lost
    assert len(numbers) > 600                                   # some words repeated = overlap


def test_tail_starts_at_word_boundary():
    assert _tail("one two three four", 9) == "four"           # "ree four" -> drop "ree"
    assert _tail("one two", 50) == "one two"
