"""Given a new situation or policy change, find the most relevant existing
circular and draft an updated version of it."""

import ollama
from collections import Counter

import db
from config import CHAT_MODEL, TOP_K, MODEL_KEEP_ALIVE, CONTEXT_WINDOW, MAX_DRAFT_TOKENS
from vector_store import VectorStore


def find_circular_to_update(store: VectorStore, situation: str) -> dict | None:
    """Retrieval step: find the existing circular most relevant to the
    described situation. Returns None if nothing relevant was found."""
    matches = store.query(situation, n_results=TOP_K)
    if not matches:
        return None

    circular_counts = Counter(m["circular_id"] for m in matches)
    primary_circular_id = circular_counts.most_common(1)[0][0]

    return db.get_circular_by_id(primary_circular_id)


def _build_prompt(original: dict, situation: str) -> str:
    return f"""You are drafting an UPDATE to an existing official circular, in
response to a new situation or policy change. Keep the same tone, structure,
and formality as the original circular, and modify only what the new
situation requires.

ORIGINAL CIRCULAR: {original['circular_number']} — {original['title']} \
(issued {original['issue_date']})

ORIGINAL CIRCULAR TEXT:
{original['full_text']}

NEW SITUATION / POLICY CHANGE TO INCORPORATE:
{situation}

Write the full updated circular text, followed by a short section titled
"SUMMARY OF CHANGES" that lists exactly what was added, removed, or modified
compared to the original.
"""


def stream_draft(original: dict, situation: str):
    """Generator yielding the drafted update piece by piece as it's
    produced, so it can be displayed progressively instead of all at once."""
    prompt = _build_prompt(original, situation)
    stream = ollama.chat(
        model=CHAT_MODEL,
        messages=[{"role": "user", "content": prompt}],
        stream=True,
        keep_alive=MODEL_KEEP_ALIVE,
        options={"num_ctx": CONTEXT_WINDOW, "num_predict": MAX_DRAFT_TOKENS},
    )
    for chunk in stream:
        piece = chunk["message"]["content"] if chunk["message"]["content"] else ""
        if piece:
            yield piece


def draft_update(store: VectorStore, situation: str) -> dict:
    """
    Non-streaming convenience version: finds the relevant circular and
    drafts an update in one call. Prefer find_circular_to_update() +
    stream_draft() directly in UI code for progressive display.
    """
    original = find_circular_to_update(store, situation)

    if original is None:
        return {
            "draft": None,
            "error": "No related circular was found to base a draft on. "
                     "Try describing the situation differently, or check "
                     "the database has been synced.",
            "based_on": None,
        }

    full_draft = "".join(stream_draft(original, situation))

    return {
        "draft": full_draft,
        "error": None,
        "based_on": f"{original['circular_number']} — {original['title']} "
                    f"(issued {original['issue_date']})",
        "based_on_id": original["id"],
    }