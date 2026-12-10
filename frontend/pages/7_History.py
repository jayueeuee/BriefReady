"""Analysis History Page with search, filtering, exports, and confirmed deletion."""

from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import streamlit as st

from frontend.components.cards import render_analysis_card
from frontend.components.sidebar import setup_page
from frontend.services.api_client import APIError
from frontend.services.auth_client import get_api_client, require_auth

setup_page("Analysis History")
require_auth()
client = get_api_client()

h1, h2 = st.columns([4, 1.5])
with h1:
    st.markdown("## Analysis History")
    st.caption("Browse, reopen, edit, export, or delete any of your saved client request analyses.")
with h2:
    st.markdown("")
    if st.button("+ New Analysis", type="primary", use_container_width=True):
        st.switch_page("pages/4_New_Analysis.py")

f1, f2 = st.columns([3, 1.2])
with f1:
    search = st.text_input("Search analyses", placeholder="Filter by title, summary, or original text...")
with f2:
    status_filter = st.selectbox(
        "Filter by status",
        options=["all", "completed", "failed"],
        format_func=lambda x: x.title(),
    )

try:
    with st.spinner("Fetching analysis history..."):
        items = client.list_analyses(search=search, status=status_filter)
except APIError as exc:
    st.error(f"Could not load history: {exc.message}")
    st.stop()


def _delete_item(aid: int) -> None:
    try:
        client.delete_analysis(aid)
        st.success("Analysis deleted.")
        st.rerun()
    except APIError as exc:
        st.error(exc.message)


if not items:
    with st.container(border=True):
        st.markdown("#### No matching analyses found")
        st.write("Try clearing your search filter or submit a new client project request.")
        if st.button("New Project Request", type="primary"):
            st.switch_page("pages/4_New_Analysis.py")
else:
    st.caption(f"Showing {len(items)} saved analysis record(s).")
    for item in items:
        render_analysis_card(item, key_prefix="hist", on_delete=_delete_item)
