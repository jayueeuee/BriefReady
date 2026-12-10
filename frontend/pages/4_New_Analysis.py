"""New Project Request Analysis Page."""

from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import streamlit as st

from frontend.components.forms import render_new_request_inputs
from frontend.components.sidebar import setup_page
from frontend.services.api_client import APIError
from frontend.services.auth_client import get_api_client, require_auth

setup_page("New Analysis")
require_auth()
client = get_api_client()

st.markdown("## New Project Request Analysis")
st.caption(
    "Paste the client's original email or chat message below. BriefReady preserves it verbatim "
    "and extracts confirmed requirements, ambiguities, missing decisions, and client questions."
)

project_title, request_text, submitted = render_new_request_inputs()

if submitted:
    if not request_text or not request_text.strip():
        st.error("Please paste a client project request before starting the analysis.")
    else:
        try:
            with st.spinner("Analyzing client request, verifying evidence quotes, and building project brief..."):
                result = client.create_analysis(
                    original_request=request_text,
                    project_title=project_title,
                )
            st.session_state["selected_analysis_id"] = result["id"]
            st.success("Analysis complete! Opening results workspace...")
            st.switch_page("pages/5_Analysis_Results.py")
        except APIError as exc:
            st.error(f"Analysis failed: {exc.message}")
