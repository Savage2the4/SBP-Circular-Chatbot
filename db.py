"""
Database layer for circulars — MongoDB backend.

This is the ONLY file that knows about MongoDB. Every other file in the app
(sync.py, query_circular.py, draft_update.py, app.py) just calls these
functions and works with plain dicts — they have no idea what database is
actually behind them. If you switch databases again later, this is the only
file that needs to change.
"""

from datetime import datetime, timezone
from bson import ObjectId
from pymongo import MongoClient

from config import MONGO_URI, MONGO_DB_NAME, MONGO_COLLECTION_NAME

_client = None


def _get_collection():
    """Lazily create a single shared MongoDB client/collection handle."""
    global _client
    if _client is None:
        _client = MongoClient(MONGO_URI)
    return _client[MONGO_DB_NAME][MONGO_COLLECTION_NAME]


def _doc_to_dict(doc: dict) -> dict:
    """Convert a MongoDB document into a plain dict with a string 'id'
    field, so the rest of the app never has to deal with ObjectId."""
    if doc is None:
        return None
    d = dict(doc)
    d["id"] = str(d.pop("_id"))
    return d


def init_db():
    """
    Ensure the connection works and useful indexes exist. MongoDB creates
    collections automatically on first insert, so there's no schema to
    create up front — this just sets up indexes for faster lookups.
    """
    collection = _get_collection()
    collection.create_index("circular_number")
    collection.create_index("issue_date")
    collection.create_index("source_filename")
    # Confirm the connection actually works, so failures show up early
    # and clearly rather than on the first real query.
    _client.admin.command("ping")


def add_circular(circular_number: str, title: str, full_text: str,
                  issue_date: str = None, category: str = None,
                  source_filename: str = None, source_mtime: float = None) -> str:
    """Insert a new circular. Returns its new id as a string.

    source_filename/source_mtime are used by the folder-import flow to
    detect which files have already been imported and which have changed
    on disk since — they're optional and unused for manually-entered
    circulars.
    """
    now = datetime.now(timezone.utc).isoformat()
    collection = _get_collection()
    result = collection.insert_one({
        "circular_number": circular_number,
        "title": title,
        "issue_date": issue_date,
        "category": category,
        "full_text": full_text,
        "source_filename": source_filename,
        "source_mtime": source_mtime,
        "created_at": now,
        "updated_at": now,
        "indexed_at": None,
    })
    return str(result.inserted_id)


def get_circular_by_filename(filename: str) -> dict | None:
    """Find a circular previously imported from a given source file."""
    collection = _get_collection()
    doc = collection.find_one({"source_filename": filename})
    return _doc_to_dict(doc)


def set_source_metadata(circular_id: str, source_filename: str, source_mtime: float):
    """Update the source file tracking info after re-importing a changed file."""
    collection = _get_collection()
    collection.update_one(
        {"_id": ObjectId(circular_id)},
        {"$set": {"source_filename": source_filename, "source_mtime": source_mtime}},
    )


def update_circular_text(circular_id: str, new_text: str):
    """Update a circular's text and mark it as needing re-indexing."""
    now = datetime.now(timezone.utc).isoformat()
    collection = _get_collection()
    collection.update_one(
        {"_id": ObjectId(circular_id)},
        {"$set": {"full_text": new_text, "updated_at": now, "indexed_at": None}},
    )


def get_circular_by_id(circular_id: str) -> dict | None:
    collection = _get_collection()
    doc = collection.find_one({"_id": ObjectId(circular_id)})
    return _doc_to_dict(doc)


def get_all_circulars() -> list[dict]:
    collection = _get_collection()
    docs = collection.find().sort("issue_date", -1)
    return [_doc_to_dict(d) for d in docs]


def get_unsynced_circulars() -> list[dict]:
    """
    Circulars that are new or have been updated since they were last
    indexed into the vector store. This is what drives the 'sync' step —
    instead of manually uploading documents, the sync step just looks for
    documents here that need (re-)indexing.
    """
    all_circulars = get_all_circulars()
    return [
        c for c in all_circulars
        if c["indexed_at"] is None or c["indexed_at"] < c["updated_at"]
    ]


def mark_indexed(circular_id: str):
    now = datetime.now(timezone.utc).isoformat()
    collection = _get_collection()
    collection.update_one(
        {"_id": ObjectId(circular_id)},
        {"$set": {"indexed_at": now}},
    )


def search_by_circular_number(text_fragment: str) -> list[dict]:
    """
    Case-insensitive substring search against circular_number — used as an
    exact-reference fast path (e.g. someone asks about "circular no. 03")
    so a direct name/number reference doesn't have to rely on semantic
    similarity at all.
    """
    import re
    collection = _get_collection()
    pattern = re.escape(text_fragment)
    docs = collection.find({"circular_number": {"$regex": pattern, "$options": "i"}})
    return [_doc_to_dict(d) for d in docs]


def mark_circular_pending(circular_id: str):
    """Force a circular to be treated as needing re-indexing on the next
    sync — used after a change to how documents get embedded/chunked, so
    everything already in the database gets reprocessed with the new logic."""
    collection = _get_collection()
    collection.update_one(
        {"_id": ObjectId(circular_id)},
        {"$set": {"indexed_at": None}},
    )


def count() -> int:
    collection = _get_collection()
    return collection.count_documents({})