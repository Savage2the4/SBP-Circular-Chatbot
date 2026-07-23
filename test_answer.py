"""
Run this directly to test the ask pipeline in the terminal, bypassing
Streamlit entirely. This helps tell apart two very different problems:
- The backend genuinely isn't producing an answer (shows up here too)
- Something about how Streamlit displays it is the issue (this script
  would show a normal answer even though the browser doesn't)

Usage:
    python test_answer.py "your question here"
"""

import sys

import db
from vector_store import VectorStore
from query_circular import find_relevant_circular, stream_answer

def main():
    question = sys.argv[1] if len(sys.argv) > 1 else "What does PSD Circular No. 03 say?"
    print(f"Question: {question}\n")

    db.init_db()
    store = VectorStore()

    print(f"Circulars in DB: {db.count()}")
    print(f"Chunks indexed: {store.count()}\n")

    print("--- Finding relevant circular ---")
    relevant = find_relevant_circular(store, question)

    if relevant is None:
        print("No relevant circular found. Nothing to generate from.")
        return

    print(f"Source: {relevant['source_line']}")
    print(f"Context length being sent to model: {len(relevant['context'])} characters")
    print(f"Context preview: {relevant['context'][:300]!r}\n")

    print("--- Streaming answer (raw, piece by piece) ---")
    pieces = []
    try:
        for piece in stream_answer(relevant, question):
            print(repr(piece))
            pieces.append(piece)
    except Exception as e:
        print(f"\nEXCEPTION during generation: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        return

    print(f"\n--- Full answer ({len(pieces)} pieces) ---")
    full = "".join(pieces)
    print(full if full else "(EMPTY — no text was produced at all)")


if __name__ == "__main__":
    main()
