"""Thin wrapper around Chroma for storing and retrieving circular chunks,
using Ollama to generate the embeddings."""

import chromadb
import ollama

from config import CHROMA_DIR, COLLECTION_NAME, EMBED_MODEL


class VectorStore:
    def __init__(self, persist_dir: str = CHROMA_DIR, collection_name: str = COLLECTION_NAME):
        self.client = chromadb.PersistentClient(path=persist_dir)
        self.collection = self.client.get_or_create_collection(collection_name)

    def _embed(self, text: str) -> list[float]:
        response = ollama.embeddings(model=EMBED_MODEL, prompt=text)
        return response["embedding"]

    def index_circular(self, circular_id: str, circular_number: str, title: str,
                        issue_date: str, chunks: list[str]):
        """
        Embed each chunk of a circular and store it, tagged with enough
        metadata to trace any retrieved chunk straight back to its source
        circular in the database.

        The title and circular number are included in what gets EMBEDDED
        (but not in what gets stored/shown) — in short documents like these
        circulars, the title is often the most distinctive signal available,
        and including it noticeably helps tell similar-looking circulars
        apart during search.
        """
        for i, chunk in enumerate(chunks):
            embedding_input = f"{title}. {circular_number}. {chunk}"
            embedding = self._embed(embedding_input)
            self.collection.add(
                ids=[f"circular_{circular_id}_chunk_{i}"],
                embeddings=[embedding],
                documents=[chunk],
                metadatas=[{
                    "circular_id": circular_id,
                    "circular_number": circular_number,
                    "title": title,
                    "issue_date": issue_date or "",
                }],
            )

    def remove_circular(self, circular_id: str):
        """Delete all chunks belonging to a circular — used before re-indexing
        an updated circular, so old and new content don't both linger."""
        self.collection.delete(where={"circular_id": circular_id})

    def query(self, text: str, n_results: int = 5) -> list[dict]:
        """Find the most similar chunks stored, each tagged with its source circular."""
        embedding = self._embed(text)
        results = self.collection.query(query_embeddings=[embedding], n_results=n_results)

        matches = []
        if results["documents"]:
            for doc, meta in zip(results["documents"][0], results["metadatas"][0]):
                matches.append({
                    "text": doc,
                    "circular_id": meta["circular_id"],
                    "circular_number": meta["circular_number"],
                    "title": meta["title"],
                    "issue_date": meta["issue_date"],
                })
        return matches

    def query_within_circular(self, text: str, circular_id: str, n_results: int = 8) -> list[str]:
        """
        Find the most relevant chunks to `text`, restricted to one specific
        circular. This is the middle ground between 'a few chunks from
        anywhere' (can miss scattered info) and 'the entire document'
        (expensive to run through the model) — it pulls more chunks than a
        normal search, but only ever from the one circular already
        identified as relevant, ranked against the actual question.
        """
        embedding = self._embed(text)
        results = self.collection.query(
            query_embeddings=[embedding],
            n_results=n_results,
            where={"circular_id": circular_id},
        )
        return results["documents"][0] if results["documents"] else []

    def get_all_chunks_for_circular(self, circular_id: str) -> list[str]:
        """
        Fetch every indexed chunk belonging to one circular, in original
        order — not just whichever ones happened to rank highest for a
        particular question. Used as a fallback when a circular's full
        text is too long to hand the LLM directly, so unusually large
        circulars still get full coverage rather than a partial slice.
        """
        results = self.collection.get(where={"circular_id": circular_id})
        # Chroma doesn't guarantee id order, so sort by the chunk index
        # embedded in each id (e.g. "circular_abc123_chunk_7").
        paired = sorted(
            zip(results["ids"], results["documents"]),
            key=lambda p: int(p[0].rsplit("_chunk_", 1)[1]),
        )
        return [doc for _id, doc in paired]

    def count(self) -> int:
        return self.collection.count()