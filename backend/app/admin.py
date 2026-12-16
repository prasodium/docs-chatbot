"""Admin API: list, upload, replace and delete documents in data/docs.

Every change re-indexes incrementally (only the changed file is embedded) and removes saved
answers that cite a changed or deleted file. All routes need the admin password: the header
X-Admin-Token must equal ADMIN_TOKEN in .env. Without ADMIN_TOKEN the admin API is off.
"""
import hmac
import os
import tempfile
import threading
import time
from pathlib import Path

from dotenv import dotenv_values
from fastapi import APIRouter, Depends, File, Header, HTTPException, UploadFile

from app import config
from app.cache import get_cache
from app.ingest import chunk_text, find_documents, get_collection, ingest, load_file

router = APIRouter(prefix="/api/admin")
_ingest_lock = threading.Lock()          # one re-index at a time
_last_failures: dict[str, str] = {}      # file -> why it could not be indexed


def admin_token() -> str | None:
    return (dotenv_values(config.ENV_FILE).get("ADMIN_TOKEN") or "").strip() or None


def require_admin(x_admin_token: str = Header(default="")) -> None:
    expected = admin_token()
    if expected is None:
        raise HTTPException(503, "Admin is switched off: set ADMIN_TOKEN in .env and restart the backend.")
    if not hmac.compare_digest(x_admin_token.encode(), expected.encode()):
        raise HTTPException(401, "Wrong admin password.")


# --- helpers -------------------------------------------------------------------------
def _docs_dir() -> Path:
    config.DOCS_DIR.mkdir(parents=True, exist_ok=True)
    return config.DOCS_DIR


def _safe_new_name(filename: str | None) -> str:
    """Just the file name: no folders, no hidden files, a supported extension."""
    name = Path((filename or "").replace("\\", "/")).name.strip()
    if not name or name.startswith("."):
        raise HTTPException(400, "Invalid file name.")
    if Path(name).suffix.lower() not in config.SUPPORTED_EXTENSIONS:
        allowed = ", ".join(sorted(config.SUPPORTED_EXTENSIONS))
        raise HTTPException(400, f"Unsupported file type. Allowed: {allowed}.")
    return name


def _existing(name: str) -> Path:
    """An existing document by its name as listed (may include a subfolder)."""
    docs = _docs_dir().resolve()
    path = (docs / name).resolve()
    if docs not in path.parents or path not in [p.resolve() for p in find_documents(docs)]:
        raise HTTPException(404, f"No document named '{name}'.")
    return path


async def _read_checked(upload: UploadFile, suffix: str) -> bytes:
    """The upload's bytes, only if within the size limit and readable text can be extracted."""
    data = await upload.read(config.MAX_UPLOAD_MB * 1024 * 1024 + 1)
    if len(data) > config.MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"File is larger than {config.MAX_UPLOAD_MB} MB.")
    if not data:
        raise HTTPException(400, "The file is empty.")
    with tempfile.TemporaryDirectory() as tmp:
        probe = Path(tmp) / f"upload{suffix}"
        probe.write_bytes(data)
        try:
            chunks = [c for _, text in load_file(probe) for c in chunk_text(text)]
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(422, f"Could not read this file ({type(exc).__name__}).") from None
    if not chunks:
        raise HTTPException(422, "No text could be extracted (a scanned PDF needs OCR first).")
    return data


def _write(path: Path, data: bytes) -> None:
    tmp = path.with_name(f".{path.name}.uploading")      # hidden: ingest ignores it
    tmp.write_bytes(data)
    os.replace(tmp, path)                                 # atomic swap


def _reindex() -> dict:
    with _ingest_lock:
        removed = {"answers": 0}

        def on_files_changed(files):
            removed["answers"] = get_cache().invalidate_files(files)

        report = ingest(_docs_dir(), get_collection(), log=lambda *_: None, on_files_changed=on_files_changed)
    _last_failures.clear()
    _last_failures.update(dict(report.failed))
    return {"indexed": report.processed, "removed": report.removed,
            "failed": [{"file": f, "reason": r} for f, r in report.failed],
            "total_chunks": report.total_chunks, "saved_answers_removed": removed["answers"]}


# --- routes ------------------------------------------------------------------------------
@router.get("/documents", dependencies=[Depends(require_admin)])
def list_documents():
    docs = _docs_dir()
    chunks: dict[str, int] = {}
    for meta in get_collection().get(include=["metadatas"])["metadatas"] or []:
        chunks[meta["file"]] = chunks.get(meta["file"], 0) + 1
    rows = []
    for path in find_documents(docs):
        name = path.relative_to(docs).as_posix()
        stat = path.stat()
        status = "indexed" if chunks.get(name) else ("failed" if name in _last_failures else "not indexed")
        rows.append({"name": name, "size": stat.st_size, "modified": stat.st_mtime,
                     "chunks": chunks.get(name, 0), "status": status, "error": _last_failures.get(name)})
    return {"documents": rows, "total_chunks": sum(chunks.values()),
            "saved_answers": get_cache().stats()["saved_answers"],
            "max_upload_mb": config.MAX_UPLOAD_MB, "allowed": sorted(config.SUPPORTED_EXTENSIONS)}


@router.post("/documents", dependencies=[Depends(require_admin)])
async def upload_documents(files: list[UploadFile] = File(...)):
    """Add new documents. A name that already exists is refused: use replace instead."""
    docs = _docs_dir()
    staged = []
    for upload in files:
        name = _safe_new_name(upload.filename)
        if (docs / name).exists() or name in [s[0] for s in staged]:
            raise HTTPException(409, f"'{name}' already exists. Use Replace to update it.")
        staged.append((name, await _read_checked(upload, Path(name).suffix.lower())))
    for name, data in staged:                              # write only after all checks pass
        _write(docs / name, data)
    return {"added": [n for n, _ in staged], **_reindex()}


@router.put("/documents/{name:path}", dependencies=[Depends(require_admin)])
async def replace_document(name: str, file: UploadFile = File(...)):
    """Replace a document's content. The name stays; the file type must stay the same."""
    path = _existing(name)
    if Path(file.filename or "").suffix.lower() != path.suffix.lower():
        raise HTTPException(400, f"The replacement must also be a {path.suffix} file.")
    _write(path, await _read_checked(file, path.suffix.lower()))
    return {"replaced": name, **_reindex()}


@router.delete("/documents/{name:path}", dependencies=[Depends(require_admin)])
def delete_document(name: str):
    _existing(name).unlink()
    return {"deleted": name, **_reindex()}


@router.post("/reindex", dependencies=[Depends(require_admin)])
def reindex():
    """Pick up files that were copied into data/docs by hand."""
    return _reindex()


@router.get("/check", dependencies=[Depends(require_admin)])
def check():
    return {"ok": True, "time": time.time()}
