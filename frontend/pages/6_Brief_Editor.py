"""Editable 13-Section Project Brief Page."""

from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import streamlit as st

from frontend.components.forms import format_brief_as_text, render_brief_editor_form
from frontend.components.results import render_export_toolbar
from frontend.components.sidebar import setup_page
from frontend.services.api_client import APIError
from frontend.services.auth_client import get_api_client, require_auth

setup_page("Brief Editor")
require_auth()
client = get_api_client()

st.markdown("## Project Brief Editor")
st.caption("Refine your confirmed project brief. All 13 sections are editable and saved to MySQL.")

try:
    analyses = client.list_analyses()
except APIError as exc:
    st.error(f"Could not load analyses: {exc.message}")
    st.stop()

if not analyses:
    with st.container(border=True):
        st.markdown("#### No project briefs yet")
        st.write("Analyze a client request first to generate an editable project brief.")
        if st.button("New Analysis", type="primary"):
            st.switch_page("pages/4_New_Analysis.py")
    st.stop()

options = {item["id"]: f"#{item['id']} — {item.get('project_title') or 'Untitled Request'}" for item in analyses}
current_id = st.session_state.get("selected_analysis_id")
if current_id not in options:
    current_id = analyses[0]["id"]
    st.session_state["selected_analysis_id"] = current_id

selected_id = st.selectbox(
    "Select Project Brief",
    options=list(options.keys()),
    index=list(options.keys()).index(current_id),
    format_func=lambda x: options[x],
)
st.session_state["selected_analysis_id"] = selected_id

try:
    with st.spinner("Loading project brief..."):
        detail = client.get_analysis(selected_id)
        brief_resp = client.get_brief(selected_id)
except APIError as exc:
    st.error(f"Failed to load brief: {exc.message}")
    st.stop()

st.caption(f"Last edited: {str(brief_resp.get('edited_at', ''))[:19].replace('T', ' ')} UTC")

col_back, _ = st.columns([1.6, 4])
with col_back:
    if st.button("← Back to Analysis Results", use_container_width=True):
        st.switch_page("pages/5_Analysis_Results.py")

updated_brief = render_brief_editor_form(selected_id, brief_resp["brief"])
if updated_brief is not None:
    try:
        with st.spinner("Saving brief changes..."):
            client.update_brief(selected_id, updated_brief)
            # Clear cached exports so next download reflects edits
            for fmt in ("pdf", "docx", "json"):
                st.session_state.pop(f"export_cache_{selected_id}_{fmt}", None)
        st.success("Project brief saved successfully.")
        detail["project_brief"] = updated_brief
    except APIError as exc:
        st.error(f"Could not save brief: {exc.message}")

st.markdown('<div class="br-divider"></div>', unsafe_allow_html=True)
st.markdown("### Export & Copy Complete Brief")
render_export_toolbar(client, detail)

with st.expander("Copy Complete Brief Text"):
    st.code(format_brief_as_text(detail.get("project_title"), detail.get("project_brief", {})), language=None)
