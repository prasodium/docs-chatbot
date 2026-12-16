"""End-to-end check against the real OpenAI API, using a throwaway answer cache.
Run from backend/:  python scripts/validate.py   (add --verbose to print every answer)

Pass 1  every question in eval/questions.json goes to the API (empty cache).
Pass 2  the same questions again: every saved answer must come from the cache (0 API calls).
Pass 3  paraphrases (eval/cache_questions.json): hits are a saving, misses only cost a call.
Pass 4  near-misses: must never be answered from a saved answer (a hit here is a false hit).
"""
import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import config, openai_client  # noqa: E402
from app.cache import AnswerCache  # noqa: E402
from app.generator import answer_stream  # noqa: E402
from app.ingest import get_collection  # noqa: E402

EVAL = Path(__file__).resolve().parents[1] / "eval"


def ask(question, history, collection, cache):
    start = time.perf_counter()
    done = next(e for e in answer_stream(question, history, collection=collection, cache=cache)
                if e["type"] == "done")
    done["time"] = time.perf_counter() - start
    return done


def show(tag, ok, done, question, verbose):
    source = "cache" if done["cached"] else ("api" if done["api_calls"] else "none")
    print(f"[{'ok ' if ok else 'BAD'}] {tag:10} {done['time']:5.2f}s {source:5}  {question}")
    if verbose:
        print(f"        answer: {done['answer']}")
        print(f"        sources: {[(s['number'], s['file'], s['page']) for s in done['sources']]}")
        if done["validation"]["issues"]:
            print(f"        validation: {done['validation']['issues']}")


def main() -> int:
    verbose = "--verbose" in sys.argv
    if openai_client.api_key() is None:
        print("OPENAI_API_KEY is not set in .env")
        return 1
    collection = get_collection()
    if collection.count() == 0:
        print("No documents indexed. Run: python scripts/ingest.py")
        return 1
    questions = json.loads((EVAL / "questions.json").read_text())
    extra = json.loads((EVAL / "cache_questions.json").read_text())
    tmp = Path(tempfile.mkdtemp(prefix="rag-validate-"))
    cache = AnswerCache(tmp / "answers.db", tmp / "chroma")
    tokens = {"input_tokens": 0, "output_tokens": 0}
    calls = {1: 0, 2: 0, 3: 0, 4: 0}

    def count(n, done):
        calls[n] += done["api_calls"]
        for k in tokens:
            tokens[k] += done["usage"].get(k) or 0

    print("Pass 1: new questions (API)")
    first, scoped, oos = {}, [], []
    for q in questions:
        done = ask(q["question"], q.get("history"), collection, cache)
        count(1, done)
        first[q["question"]] = done
        if q.get("in_scope", True):
            answer = done["answer"].lower()
            files = {s["file"] for s in done["sources"]}
            row = {"cited_file": q["expected_file"] in files,
                   "keywords": all(k.lower() in answer for k in q["keywords"]), "done": done}
            scoped.append(row)
            show("in-scope", row["cited_file"] and row["keywords"], done, q["question"], verbose)
        else:
            row = {"refused": done["answer"] == config.NO_ANSWER, "done": done}
            oos.append(row)
            show("out-scope", row["refused"], done, q["question"], verbose)

    print("\nPass 2: same questions again (must come from the cache)")
    repeat_ok = repeat_total = 0
    for q in questions:
        done = ask(q["question"], q.get("history"), collection, cache)
        count(2, done)
        saved = not first[q["question"]]["fallback"]          # refusals are never saved
        ok = (done["cached"] is not None and done["answer"] == first[q["question"]]["answer"]) \
            if saved else done["answer"] == config.NO_ANSWER
        repeat_total += saved
        repeat_ok += saved and ok
        show("repeat", ok, done, q["question"], verbose)

    print("\nPass 3: paraphrases (a hit saves a call, a miss is safe)")
    para_hits = 0
    for p in extra["paraphrases"]:
        done = ask(p["question"], None, collection, cache)
        count(3, done)
        hit = done["cached"] is not None
        para_hits += hit
        show("paraphrase", True, done, p["question"] + (f"  ({done['cached']['match']})" if hit else ""), verbose)

    print("\nPass 4: near-misses (must NOT come from the cache)")
    false_hits = 0
    for p in extra["near_misses"]:
        done = ask(p["question"], None, collection, cache)
        count(4, done)
        bad = done["cached"] is not None
        false_hits += bad
        show("near-miss", not bad, done, p["question"], verbose)

    all_rows = [r["done"] for r in scoped + oos]
    print("\nReport")
    print(f"  model: {config.OPENAI_MODEL}   chunks indexed: {collection.count()}")
    print(f"  in-scope correct (expected file cited + key facts): "
          f"{sum(r['cited_file'] and r['keywords'] for r in scoped)}/{len(scoped)}")
    print(f"  in-scope answers with citations: {sum(bool(r['done']['sources']) for r in scoped)}/{len(scoped)}")
    print(f"  out-of-scope correctly refused: {sum(r['refused'] for r in oos)}/{len(oos)}")
    print(f"  answers blocked by the validation gate: "
          f"{sum(1 for d in all_rows if not d['validation']['passed'])}")
    print(f"  repeat questions served from cache: {repeat_ok}/{repeat_total}")
    print(f"  paraphrases served from cache: {para_hits}/{len(extra['paraphrases'])}")
    print(f"  near-miss false hits: {false_hits}/{len(extra['near_misses'])}  (must be 0)")
    print(f"  API calls per pass: {calls[1]}, {calls[2]}, {calls[3]}, {calls[4]}")
    print(f"  tokens: {tokens['input_tokens']} in, {tokens['output_tokens']} out")
    api = [d["time"] for d in all_rows if d["api_calls"]]
    if api:
        print(f"  average time: {sum(api) / len(api):.2f}s via API")
    print(f"  (throwaway cache at {tmp}; the app's real cache was not touched)")
    return 0 if false_hits == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
