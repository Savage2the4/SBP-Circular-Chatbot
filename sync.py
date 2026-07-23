"""
Sync logic — this replaces manual document uploads.

Instead of a person uploading files, circulars live in the database as the
source of truth. This module's job is simply: find circulars in the
database that are new or have been edited since they were last indexed,
and bring the vector store up to date with them.
"""

import db
from document_loader import chunk_text, strip_boilerplate
from vector_store import VectorStore


def sync(store: VectorStore, progress_callback=None) -> dict:
    """
    Index every circular that's new or has changed since its last sync.
    Returns a summary of what was done.

    progress_callback, if given, is called after each circular finishes as
    progress_callback(done_count, total_count, circular_number) — this is
    what lets the UI show a live progress bar instead of one long spinner,
    which matters once you're syncing dozens+ of circulars at once.
    """
    pending = db.get_unsynced_circulars()
    total = len(pending)

    synced = []
    for i, circular in enumerate(pending, start=1):
        # If this circular was indexed before (i.e. it's an update, not brand
        # new), remove its old chunks first so stale content doesn't linger
        # alongside the new version.
        store.remove_circular(circular["id"])

        chunks = chunk_text(strip_boilerplate(circular["full_text"]))
        store.index_circular(
            circular_id=circular["id"],
            circular_number=circular["circular_number"],
            title=circular["title"],
            issue_date=circular["issue_date"],
            chunks=chunks,
        )
        db.mark_indexed(circular["id"])
        synced.append({"id": circular["id"], "circular_number": circular["circular_number"],
                        "title": circular["title"], "chunks": len(chunks)})

        if progress_callback:
            progress_callback(i, total, circular["circular_number"])

    return {
        "synced_count": len(synced),
        "synced": synced,
        "total_in_db": db.count(),
        "total_chunks": store.count(),
    }