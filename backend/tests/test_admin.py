"""Admin API: password, upload, replace, delete, validation of uploads, cache invalidation."""
import io

import pytest
from docx import Document
from fastapi.testclient import TestClient

from app import admin, config, main
from tests.conftest import run

TOKEN = "admin-test-token"
AUTH = {"X-Admin-Token": TOKEN}
Q = "How many days of paid time off do full-time employees get?"


@pytest.fixture
def client(store, monkeypatch):
    docs, collection, cache = store
    monkeypatch.setattr(config, "DOCS_DIR", docs)
    monkeypatch.setattr(admin, "get_collection", lambda: collection)
    monkeypatch.setattr(admin, "get_cache", lambda: cache)
    monkeypatch.setattr(admin, "admin_token", lambda: TOKEN)
    admin._last_failures.clear()
    return TestClient(main.app)


def files(*items):
    return [("files", (name, io.BytesIO(data), "application/octet-stream")) for name, data in items]


def docx_bytes(text):
    buf = io.BytesIO()
    doc = Document()
    doc.add_paragraph(text)
    doc.save(buf)
    return buf.getvalue()


def test_password_required(client, monkeypatch):
    assert client.get("/api/admin/documents").status_code == 401
    assert client.get("/api/admin/documents", headers={"X-Admin-Token": "wrong"}).status_code == 401
    monkeypatch.setattr(admin, "admin_token", lambda: None)
    r = client.get("/api/admin/documents", headers=AUTH)
    assert r.status_code == 503 and "ADMIN_TOKEN" in r.json()["detail"]


def test_list_documents(client):
    body = client.get("/api/admin/documents", headers=AUTH).json()
    assert [d["name"] for d in body["documents"]] == ["it.txt", "pto.md"]
    assert all(d["status"] == "indexed" and d["chunks"] == 1 for d in body["documents"])


def test_upload_indexes_new_file(client, store):
    r = client.post("/api/admin/documents", headers=AUTH,
                    files=files(("travel.docx", docx_bytes("The hotel limit is 220 dollars per night."))))
    assert r.status_code == 200 and r.json()["indexed"] == ["travel.docx"]
    assert store[1].count() == 3


def test_upload_refuses_existing_name_bad_type_and_unreadable(client, store):
    assert client.post("/api/admin/documents", headers=AUTH,
                       files=files(("pto.md", b"new"))).status_code == 409
    assert client.post("/api/admin/documents", headers=AUTH,
                       files=files(("virus.exe", b"x"))).status_code == 400
    assert client.post("/api/admin/documents", headers=AUTH,
                       files=files(("scan.pdf", b"not really a pdf"))).status_code == 422
    assert client.post("/api/admin/documents", headers=AUTH,
                       files=files(("empty.txt", b""))).status_code == 400
    assert sorted(p.name for p in store[0].iterdir()) == ["it.txt", "pto.md"]   # nothing written


def test_upload_strips_folders_from_name(client, store):
    r = client.post("/api/admin/documents", headers=AUTH,
                    files=files(("../../evil.md", b"Remote work is allowed 3 days a week.")))
    assert r.status_code == 200 and r.json()["added"] == ["evil.md"]
    assert (store[0] / "evil.md").exists()


def test_replace_reindexes_and_drops_saved_answers(client, store, api):
    docs, collection, cache = store
    run(Q)
    assert cache.stats()["saved_answers"] == 1
    r = client.put("/api/admin/documents/pto.md", headers=AUTH,
                   files={"file": ("pto-2027.md", io.BytesIO(b"Full-time employees get 30 days of paid time off."), "text/markdown")})
    body = r.json()
    assert r.status_code == 200 and body["indexed"] == ["pto.md"] and body["saved_answers_removed"] == 1
    assert "30 days" in (docs / "pto.md").read_text()
    assert collection.get(where={"file": "pto.md"}, include=["documents"])["documents"][0].startswith("Full-time employees get 30")


def test_replace_must_keep_type_and_be_readable(client, store):
    def put(name, data):
        return client.put("/api/admin/documents/pto.md", headers=AUTH,
                          files={"file": (name, io.BytesIO(data), "application/octet-stream")})
    assert put("pto.pdf", b"%PDF").status_code == 400
    assert put("pto.md", b"").status_code == 400
    assert "25 days" in (store[0] / "pto.md").read_text()                  # old file kept


def test_replace_or_delete_unknown_or_outside_file(client):
    assert client.put("/api/admin/documents/nope.md", headers=AUTH,
                      files={"file": ("nope.md", io.BytesIO(b"x"), "text/markdown")}).status_code == 404
    assert client.delete("/api/admin/documents/..%2F..%2Fapp%2Fmain.py", headers=AUTH).status_code == 404
    assert client.delete("/api/admin/documents/../../.env", headers=AUTH).status_code == 404


def test_delete_removes_file_chunks_and_saved_answers(client, store, api):
    docs, collection, cache = store
    run(Q)
    body = client.delete("/api/admin/documents/pto.md", headers=AUTH).json()
    assert body["removed"] == ["pto.md"] and body["saved_answers_removed"] == 1
    assert not (docs / "pto.md").exists() and collection.count() == 1


def test_reindex_picks_up_files_copied_by_hand(client, store):
    (store[0] / "new.txt").write_text("Badges must be worn at all times.")
    assert client.post("/api/admin/reindex", headers=AUTH).json()["indexed"] == ["new.txt"]


def test_changed_file_that_fails_to_parse_loses_its_old_chunks(client, store):
    docs, collection, _ = store
    (docs / "pto.md").write_text("")                                        # changed by hand, now empty
    body = client.post("/api/admin/reindex", headers=AUTH).json()
    assert body["failed"][0]["file"] == "pto.md" and "pto.md" in body["removed"]
    assert collection.get(where={"file": "pto.md"})["ids"] == []
    listed = client.get("/api/admin/documents", headers=AUTH).json()["documents"]
    assert {d["name"]: d["status"] for d in listed}["pto.md"] == "failed"
