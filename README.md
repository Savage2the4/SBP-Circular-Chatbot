# Document Assessment Assistant

Compares new documents against a growing baseline of previously reviewed
documents, using a locally-running Ollama model. Tells you what changed,
whether it needs to change, when, and why.

## How it works

1. **Baseline** — documents you upload as "known good" get chunked and
   embedded into a local vector database (Chroma).
2. **Assessment** — a new document also gets chunked. Each chunk is compared
   against the most relevant baseline chunks (not the whole baseline at
   once — just the parts that are actually related).
3. **Report** — the per-chunk findings are combined into one summary:
   key changes, recommended actions, and any risks/inconsistencies.

## Setup

1. Install Ollama: https://ollama.com
2. Pull the two models used (chat + embeddings):
   ```
   ollama pull llama3.1
   ollama pull nomic-embed-text
   ```
   (You can swap `llama3.1` for any other Ollama chat model you have — just
   edit `CHAT_MODEL` in `config.py`.)
3. Install Python dependencies:
   ```
   pip install -r requirements.txt
   ```
4. Run the app:
   ```
   streamlit run app.py
   ```

## File overview

- `config.py` — model names, chunk sizes, storage paths.
- `document_loader.py` — reads .txt/.md/.pdf/.docx and splits into chunks.
- `vector_store.py` — Chroma wrapper: embeds and stores/retrieves chunks.
- `assessor.py` — the actual comparison logic (per-chunk assessment + synthesis).
- `app.py` — the Streamlit UI (3 tabs: baseline, assess, history).

## Notes / things you may want to tweak

- **Chunk size** (`config.py`): bigger chunks = more context per comparison
  but fewer, coarser assessments. Start with the default and adjust based
  on how your documents read.
- **TOP_K**: how many baseline chunks get pulled in per new chunk. Raise this
  if your baseline docs are large and diverse.
- **Re-adding documents**: right now, checking "add to baseline" after an
  assessment just adds another copy — it doesn't replace the old version of
  that file. If you expect to revise the *same* document repeatedly and want
  the newest version to replace the old one in the baseline, you'd want to
  delete old chunks for that filename before re-adding (a small addition to
  `vector_store.py` — happy to add this if you need it).
- This all runs locally — no API keys, no external calls, since Ollama runs
  on your machine.
