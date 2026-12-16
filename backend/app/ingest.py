"""Load documents, chunk them, embed them and store them in Chroma.

Ingestion is incremental: each file's SHA-256 is stored with its chunks, so unchanged files
are skipped, changed files are re-embedded and chunks of deleted files are removed.
"""
import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path

import chromadb
from chromadb.config import Settings

from app import config, embedder


# --- Chroma ------------------------------------------------------------------------

def get_collection(path: Path | None = None):
    """The persistent collection, created on first use. Cosine distance, no built-in
    embedding function: we always pass our own vectors."""
    client = chromadb.PersistentClient(path=str(path or config.CHROMA_DIR),
                                       settings=Settings(anonymized_telemetry=False))
    return client.get_or_create_collection(name=config.COLLECTION_NAME,
                                           metadata={"hnsw:space": "cosine"},
                                           embedding_function=None)


# --- Loading -----------------------------------------------------------------------

def load_file(path: Path) -> list[tuple[int | None, str]]:
    """Return [(page, text)]. page is 1-based for PDFs and None for other formats."""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        from pypdf import PdfReader
        reader = PdfReader(str(path))
        return [(i + 1, page.extract_text() or "") for i, page in enumerate(reader.pages)]
    if suffix == ".docx":
        import docx
        document = docx.Document(str(path))
        parts = [p.text for p in document.paragraphs]
        for table in document.tables:                    # tables become " | " rows
            for row in table.rows:
                parts.append(" | ".join(cell.text.strip() for cell in row.cells))
        return [(None, "\n\n".join(parts))]
    if suffix in (".txt", ".md"):
        return [(None, path.read_text(encoding="utf-8", errors="replace"))]
    raise ValueError(f"unsupported file type: {suffix}")


# --- Chunking ----------------------------------------------------------------------

def _split_long_paragraph(paragraph: str, limit: int) -> list[str]:
    """Split on spaces into pieces of at most `limit` characters. A single word longer
    than `limit` is the only thing ever cut, because there is no other choice."""
    pieces, current = [], ""
    for word in paragraph.split(" "):
        while len(word) > limit:                         # pathological: e.g. a long URL
            if current:
                pieces.append(current)
                current = ""
            pieces.append(word[:limit])
            word = word[limit:]
        if not current:
            current = word
        elif len(current) + 1 + len(word) <= limit:
            current += " " + word
        else:
            pieces.append(current)
            current = word
    if current:
        pieces.append(current)
    return pieces


def _tail(text: str, n: int) -> str:
    """The last <= n characters of text, starting at a word boundary."""
    if len(text) <= n:
        return text
    tail = text[-n:]
    if not text[-n - 1].isspace():                       # drop the partial first word
        parts = tail.split(None, 1)
        tail = parts[1] if len(parts) > 1 else ""
    return tail.strip()


def chunk_text(text: str, size: int = config.CHUNK_SIZE,
               overlap: int = config.CHUNK_OVERLAP) -> list[str]:
    """Group paragraphs into chunks of about `size` characters. Each new chunk starts with
    about `overlap` characters from the end of the previous one. Never cuts inside a word."""
    paragraphs = [" ".join(p.split()) for p in re.split(r"\n\s*\n", text)]
    paragraphs = [p for p in paragraphs if p]
    pieces: list[str] = []
    for p in paragraphs:
        # leave room for the overlap so a long paragraph's pieces still overlap
        pieces.extend([p] if len(p) <= size else _split_long_paragraph(p, size - overlap - 2))

    chunks: list[str] = []
    current = ""
    for piece in pieces:
        if not current:
            current = piece
        elif len(current) + 2 + len(piece) <= size:
            current += "\n\n" + piece
        else:
            chunks.append(current)
            tail = _tail(current, overlap)
            current = f"{tail}\n\n{piece}" if tail and len(tail) + 2 + len(piece) <= size else piece
    if current:
        chunks.append(current)
    return chunks


# --- Ingestion ---------------------------------------------------------------------

@dataclass
class IngestReport:
    processed: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    failed: list[tuple[str, str]] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    total_chunks: int = 0


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def find_documents(docs_dir: Path) -> list[Path]:
    return sorted(p for p in docs_dir.rglob("*")
                  if p.is_file() and p.suffix.lower() in config.SUPPORTED_EXTENSIONS
                  and not any(part.startswith(".") for part in p.relative_to(docs_dir).parts))


def ingest(docs_dir: Path | None = None, collection=None, log=print,
           on_files_changed=None) -> IngestReport:
    """on_files_changed(names) is called with every file that was re-indexed or removed,
    so saved answers that cite those files can be dropped (see app/cache.py)."""
    docs_dir = docs_dir or config.DOCS_DIR
    collection = collection if collection is not None else get_collection()
    report = IngestReport()

    # file name -> stored hash, for everything already in the collection
    stored: dict[str, str] = {}
    existing = collection.get(include=["metadatas"])
    for meta in existing["metadatas"] or []:
        stored[meta["file"]] = meta["file_hash"]

    current_files = set()
    for path in find_documents(docs_dir):
        name = path.relative_to(docs_dir).as_posix()     # subfolders kept: "hr/leave.pdf"
        current_files.add(name)
        try:
            digest = file_hash(path)
            if stored.get(name) == digest:
                report.skipped.append(name)
                continue
            ids, texts, metas = [], [], []
            for page, page_text in load_file(path):
                for chunk in chunk_text(page_text):
                    meta = {"file": name, "chunk_index": len(texts), "file_hash": digest}
                    if page is not None:
                        meta["page"] = page
                    ids.append(f"{hashlib.sha1(name.encode()).hexdigest()[:12]}-{len(texts)}")
                    texts.append(chunk)
                    metas.append(meta)
            if not texts:
                raise ValueError("no extractable text (scanned PDF or empty file?)")
            vectors = embedder.embed_documents(texts)
            collection.delete(where={"file": name})       # old version, if any
            collection.add(ids=ids, embeddings=vectors, documents=texts, metadatas=metas)
            report.processed.append(name)
            log(f"  ingested {name}: {len(texts)} chunks")
        except Exception as exc:                           # unreadable file: report, keep going
            report.failed.append((name, f"{type(exc).__name__}: {exc}"))
            log(f"  FAILED   {name}: {exc}")
            if name in stored:                             # never keep the old version's text
                collection.delete(where={"file": name})
                report.removed.append(name)

    for name in sorted(set(stored) - current_files - set(report.removed)):      # deleted from data/docs
        collection.delete(where={"file": name})
        report.removed.append(name)
        log(f"  removed  {name}")

    changed = report.processed + report.removed
    if changed and on_files_changed is not None:
        on_files_changed(changed)
    report.total_chunks = collection.count()
    return report
