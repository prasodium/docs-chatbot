"""All settings in one place. Edit values here; nothing else needs to change."""
import os
from pathlib import Path

# Chroma sends anonymous usage telemetry unless this is set before it is imported.
os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")

# --- Paths -------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parents[2]          # docs-chatbot/
ENV_FILE = PROJECT_ROOT / ".env"                            # OPENAI_API_KEY lives here
DOCS_DIR = PROJECT_ROOT / "data" / "docs"                   # put your files here
CHROMA_DIR = PROJECT_ROOT / "data" / "chroma"               # vector store on disk
CACHE_DB = PROJECT_ROOT / "data" / "answer_cache.db"        # saved answers (SQLite)
MODEL_DIR = PROJECT_ROOT / "data" / "models"                # local embedding model files
COLLECTION_NAME = "org_docs"
CACHE_COLLECTION = "question_cache"
SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}

# --- OpenAI (answers only; the API key is read from .env) ---------------------------
OPENAI_MODEL = "gpt-4.1-mini"
TEMPERATURE = 0.2            # set to None for models that do not accept it (e.g. gpt-5.x)
MAX_OUTPUT_TOKENS = 400
REQUEST_TIMEOUT = 60.0       # seconds

# --- Local embeddings (fastembed, runs inside the backend; nothing sent to the API) --
EMBED_MODEL = "BAAI/bge-small-en-v1.5"

# --- Chunking ----------------------------------------------------------------------
CHUNK_SIZE = 1000            # target characters per chunk
CHUNK_OVERLAP = 150          # characters repeated from the end of the previous chunk

# --- Retrieval ---------------------------------------------------------------------
TOP_K = 5                    # chunks given to the model; no distance cut-off: the model
                             # decides whether they answer the question, and the
                             # validation gate rejects answers they do not support

# --- Generation and validation ------------------------------------------------------
HISTORY_MESSAGES = 4         # previous chat messages sent to the model
SNIPPET_CHARS = 300          # length of the source snippet shown in the UI
NO_ANSWER = "I couldn't find this in the organization's documents."
# Share of a sentence's key words that must appear in the cited passages. Low on purpose:
# it catches invented content, not normal rephrasing.
MIN_SENTENCE_SUPPORT = 0.4

# --- Answer cache --------------------------------------------------------------------
CACHE_ENABLED = True
# Cosine distance between two questions for a saved answer to be considered (0 = same).
# A candidate is still rejected unless the word and evidence checks pass (see cache.py).
CACHE_MAX_DISTANCE = 0.12
CACHE_TTL_DAYS = 90          # saved answers older than this are ignored

# --- Admin page (upload, replace, delete documents) ----------------------------------
# The admin password is ADMIN_TOKEN in .env. Without it the admin API is switched off.
MAX_UPLOAD_MB = 25

# --- Server ------------------------------------------------------------------------
HOST = "127.0.0.1"
PORT = 8000
CORS_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]
