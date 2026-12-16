"""FastAPI app. Run: uvicorn app.main:app --host 127.0.0.1 --port 8000"""
import json
import time

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app import config, openai_client
from app.admin import router as admin_router
from app.cache import get_cache
from app.generator import answer_stream
from app.ingest import get_collection

app = FastAPI(title="Docs ChatBot")
app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS,
                   allow_methods=["GET", "POST", "PUT", "DELETE"],
                   allow_headers=["Content-Type", "X-Admin-Token"])
app.include_router(admin_router)


class Message(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(max_length=20000)


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    history: list[Message] = []
    force_refresh: bool = False          # "Ask again": skip the saved answer


@app.post("/api/chat")
def chat(req: ChatRequest):
    """Streams newline-delimited JSON: {"type":"token","text"} events, then one
    {"type":"sources","answer","sources","cached","fallback"} or {"type":"error","message"}."""
    question = req.question.strip()
    history = [m.model_dump() for m in req.history]

    def events():
        try:
            for event in answer_stream(question, history, force_refresh=req.force_refresh):
                if event["type"] == "done":
                    event = {"type": "sources", "answer": event["answer"], "sources": event["sources"],
                             "cached": event["cached"], "fallback": event["fallback"]}
                yield json.dumps(event) + "\n"
        except openai_client.ApiError as exc:
            yield json.dumps({"type": "error", "message": str(exc)}) + "\n"
        except Exception as exc:  # noqa: BLE001 - never leak details, always end the stream
            yield json.dumps({"type": "error", "message": f"Internal error ({type(exc).__name__})."}) + "\n"

    return StreamingResponse(events(), media_type="application/x-ndjson")


_model_check = {"at": 0.0, "error": None}


@app.get("/api/health")
def health():
    """Reports whether the API key is set and accepted, the index size and the cache size.
    The model check uses OpenAI's free models endpoint and is cached for 5 minutes."""
    status = {"api_key_set": openai_client.api_key() is not None, "model": config.OPENAI_MODEL,
              "model_ok": False, "chunks": 0, "saved_answers": 0, "error": None}
    if status["api_key_set"]:
        if time.time() - _model_check["at"] > 300:
            _model_check.update(at=time.time(), error=openai_client.check_model())
        status["model_ok"] = _model_check["error"] is None
        status["error"] = _model_check["error"]
    else:
        status["error"] = "OPENAI_API_KEY is not set in .env"
    try:
        status["chunks"] = get_collection().count()
        status["saved_answers"] = get_cache().stats()["saved_answers"]
    except Exception as exc:  # noqa: BLE001
        status["error"] = status["error"] or f"Storage error ({type(exc).__name__})"
    status["ok"] = status["api_key_set"] and status["model_ok"] and status["chunks"] > 0
    return status


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=config.HOST, port=config.PORT)
