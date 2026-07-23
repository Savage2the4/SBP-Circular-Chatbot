"""Streamlit UI for the circular assistant."""

import os
import tempfile

import streamlit as st

import db
from vector_store import VectorStore
from sync import sync
from query_circular import find_relevant_circular, stream_answer
from draft_update import find_circular_to_update, stream_draft
from document_loader import load_document
from folder_import import import_folder
from config import CIRCULARS_FOLDER

st.set_page_config(page_title="Circular Assistant", layout="wide")

db.init_db()
store = VectorStore()

st.title("📋 Circular Assistant")
st.caption("Backed by a database of circulars — ask questions, or draft updates based on new situations.")

# --- Sidebar: sync status and control ---
with st.sidebar:
    st.subheader("Database Sync")
    st.write(f"Circulars in database: **{db.count()}**")
    st.write(f"Chunks indexed: **{store.count()}**")

    pending = db.get_unsynced_circulars()
    if pending:
        st.warning(f"{len(pending)} circular(s) need syncing.")
    else:
        st.success("Everything is synced.")

    if st.button("🔄 Sync Database", use_container_width=True):
        progress_bar = st.progress(0, text="Starting sync...")
        status_text = st.empty()

        def _update_progress(done, total, circular_number):
            progress_bar.progress(done / total, text=f"Syncing {done}/{total}")
            status_text.caption(f"Just indexed: {circular_number}")

        result = sync(store, progress_callback=_update_progress)
        progress_bar.empty()
        status_text.empty()

        if result["synced_count"] == 0:
            st.info("Nothing new to sync.")
        else:
            st.success(f"Synced {result['synced_count']} circular(s).")
            for c in result["synced"]:
                st.write(f"- {c['circular_number']} ({c['chunks']} chunks)")

    st.divider()
    st.caption(
        "No circulars yet? Run `python seed_sample_data.py` from a terminal "
        "to load sample data for testing."
    )

tab1, tab2, tab3, tab4 = st.tabs([
    "💬 Ask About a Circular", "📝 Draft a Circular Update",
    "📚 Browse Circulars", "➕ Add New Circular",
])

# --- Tab 1: Ask ---
with tab1:
    st.subheader("Ask about a circular")
    question = st.text_input(
        "What do you want to know?",
        placeholder="e.g. What's the daily cash withdrawal limit for agent banking?",
    )

    if st.button("Ask", disabled=not question):
        if store.count() == 0:
            st.warning("No circulars have been indexed yet — sync the database first.")
        else:
            with st.spinner("Searching circulars..."):
                relevant = find_relevant_circular(store, question)

            if relevant is None:
                st.warning(
                    "I couldn't find any circular related to that question. "
                    "Try rephrasing, or check whether the database has been synced."
                )
            else:
                st.markdown("**Source:** " + relevant["source_line"])
                st.markdown("### Answer")
                st.write_stream(stream_answer(relevant, question))

                if relevant["other_sources"]:
                    with st.expander("Other circulars that may also be related"):
                        for s in relevant["other_sources"]:
                            st.write(f"- {s}")

# --- Tab 2: Draft update ---
with tab2:
    st.subheader("Draft a circular update")
    st.write(
        "Describe a new situation or policy change. The assistant will find "
        "the most relevant existing circular and draft an updated version."
    )
    situation = st.text_area(
        "Describe the new situation or policy change",
        placeholder="e.g. The daily cash withdrawal limit for agent banking is being "
                    "increased to PKR 75,000 due to inflation adjustments.",
        height=120,
    )

    if st.button("Draft Update", disabled=not situation):
        if store.count() == 0:
            st.warning("No circulars have been indexed yet — sync the database first.")
        else:
            with st.spinner("Finding the most relevant circular..."):
                original = find_circular_to_update(store, situation)

            if original is None:
                st.warning(
                    "No related circular was found to base a draft on. "
                    "Try describing the situation differently, or check "
                    "the database has been synced."
                )
            else:
                st.markdown(
                    f"**Based on:** {original['circular_number']} — {original['title']} "
                    f"(issued {original['issue_date']})"
                )
                st.markdown("### Drafted Update")
                draft_text = st.write_stream(stream_draft(original, situation))
                st.download_button(
                    "Download draft",
                    draft_text,
                    file_name="drafted_circular_update.md",
                )

# --- Tab 3: Browse ---
with tab3:
    st.subheader("All circulars in the database")
    circulars = db.get_all_circulars()

    if not circulars:
        st.info("No circulars in the database yet. Run `python seed_sample_data.py` to add sample data.")
    else:
        for c in circulars:
            status = "✅ Indexed" if c["indexed_at"] else "⏳ Not yet synced"
            with st.expander(f"{c['circular_number']} — {c['title']} ({status})"):
                st.write(f"**Issued:** {c['issue_date']}  |  **Category:** {c['category'] or 'N/A'}")
                st.text(c["full_text"])

# --- Tab 4: Add new circular(s) ---
with tab4:
    st.subheader("Import circulars from a folder")
    st.write(
        "Drop your PDF (or .docx/.txt/.md) files into a folder, then scan "
        "it here — every file gets imported in one go instead of one at a "
        "time. Files already imported and unchanged are skipped "
        "automatically; edited files get re-imported in place."
    )

    folder_path = st.text_input("Folder path", value=CIRCULARS_FOLDER)

    if st.button("📁 Scan and Import Folder"):
        os.makedirs(folder_path, exist_ok=True)
        with st.spinner(f"Scanning '{folder_path}'..."):
            result = import_folder(folder_path)

        if result["error"]:
            st.error(result["error"])
        else:
            if not (result["added"] or result["updated"]):
                st.info(
                    "No new or changed files found. Make sure your PDFs are "
                    f"actually placed inside: {os.path.abspath(folder_path)}"
                )
            if result["added"]:
                st.success(f"Added {len(result['added'])} new circular(s):")
                for f in result["added"]:
                    st.write(f"- {f}")
            if result["updated"]:
                st.success(f"Updated {len(result['updated'])} changed circular(s):")
                for f in result["updated"]:
                    st.write(f"- {f}")
            if result["skipped"]:
                st.caption(f"Skipped {len(result['skipped'])} unchanged file(s).")
            if result["failed"]:
                st.warning(f"{len(result['failed'])} file(s) failed to import:")
                for f in result["failed"]:
                    st.write(f"- {f['filename']}: {f['error']}")

            if result["added"] or result["updated"]:
                st.info("Now go to the sidebar and click **🔄 Sync Database** to make these searchable.")

    st.caption(
        f"Files are titled automatically based on their filename (e.g. "
        f"'bprd_circular_12.pdf' becomes 'Bprd Circular 12'). Use the manual "
        f"form below instead if you want to set the exact circular number, "
        f"title, and date yourself."
    )

    with st.expander("Add a single circular manually (with full details)"):
        uploaded_file = st.file_uploader(
            "Upload the circular (.pdf, .docx, .txt, or .md)",
            type=["pdf", "docx", "txt", "md"],
        )

        col1, col2 = st.columns(2)
        with col1:
            circular_number = st.text_input(
                "Circular number", placeholder="e.g. BPRD Circular No. 12 of 2026"
            )
            issue_date = st.date_input("Issue date", value=None)
        with col2:
            title = st.text_input("Title", placeholder="e.g. Updated KYC Requirements")
            category = st.text_input("Category (optional)", placeholder="e.g. Banking Operations")

        if st.button("Add to Database", disabled=not (uploaded_file and circular_number and title)):
            with st.spinner("Extracting text and saving to database..."):
                with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(uploaded_file.name)[1]) as tmp:
                    tmp.write(uploaded_file.read())
                    tmp_path = tmp.name

                try:
                    extracted_text = load_document(tmp_path)
                finally:
                    os.unlink(tmp_path)

                if not extracted_text.strip():
                    st.error(
                        "No text could be extracted from this file. If it's a "
                        "scanned/image-only PDF, it needs OCR first — plain "
                        "text extraction won't pick up scanned pages."
                    )
                else:
                    new_id = db.add_circular(
                        circular_number=circular_number,
                        title=title,
                        full_text=extracted_text,
                        issue_date=str(issue_date) if issue_date else None,
                        category=category or None,
                    )
                    st.success(
                        f"Added '{circular_number}' to the database (id: {new_id}). "
                        f"Extracted {len(extracted_text)} characters."
                    )
                    st.info("Now go to the sidebar and click **🔄 Sync Database** to make it searchable.")