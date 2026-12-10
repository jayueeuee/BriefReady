"""Dashboard Page for BriefReady."""

from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import streamlit as st

from frontend.components.cards import render_analysis_card, render_metric_card
from frontend.components.sidebar import setup_page
from frontend.services.api_client import APIError
from frontend.services.auth_client import get_api_client, require_auth

setup_page("Dashboard")
user = require_auth()
client = get_api_client()

head_col, cta_col = st.columns([4, 1.5])
with head_col:
    st.markdown(f"## Welcome back, {user.get('name', 'there')}")
    st.caption("Overview of your analyzed client requests and requirement clarity metrics.")
with cta_col:
    st.markdown("")
    if st.button("+ New Analysis", type="primary", use_container_width=True):
        st.switch_page("pages/4_New_Analysis.py")

try:
    with st.spinner("Loading dashboard metrics..."):
        stats = client.get_dashboard_stats()
except APIError as exc:
    st.error(f"Could not load dashboard: {exc.message}")
    st.stop()

k1, k2, k3, k4 = st.columns(4)
with k1:
    render_metric_card("Total Analyses", stats.get("total_analyses", 0), "#0F2744")
with k2:
    render_metric_card("Confirmed Items", stats.get("total_confirmed", 0), "#166534")
with k3:
    render_metric_card("Unclear Items", stats.get("total_unclear", 0), "#B45309")
with k4:
    render_metric_card("Missing Items", stats.get("total_missing", 0), "#B91C1C")

st.markdown('<div class="br-divider"></div>', unsafe_allow_html=True)

st.markdown("### Search & Filter Analyses")
f1, f2 = st.columns([3, 1.2])
with f1:
    search_query = st.text_input(
        "Search by project title, summary, or original request",
        placeholder="Search analyses...",
        label_visibility="collapsed",
    )
with f2:
    status_filter = st.selectbox(
        "Status",
        options=["all", "completed", "failed"],
        format_func=lambda x: f"Status: {x.title()}",
        label_visibility="collapsed",
    )

try:
    if search_query.strip() or status_filter != "all":
        analyses = client.list_analyses(search=search_query, status=status_filter)
        st.markdown(f"#### Matching Analyses ({len(analyses)})")
    else:
        analyses = stats.get("recent_analyses", [])
        st.markdown("#### Recent Analyses")
except APIError as exc:
    st.error(exc.message)
    analyses = []


def _delete_analysis(aid: int) -> None:
    try:
        client.delete_analysis(aid)
        st.success("Analysis deleted.")
        st.rerun()
    except APIError as exc:
        st.error(exc.message)


if not analyses:
    with st.container(border=True):
        st.markdown("#### No analyses yet")
        st.write(
            "Paste your first client chat or email request to generate a structured, "
            "evidence-backed project brief."
        )
        if st.button("Create Your First Analysis", type="primary"):
            st.switch_page("pages/4_New_Analysis.py")
else:
    for item in analyses:
        render_analysis_card(item, key_prefix="dash", on_delete=_delete_analysis)
