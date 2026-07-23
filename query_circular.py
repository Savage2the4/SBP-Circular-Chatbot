"""Answer a user's question by finding the most relevant circular and
using it directly — always naming which circular the answer came from.

Retrieval (finding the right circular) and generation (writing the answer)
are kept as separate steps here: retrieval is fast and happens all at once,
while generation is streamed so the answer starts appearing immediately
instead of the UI sitting blank until the whole response is ready.
"""

import re
import ollama
from collections import Counter

import db
from config import CHAT_MODEL, TOP_K, MODEL_KEEP_ALIVE, CONTEXT_WINDOW, MAX_ANSWER_TOKENS
from vector_store import VectorStore

# Circulars at or under this size get their FULL text sent to the model —
# cheap either way at this size, and guarantees nothing is missed.
FULL_TEXT_CHAR_LIMIT = 3000

# For circulars longer than that, this many chunks (ranked specifically
# against the question, restricted to that one circular) are used instead —
# enough to cover a question that spans a few different sections, without
# the cost of running the entire document through the model every time.
DEEP_SEARCH_CHUNKS = 8

# If the question names a circular by number directly (e.g. "PSD Circular
# No. 03", "circular number 12"), skip semantic search entirely and look it
# up by name instead — sidesteps any ambiguity in similarity search for the
# common case of someone referencing a specific circular directly.
_CIRCULAR_REFERENCE_PATTERN = re.compile(
    r"circular\s*(?:no\.?|number|#)?\s*(\d+)", re.IGNORECASE
)


def _find_explicit_reference(question: str) -> dict | None:
    match = _CIRCULAR_REFERENCE_PATTERN.search(question)
    if not match:
        return None

    number = match.group(1)
    candidates = db.search_by_circular_number(number)
    if not candidates:
        return None

    # If multiple circulars share that number (e.g. across different series
    # or years), prefer the one whose surrounding text in the question also
    # appears in its circular_number (e.g. "PSD" matching "PSD Circular...").
    if len(candidates) > 1:
        words = set(w.lower() for w in re.findall(r"[A-Za-z]+", question))
        for c in candidates:
            number_words = set(w.lower() for w in re.findall(r"[A-Za-z]+", c["circular_number"]))
            if words & number_words:
                return c

    return candidates[0]


def find_relevant_circular(store: VectorStore, question: str) -> dict | None:
    """
    The retrieval step: figure out which circular the question is about,
    and gather the right amount of its text to answer from. Returns None
    if nothing relevant was found. This has no LLM call in it, so it's
    fast regardless of how slow generation itself might be.
    """
    explicit = _find_explicit_reference(question)
    if explicit:
        primary_circular_id = explicit["id"]
        original = explicit
        other_sources = []
    else:
        matches = store.query(question, n_results=TOP_K)
        if not matches:
            return None

        circular_counts = Counter(m["circular_id"] for m in matches)
        primary_circular_id = circular_counts.most_common(1)[0][0]
        source_meta = next(m for m in matches if m["circular_id"] == primary_circular_id)
        original = db.get_circular_by_id(primary_circular_id)

        other_ids = [cid for cid in circular_counts if cid != primary_circular_id]
        other_sources = []
        for cid in other_ids:
            rec = db.get_circular_by_id(cid)
            if rec:
                other_sources.append(f"{rec['circular_number']} — {rec['title']}")

    if original and len(original["full_text"]) <= FULL_TEXT_CHAR_LIMIT:
        context = original["full_text"]
    else:
        context = "\n\n".join(
            store.query_within_circular(question, primary_circular_id, n_results=DEEP_SEARCH_CHUNKS)
        )

    return {
        "context": context,
        "source_line": f"{original['circular_number']} — {original['title']} "
                        f"(issued {original['issue_date']})",
        "circular_number": original["circular_number"],
        "title": original["title"],
        "issue_date": original["issue_date"],
        "other_sources": other_sources,
    }


def _build_prompt(relevant: dict, question: str) -> str:
    return f"""You are answering a question using an official circular as your source.

CIRCULAR: {relevant['circular_number']} — {relevant['title']} (issued {relevant['issue_date']})

RELEVANT CIRCULAR TEXT:
{relevant['context']}

QUESTION: {question}

The answer may require connecting information from more than one part of
the text above. Answer the question directly and specifically using only
what's shown. If part of the question genuinely isn't covered by the text
above, say exactly what's missing rather than guessing.
Keep the answer focused — don't restate everything you were given.
"""


def stream_answer(relevant: dict, question: str):
    """
    Generator that yields the answer piece by piece as the model produces
    it, instead of waiting for the entire response before returning
    anything. Use with Streamlit's st.write_stream, or by just iterating
    over it directly.
    """
    prompt = _build_prompt(relevant, question)
    stream = ollama.chat(
        model=CHAT_MODEL,
        messages=[{"role": "user", "content": prompt}],
        stream=True,
        keep_alive=MODEL_KEEP_ALIVE,
        options={"num_ctx": CONTEXT_WINDOW, "num_predict": MAX_ANSWER_TOKENS},
    )
    for chunk in stream:
        piece = chunk["message"]["content"] if chunk["message"]["content"] else ""
        if piece:
            yield piece


def ask(store: VectorStore, question: str) -> dict:
    """
    Non-streaming convenience version: runs retrieval and generation and
    returns the full answer at once. Prefer stream_answer() directly in UI
    code so the response can appear progressively instead of all at once.
    """
    relevant = find_relevant_circular(store, question)
    if relevant is None:
        return {
            "answer": "I couldn't find any circular related to that question. "
                      "Try rephrasing, or check whether the database has been synced.",
            "sources": [],
            "also_related": [],
        }

    full_answer = "".join(stream_answer(relevant, question))
    return {
        "answer": full_answer,
        "sources": [relevant["source_line"]],
        "also_related": relevant["other_sources"],
    }