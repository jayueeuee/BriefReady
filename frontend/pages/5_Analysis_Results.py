"""Analysis Results Workspace Page."""

from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import streamlit as st

from frontend.components.results import render_analysis_workspace
from frontend.components.sidebar import setup_page
from frontend.services.api_client import APIError
from frontend.services.auth_client import get_api_client, require_auth

setup_page("Analysis Results")
require_auth()
client = get_api_client()

st.markdown("## Analysis Results Workspace")

try:
    with st.spinner("Loading saved analyses..."):
        analyses = client.list_analyses()
except APIError as exc:
    st.error(f"Could not load analyses: {exc.message}")
    st.stop()

if not analyses:
    with st.container(border=True):
        st.markdown("#### No analyses found")
        st.write("Run your first client request analysis to inspect requirements, gaps, and questions.")
        if st.button("Analyze a Request", type="primary"):
            st.switch_page("pages/4_New_Analysis.py")
    st.stop()

options = {item["id"]: f"#{item['id']} — {item.get('project_title') or 'Untitled Request'}" for item in analyses}
current_id = st.session_state.get("selected_analysis_id")
if current_id not in options:
    current_id = analyses[0]["id"]
    st.session_state["selected_analysis_id"] = current_id

selected_id = st.selectbox(
    "Select Analysis",
    options=list(options.keys()),
    index=list(options.keys()).index(current_id),
    format_func=lambda x: options[x],
)
st.session_state["selected_analysis_id"] = selected_id

try:
    with st.spinner("Loading analysis details..."):
        detail = client.get_analysis(selected_id)
except APIError as exc:
    st.error(f"Failed to load analysis #{selected_id}: {exc.message}")
    st.stop()

render_analysis_workspace(client, detail)
