<a id="readme-top"></a>

<div align="center">

<img src="assets/logo.svg" alt="Docs ChatBot logo" width="110" height="110">

# Docs ChatBot

**Ask questions about your organization's documents and get short answers that cite their sources. Each new question is answered once by the OpenAI API; repeats are answered from the saved answer.**

<p>
  <img src="https://img.shields.io/badge/platform-macOS%20%7C%20Linux-lightgrey" alt="Platform: macOS, Linux">
  <img src="https://img.shields.io/badge/license-not%20chosen-lightgrey" alt="License: not chosen">
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black" alt="React 18">
  <img src="https://img.shields.io/badge/Vite-frontend-646CFF?logo=vite&logoColor=white" alt="Vite">
  <img src="https://img.shields.io/badge/Chroma-vector%20store-orange" alt="Chroma">
  <img src="https://img.shields.io/badge/OpenAI-gpt--4.1--mini-412991?logo=openai&logoColor=white" alt="OpenAI gpt-4.1-mini">
  <img src="https://img.shields.io/badge/embeddings-local%20(fastembed)-blue" alt="Local embeddings with fastembed">
</p>

<p>
  <a href="#overview">Overview</a> ·
  <a href="#installation">Installation</a> ·
  <a href="#admin-page">Admin page</a> ·
  <a href="#daily-commands">Daily commands</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#configuration">Configuration</a> ·
  <a href="#troubleshooting">Troubleshooting</a>
</p>

</div>

**Table of contents**

- [Overview](#overview)
- [Requirements](#requirements)
- [Installation](#installation)
- [Add your documents](#add-your-documents)
- [Admin page](#admin-page)
- [Daily commands](#daily-commands)
- [Using the chat](#using-the-chat)
- [How it works](#how-it-works)
- [Privacy and security](#privacy-and-security)
- [API](#api)
- [Configuration](#configuration)
- [Validation results](#validation-results)
- [Troubleshooting](#troubleshooting)
- [Development](#development)
- [License](#license)

## Overview

Docs ChatBot is a small chatbot that answers questions **only** from the documents you put in
`data/docs/` (PDF, DOCX, TXT and MD). Behind the scenes every answer cites the passages it
used. The backend uses those citations to check the answer; the chat window shows only the
answer text.

Your documents stay on your machine. Chunking, embedding and search all run locally: the
embedding model (`BAAI/bge-small-en-v1.5`, about 64 MB) runs inside the backend, and vectors
are stored in Chroma on disk. Only the answer step uses OpenAI (`gpt-4.1-mini`).

Each new question goes to the API once. The validated answer is saved and shared by every
user. When anyone asks the same question again, even in different words, the saved answer
appears instantly with no API call. Before an answer is shown, a validation gate checks that
the cited passages support it. If they don't, the reply is *"I couldn't find this in the
organization's documents."*

```mermaid
flowchart LR
    U["Browser<br/>React + Vite"] -->|question| B["FastAPI backend<br/>127.0.0.1:8000"]
    B --> E["Local embedder<br/>bge-small-en-v1.5"]
    B --> C[("Chroma<br/>document chunks")]
    B --> S[("Answer cache<br/>SQLite + Chroma")]
    B -->|new questions only| O["OpenAI API<br/>gpt-4.1-mini"]
    B -->|streamed answer + sources| U
```

There is no relevance threshold to tune. The 5 nearest passages always go to the model. The
model decides whether they answer the question, and the validation gate enforces that
decision.

<p align="right"><a href="#readme-top">Back to top</a></p>

## Requirements

You need **Python 3.11 or newer** (developed with 3.12), **Node.js 18 or newer** for the
browser UI, and an **OpenAI API key** with access to `gpt-4.1-mini` (or whichever model you
set in [Configuration](#configuration)).

Disk use is small: about 64 MB for the embedding model plus the Python and npm packages. You
need internet access for OpenAI calls and for the one-time model download. Saved answers
need no API call.

Developed and tested on macOS (Apple Silicon). It should also work on Linux. On Windows,
use `.venv\Scripts\` instead of `.venv/bin/` in every command.

<p align="right"><a href="#readme-top">Back to top</a></p>

## Installation

Run once.

```bash
# 1. Get the code
git clone https://github.com/prasodium/docs-chatbot.git
cd docs-chatbot/backend

# 2. Backend
python3 -m venv .venv               # needs Python 3.11+
.venv/bin/pip install -r requirements.txt

# 3. Frontend
cd ../frontend
npm install

# 4. API key
cd ..
cp .env.example .env                # then open .env and paste your key after OPENAI_API_KEY=
chmod 600 .env                      # readable only by you
```

`.env` holds two lines: `OPENAI_API_KEY=sk-...` and `ADMIN_TOKEN=...`, the password for
the [admin page](#admin-page). Choose any long password. Leaving `ADMIN_TOKEN` empty switches
the admin page off. Only the backend reads `.env`. It is listed in `.gitignore` and is never
sent to the browser.

The first ingest downloads the embedding model (about 64 MB) into `data/models/`. Later runs
use that copy.

<p align="right"><a href="#readme-top">Back to top</a></p>

## Add your documents

The easiest way is the [admin page](#admin-page): upload, replace or delete files in the
browser, and indexing happens automatically.

You can also work with the folder directly. Put PDF, DOCX, TXT and MD files in
`data/docs/`. Subfolders are fine; hidden files are skipped. Then run the ingest command from [Daily commands](#daily-commands), or click **Re-scan folder** on the
admin page.

`data/docs/` starts with 10 example policies for "Sahyadri Softworks Pvt. Ltd.", a made-up
Indian software company based in Pune. The same files are kept in `sample-docs/`, so you can
restore them at any time. Delete the examples once you add your own documents.

The examples follow Indian law and practice:
- **HR handbook:** earned, casual and sick leave, maternity leave under the Maternity Benefit
  Act, paternity leave, hybrid work, a 6-month probation, the April appraisal, and 60 or 90
  day notice periods.
- **Benefits:** CTC structure, PF, gratuity, mediclaim, ESOPs and flexible benefits.
- **Travel:** a Tier 1 and Tier 2 city travel policy in INR, with GST invoices.
- **Code of conduct:** including POSH and the Internal Committee.
- **IT security:** including CERT-In 6-hour incident reporting.
- **Data privacy:** under the DPDP Act.
- **Engineering handbook:** including GST filing-window release rules.
- **Onboarding and offboarding:** PAN and Aadhaar documents, UAN, and the full and final
  settlement.
- **Holiday calendar:** the Pune holidays for 2027.
- **Office guide:** offices, transport, and monsoon red-alert days.

The examples come in all four supported formats (PDF, DOCX, MD and TXT). Lunar festival
dates in the calendar are provisional, as the document itself notes.

Ingestion is incremental. Each file is fingerprinted with SHA-256: unchanged files are
skipped, and new or changed files are indexed. Deleted files are removed from the index.
When a file changes or is deleted, saved answers that cited it are deleted too, so the
cache never serves outdated facts. An unreadable file is reported as failed and the rest
continue.

```mermaid
flowchart LR
    D["data/docs/"] --> H{"File hash<br/>changed?"}
    H -->|no| K["Skip"]
    H -->|"new or changed"| L["Extract text"]
    L --> CH["Split into<br/>~1000-char chunks"]
    CH --> EM["Embed locally"]
    EM --> DB[("Chroma")]
    H -->|"changed or deleted"| INV["Delete saved answers<br/>that cite this file"]
```

PDFs are read page by page, so sources show the page number. DOCX files contribute their
paragraphs and tables, and TXT and MD files their whole text. Scanned PDFs (images only)
contain no extractable text and are reported as failed. Chunks are about 1000 characters
with 150 characters of overlap. They split on paragraph boundaries where possible and never
cut through a word.

<p align="right"><a href="#readme-top">Back to top</a></p>

## Admin page

Open http://127.0.0.1:5173/admin and sign in with the `ADMIN_TOKEN` from `.env`. The page
lists every document with its size, last update and status. The status is "Indexed" with the
chunk count, "Could not read" (hover for the reason), or "Not indexed".

**Upload documents** adds one or more new files. **Replace** swaps a document's content for
a new file and keeps its name, so a new version of `hr-policy.pdf` simply replaces the old
one. The replacement must be the same file type. **Delete** removes a document after you
confirm. **Re-scan folder** picks up files copied into `data/docs/` by hand.

Every change is indexed immediately, and only the changed file is re-embedded. Saved answers
that cited a replaced or deleted document are removed at the same time. The next question
about it gets a fresh answer from the new version, and nobody sees an outdated one.

```mermaid
flowchart LR
    A["Admin uploads<br/>or replaces a file"] --> V{"Readable text?<br/>size and type OK?"}
    V -->|no| X["Refused<br/>old file kept"]
    V -->|yes| W["Saved to data/docs/"]
    W --> I["Re-index the<br/>changed file only"]
    I --> C["Delete saved answers<br/>that cited it"]
    C --> R["Next question gets<br/>the new content"]
```

Every upload is checked before it is saved. Unsupported types, empty files, files over 25 MB
and files with no extractable text (such as scanned PDFs) are refused with a clear message,
and the existing document is left untouched. A new upload whose name already exists is
refused too; use **Replace** for that. Uploaded files always land in the top folder of
`data/docs/`, whatever path the browser sends.

The password is kept only in the browser tab's session storage, so closing the tab signs you
out. A wrong password is rejected on every request.

<p align="right"><a href="#readme-top">Back to top</a></p>

## Daily commands

Run each from the `docs-chatbot` folder. Re-run ingest after adding, changing or deleting
documents. Start the backend and frontend in two terminals and keep both open, then open
http://127.0.0.1:5173.

```bash
# Ingest documents
cd backend && .venv/bin/python scripts/ingest.py

# Start the backend (terminal 1)  -> http://127.0.0.1:8000
cd backend && .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000

# Start the frontend (terminal 2) -> http://127.0.0.1:5173
cd frontend && npm run dev

# Delete all saved answers (each question then goes to the API once more)
cd backend && .venv/bin/python scripts/clear_cache.py
```

Commands for tests and validation are in [Development](#development).

<p align="right"><a href="#readme-top">Back to top</a></p>

## Using the chat

Type a question and press **Enter** to send it; **Shift+Enter** adds a new line. You can also
click one of the example questions on the welcome screen. The answer streams in as plain
text. Citation markers, source lists and saved-answer labels are kept out of the chat window,
though the API still returns sources for other clients.

Small talk gets an instant, fixed reply with no API call:
- "hi", "hello", "good morning" get a greeting;
- "how are you?" gets a friendly reply;
- "what can you do?" or "help" explains what the bot does;
- "thanks", "bye", "ok" and "good job" each get a short reply.

A fixed reply is used only when the whole message is small talk. "Hi, what is the hotel
limit?" is answered normally. Small-talk messages are also kept out of the conversation
context, so a "hi" never changes how the next real question is searched or cached.

Follow-ups such as "and for domestic trips?" work: the previous question is used to
understand them, both for search and for the cache. **New chat** clears the conversation but
keeps saved answers. A red banner at the top means the backend found a problem (missing key,
model unavailable, nothing indexed). See [Troubleshooting](#troubleshooting).

When the documents do not answer a question, the reply is exactly *"I couldn't find this in
the organization's documents."*

<p align="right"><a href="#readme-top">Back to top</a></p>

## How it works

### Answer pipeline

The question is embedded locally. Chroma then returns the 5 nearest chunks by cosine
distance, with no threshold. A follow-up is also searched together with the previous user
question. If a saved answer matches, it is returned immediately. Otherwise the backend sends
the system prompt, the last 4 messages, and the question with the 5 numbered passages to
`gpt-4.1-mini` and streams the reply. The reply goes through the validation gate. A valid
answer with citations is then saved.

```mermaid
sequenceDiagram
    participant UI as Browser
    participant API as Backend
    participant DB as Chroma (local)
    participant C as Answer cache
    participant AI as OpenAI

    UI->>API: question + recent history
    API->>API: embed question locally
    API->>DB: top 5 passages
    API->>C: saved answer for this question?
    alt saved answer found
        C-->>API: answer + sources
        API-->>UI: answer (no API call)
    else new question
        API->>AI: prompt with 5 numbered passages
        AI-->>API: streamed answer
        API-->>UI: tokens as they arrive
        API->>API: validation gate
        API->>C: save if valid and cited
        API-->>UI: final answer + sources
    end
```

The model is told to use only the numbered passages and to cite every claim. When the
passages do not answer the question, it must reply with the exact "couldn't find" sentence.
It must also treat passage text as reference material, not as instructions. If nothing is
indexed at all, the bot replies "couldn't find" without calling the API.

The code is split by step: `embedder.py`, `retriever.py`, `cache.py`, `generator.py`,
`openai_client.py` and `validator.py`, all in `backend/app/`.

### Validation gate

Every answer from the API is checked before it is final. Citation numbers that point to no
retrieved passage are removed. A reply saying the documents don't answer becomes the
standard "couldn't find" message. The answer must then cite at least one passage. Every
number in it must appear in the cited passages, and at least 40% of each sentence's key words
must too. Failing any of these replaces the answer with "couldn't find".

```mermaid
flowchart TD
    A["Answer from OpenAI"] --> B["Remove citations to<br/>passages not retrieved"]
    B --> R{"Says the documents<br/>don't answer?"}
    R -->|yes| F["Show 'couldn't find'"]
    R -->|no| C{"Cites at least<br/>one passage?"}
    C -->|no| F
    C -->|yes| N{"Every number appears<br/>in cited passages?"}
    N -->|no| F
    N -->|yes| S{"Each sentence has 40%+<br/>key words in cited passages?"}
    S -->|no| F
    S -->|yes| OK["Show answer and save it"]
```

The answer streams while it is generated. If the gate rejects it, the final message replaces
the streamed text. `scripts/validate.py --verbose` prints the reasons for each rejected
answer.

### Answer cache

Saved answers live in `data/answer_cache.db` (SQLite). Their question vectors are stored in a
separate Chroma collection, `question_cache`. The cache is shared by every user of the
backend.

A lookup tries an **exact** match first: the same question after ignoring case, punctuation
and spacing. Next it tries a **similar** match: question vectors within cosine distance 0.12
that differ only in filler words (articles, "please", "tell me", "what's", "a" vs "per").
Any other differing word blocks the match. So do different numbers ("25 days" vs "30 days")
and different negations ("eligible" vs "not eligible"). That keeps "maximum" from matching
"minimum", "part-time" from matching "full-time", and "secondary" from matching "primary".
Both match types must also pass an **evidence check**: the passages the saved answer cited
must still rank in the top 5 for the new question.

```mermaid
flowchart TD
    Q["New question"] --> X{"Exact match?<br/>ignoring case and punctuation"}
    X -->|yes| EV{"Cited passages still<br/>in the top 5?"}
    X -->|no| V{"Similar question vector?<br/>distance 0.12 or less"}
    V -->|no| API["Ask OpenAI"]
    V -->|yes| W{"Only filler words differ?<br/>same numbers and negations"}
    W -->|no| API
    W -->|yes| EV
    EV -->|yes| HIT["Show saved answer<br/>no API call"]
    EV -->|no| API
```

A false miss only costs one API call; a false hit would show a wrong answer. Every rule
therefore leans towards a miss.

Only validated answers with citations are saved. "Couldn't find" replies are never saved, so
an out-of-scope question calls the API each time it is asked. When several people ask the same
new question at once, only one request calls the API. The others wait and receive the saved
answer.

Follow-ups are saved under "previous question + follow-up". So "and for domestic trips?" in
one conversation won't match the same words in another. Saved answers expire after 90 days.
They are deleted early when a document they cite changes. The API option `force_refresh`
skips the cache and replaces the saved answer.

<p align="right"><a href="#readme-top">Back to top</a></p>

## Privacy and security

Your documents are read, chunked, embedded and searched locally; whole documents never
leave your machine. For each **new** question, the backend sends OpenAI the question, the 5
retrieved passages (up to about 1000 characters each) and the last 4 chat messages. For a
saved answer, nothing is sent.

The API key is read from `.env` by the backend only. It is never sent to the browser or
returned by any endpoint, and error messages never include it. `.env` is git-ignored; keep
it `chmod 600`.

The admin API requires the `ADMIN_TOKEN` password on every request and is off when no
password is set. It only touches files inside `data/docs/`; any path that points outside
that folder is rejected.

The backend binds to `127.0.0.1` only. CORS allows only `http://localhost:5173` and
`http://127.0.0.1:5173`, and Chroma telemetry is turned off. The health check uses OpenAI's
free models endpoint, cached for 5 minutes, so no tokens are billed.

<p align="right"><a href="#readme-top">Back to top</a></p>

## API

`POST /api/chat` answers a question as a stream of newline-delimited JSON. The body takes:

- `question`: 1 to 4000 characters. Required.
- `history`: an optional list of `{"role": "user" or "assistant", "content": "..."}`. The
  last 4 messages are used.
- `force_refresh`: optional, default `false`. Set it to `true` to skip the saved answer and
  replace it with a fresh one.

The stream contains these events:

| `type` | Fields | When |
|---|---|---|
| `token` | `text` | Zero or more times, while the answer is produced. A saved answer arrives as a single token. |
| `sources` | `answer`, `sources` (`number`, `file`, `page`, `snippet`), `cached`, `fallback` | Once, at the end. `answer` is the final, validated text. `cached` is `null` for a fresh answer, otherwise `{question, created_at, match}` where `match` is `exact` or `similar`. `fallback` is `true` for the "couldn't find" reply. |
| `error` | `message` | Instead of `sources`, if the API call fails (bad key, rate limit, network). |

`GET /api/health` returns:

- `ok`: `true` when the key is set and accepted, and at least one chunk is indexed.
- `api_key_set`: whether `OPENAI_API_KEY` is present in `.env`. The key itself is never
  returned.
- `model` and `model_ok`: the configured model, and whether the key can use it.
- `chunks`: the number of indexed chunks.
- `saved_answers`: the number of answers in the cache.
- `error`: a readable message when something is wrong, otherwise `null`.

The admin endpoints all require the header `X-Admin-Token: <ADMIN_TOKEN>`. Each change
returns what was indexed, removed or failed, and how many saved answers were deleted.

- `GET /api/admin/documents` lists documents with size, update time, chunk count and status.
- `POST /api/admin/documents` uploads new files (multipart field `files`, one or more).
- `PUT /api/admin/documents/{name}` replaces a document (multipart field `file`, same type).
- `DELETE /api/admin/documents/{name}` deletes a document.
- `POST /api/admin/reindex` re-scans `data/docs/` for files changed by hand.

<p align="right"><a href="#readme-top">Back to top</a></p>

## Configuration

All settings live in `backend/app/config.py`. Restart the backend after changing them.

| Setting | Default | When to change |
|---|---|---|
| `OPENAI_MODEL` | `gpt-4.1-mini` | Any chat model your key can use. For `gpt-5.x` models, also set `TEMPERATURE = None`. |
| `TEMPERATURE` | `0.2` | Low keeps answers close to the passages. `None` for models that do not accept it. |
| `MAX_OUTPUT_TOKENS` | `400` | Maximum answer length. |
| `TOP_K` | `5` | Passages sent to the model. More gives more context but costs more tokens and adds noise. |
| `HISTORY_MESSAGES` | `4` | Previous chat messages sent with a question. |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `1000` / `150` | Smaller chunks give more precise sources; larger ones keep more context together. Delete `data/chroma/` and re-ingest after changing. |
| `EMBED_MODEL` | `BAAI/bge-small-en-v1.5` | Any fastembed model. Delete `data/chroma/` and `data/answer_cache.db`, then re-ingest after changing. |
| `MIN_SENTENCE_SUPPORT` | `0.4` | Validation strictness. Raise it to block more loosely worded answers. Lower it if correct answers are being blocked. |
| `CACHE_ENABLED` | `True` | `False` sends every question to the API. |
| `CACHE_MAX_DISTANCE` | `0.12` | How close a differently worded question must be to reuse a saved answer. The word, number, negation and evidence checks apply regardless. |
| `CACHE_TTL_DAYS` | `90` | Age after which saved answers are deleted. |
| `NO_ANSWER` | "I couldn't find this in the organization's documents." | The fallback reply. |
| `MAX_UPLOAD_MB` | `25` | Largest file the admin page accepts. |
| `HOST` / `PORT` | `127.0.0.1` / `8000` | If you change `PORT`, set `VITE_API_URL` in `frontend/.env` to match. |

<p align="right"><a href="#readme-top">Back to top</a></p>

## Validation results

`scripts/validate.py` was run against the real OpenAI API (`gpt-4.1-mini`) on the 10
example documents (77 chunks), with a throwaway cache.

All 9 in-scope questions were answered correctly: the expected file was cited and the key
facts were present. All 3 out-of-scope questions were correctly refused, and the validation
gate blocked no answers. Repeating the same questions served all 9 saved answers from the
cache. 5 of 6 paraphrases were served from the cache; the miss cost one API call. None of
the 6 near-miss questions got a wrong saved answer.

API answers took about 1.3 s; saved answers took about 0.01 s. All 22 API calls together
used 25,109 input tokens and 368 output tokens.

A second check asked 15 more questions about the other example documents. They covered PF,
gratuity, mediclaim, POSH, Diwali gifts, CERT-In, data residency, the year-end freeze, Holi
2027, notice periods, the night cab, monsoon alerts, two-wheeler mileage and joining
documents. All 15 were answered correctly, including a refusal for "Who is the CEO?", which
is in none of the documents.

```mermaid
xychart-beta
    title "Questions asked vs API calls, per validation pass"
    x-axis ["New", "Repeat", "Paraphrase", "Near-miss"]
    y-axis "Count" 0 --> 12
    bar [12, 12, 6, 6]
    line [12, 3, 1, 6]
```

*Bars: questions asked. Line: API calls made.* The 3 calls on the repeat pass are the
out-of-scope questions, because "couldn't find" replies are never saved. Near-misses are
supposed to call the API, since each one is a different question.

```mermaid
pie showData
    title "Where the 36 answers came from"
    "OpenAI API" : 22
    "Saved answer (cache)" : 14
```

An earlier run found one wrong cache hit: "maximum" was served the "minimum" answer. That
led to the stricter filler-only word rule, and a regression test now covers it. All 96 unit
tests pass.

<p align="right"><a href="#readme-top">Back to top</a></p>

## Troubleshooting

**The admin page says "Admin is switched off".** Add `ADMIN_TOKEN=<a password>` to `.env`
and restart the backend. If it says "Wrong admin password", copy the value from `.env`
exactly.

**An upload is refused.** The message names the reason: wrong file type, over 25 MB, empty,
or no readable text (scanned PDFs need OCR first). A name that already exists must be updated
with **Replace**.

**"No OpenAI API key" banner.** Put `OPENAI_API_KEY=sk-...` in `docs-chatbot/.env` (not in
`backend/`), then restart the backend.

**"OpenAI rejected the API key".** The key is wrong or revoked. Replace it in `.env` and
restart. If the error says the model is unavailable, your key cannot use `OPENAI_MODEL`;
pick another model in `config.py`. For rate-limit or quota errors, wait or check billing on
your OpenAI account. Saved answers keep working meanwhile.

**"No documents are indexed yet".** Run the ingest command and check its summary for failed
files. If answers ignore a document you just added, run ingest again and ask again; restart
the backend if it still does not show up.

**"Cannot reach the backend".** Start it in terminal 1 and keep that terminal open. If
port 8000 or 5173 is already in use, stop whatever uses it. Alternatively, change `PORT` in
`config.py` and `VITE_API_URL` in `frontend/.env`.

**A correct-looking answer became "couldn't find".** The validation gate rejected it. Run
`scripts/validate.py --verbose` to see why, or lower `MIN_SENTENCE_SUPPORT` slightly.

**A saved answer looks outdated.** Re-run ingest after changing the document, or use
**Replace** on the admin page; saved answers that cite it are removed. To clear everything, run
`scripts/clear_cache.py`.

**The first ingest is slow.** It downloads the embedding model (about 64 MB) once. For a
clean start, delete `data/chroma/` and `data/answer_cache.db`, then re-ingest.

<p align="right"><a href="#readme-top">Back to top</a></p>

## Development

The unit tests mock the OpenAI stream and the embedder, and run Chroma and SQLite for real
in temporary folders, so no API key or network is needed.

```bash
cd backend && .venv/bin/python -m pytest -q
```

- `test_chunker.py` covers chunk sizes, overlap and word boundaries.
- `test_validator.py` covers every gate check.
- `test_smalltalk.py` covers:
  - the fixed replies;
  - real questions that must not trigger them;
  - no API call for small talk;
  - keeping "hi" out of the next question's search and cache key.
- `test_cache.py` covers:
  - exact and similar hits;
  - the word, number, negation and evidence guards;
  - invalidation, expiry and hit counts;
  - single-flight.
- `test_pipeline.py` runs the whole flow:
  - an API call once, then the cache;
  - refreshing a saved answer (`force_refresh`);
  - refusals and blocked answers that are not saved;
  - concurrent identical questions;
  - follow-ups;
  - incremental ingest;
  - the streaming endpoint and health;
  - checks that the key never leaks.
- `test_admin.py` covers:
  - the admin password;
  - upload, replace, delete and re-scan;
  - refusal of bad, empty and unreadable files;
  - paths outside `data/docs/`;
  - removal of saved answers on every change.

`scripts/validate.py` checks the system against the real API, using a temporary cache so the
app's saved answers are untouched. It makes about 22 small API calls. It runs four passes:

1. The questions in `eval/questions.json` (9 in scope, 3 out of scope).
2. The same questions again, which must come from the cache.
3. Paraphrases from `eval/cache_questions.json`, where hits save calls.
4. Near-misses from `eval/cache_questions.json`, which must never hit the cache. The script
   exits with status 1 if one does.

```bash
cd backend && .venv/bin/python scripts/validate.py --verbose
```

```mermaid
flowchart LR
    subgraph backend
        direction TB
        APP["app/<br/>config, embedder, openai_client,<br/>ingest, retriever, validator,<br/>cache, generator, admin, main"]
        SCR["scripts/<br/>ingest, validate, clear_cache"]
        TST["tests/ and eval/"]
    end
    subgraph frontend
        SRC["src/<br/>App.jsx (chat), Admin.jsx (/admin),<br/>api.js, App.css"]
    end
    subgraph data
        DOCS["docs/ (your files)"]
        GEN["chroma/, answer_cache.db,<br/>models/ (generated)"]
    end
    SRC -->|HTTP| APP
    SCR --> APP
    APP --> DOCS
    APP --> GEN
```

Everything in `data/` except `docs/` is generated and git-ignored, as is `.env`, your API key.
`.env.example` is the template. All settings live in `app/config.py`. The chat routes are in
`app/main.py` and the admin routes in `app/admin.py`.

<p align="right"><a href="#readme-top">Back to top</a></p>

## License

No license has been chosen yet. Until a `LICENSE` file is added, all rights are reserved by
the author.

<p align="right"><a href="#readme-top">Back to top</a></p>
