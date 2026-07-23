"""
Bulk import circulars from a folder — instead of adding files one at a
time through a form, drop PDFs (or .docx/.txt/.md) into a folder and this
scans all of them in one pass.

- New files get added to the database.
- Files already imported and unchanged on disk are skipped.
- Files already imported but edited since (different modified time) get
  their text re-extracted and updated in place, rather than duplicated.
"""

import os

import db
from document_loader import load_document

SUPPORTED_EXTENSIONS = (".pdf", ".docx", ".txt", ".md")


def _prettify_filename(filename: str) -> str:
    """Turn 'bprd_circular_12_2026.pdf' into 'Bprd Circular 12 2026', used
    as a default title/number when nothing better is known."""
    name = os.path.splitext(filename)[0]
    name = name.replace("_", " ").replace("-", " ")
    return name.strip().title()


def import_folder(folder_path: str) -> dict:
    """
    Scan folder_path for supported files and import/update them in the
    database. Returns a summary of what happened to each file.
    """
    if not os.path.isdir(folder_path):
        return {
            "error": f"Folder not found: {folder_path}",
            "added": [], "updated": [], "skipped": [], "failed": [],
        }

    added, updated, skipped, failed = [], [], [], []

    for filename in sorted(os.listdir(folder_path)):
        ext = os.path.splitext(filename)[1].lower()
        if ext not in SUPPORTED_EXTENSIONS:
            continue

        full_path = os.path.join(folder_path, filename)
        mtime = os.path.getmtime(full_path)

        existing = db.get_circular_by_filename(filename)

        # Already imported and the file on disk hasn't changed since — skip.
        if existing and existing.get("source_mtime") == mtime:
            skipped.append(filename)
            continue

        try:
            text = load_document(full_path)
        except Exception as e:
            failed.append({"filename": filename, "error": str(e)})
            continue

        if not text.strip():
            failed.append({
                "filename": filename,
                "error": "No extractable text — likely a scanned/image-only PDF (needs OCR)",
            })
            continue

        if existing:
            # File was imported before but has since been edited — update
            # its text rather than creating a duplicate circular.
            db.update_circular_text(existing["id"], text)
            db.set_source_metadata(existing["id"], filename, mtime)
            updated.append(filename)
        else:
            db.add_circular(
                circular_number=_prettify_filename(filename),
                title=_prettify_filename(filename),
                full_text=text,
                source_filename=filename,
                source_mtime=mtime,
            )
            added.append(filename)

    return {
        "error": None,
        "added": added,
        "updated": updated,
        "skipped": skipped,
        "failed": failed,
    }
