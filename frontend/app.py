"""BriefReady Home / Landing Page."""

import os
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from dotenv import load_dotenv
import streamlit as st

from backend.database.connection import initialize_database_from_schema
from frontend.components.sidebar import setup_page
from frontend.services.auth_client import handle_google_oauth_callback, is_authenticated

ENV_FILE = ROOT_DIR / ".env"
load_dotenv(ENV_FILE)

SQL_FILE = ROOT_DIR / os.getenv("SQL_FILE", "schema.sql")


@st.cache_resource
def initialize_database() -> dict:
    """Create the MySQL database and execute schema.sql tables on app startup."""
    return initialize_database_from_schema(SQL_FILE)


def render_database_status() -> dict:
    """Run startup database initialization and display connection status in the sidebar."""
    db_status = initialize_database()
    if db_status["success"]:
        st.sidebar.success("Database Connected")
    else:
        st.sidebar.error("Database Connection Failed")
        st.sidebar.caption(db_status["message"])
    return db_status


def main() -> None:
    """Render the BriefReady home page and initialize database schema."""
    setup_page("Home")
    handle_google_oauth_callback()
    render_database_status()

    st.markdown(
        """
        <div class="br-hero">
            <div class="br-hero-title">
                BriefReady: Turn Unstructured Client Messages into Verified Project Briefs
            </div>
            <p class="br-hero-sub">
                Built for developers, freelancers, and product teams. Paste a raw email or chat
                message to extract confirmed requirements with exact quotes, flag vague wording,
                spot missing decisions, and generate prioritized client follow-up questions.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if is_authenticated():
        c1, c2, c3 = st.columns([1.6, 1.4, 3])
        with c1:
            if st.button("Start Analyzing", type="primary", use_container_width=True):
                st.switch_page("pages/4_New_Analysis.py")
        with c2:
            if st.button("Open Dashboard", type="secondary", use_container_width=True):
                st.switch_page("pages/3_Dashboard.py")
    else:
        c1, c2, c3 = st.columns([1.2, 1.2, 3.6])
        with c1:
            if st.button("Login", type="primary", use_container_width=True):
                st.switch_page("pages/1_Login.py")
        with c2:
            if st.button("Register", type="secondary", use_container_width=True):
                st.switch_page("pages/2_Register.py")

    st.markdown("### Core Workflow Highlights")
    b1, b2, b3 = st.columns(3)
    with b1:
        st.markdown(
            """
            <div class="br-card">
                <h4>Quote-Verified Requirements</h4>
                <p>Confirmed and unclear items are matched back to exact text
                inside the client's original message.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with b2:
        st.markdown(
            """
            <div class="br-card">
                <h4>No Guessing on Missing Scope</h4>
                <p>Undefined timelines, budgets, page counts, and hosting choices
                stay marked as Missing or To be confirmed.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with b3:
        st.markdown(
            """
            <div class="br-card">
                <h4>Editable Briefs & Clean Exports</h4>
                <p>Update all 13 project brief sections, copy client questions,
                and download PDF, DOCX, or JSON files.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("### How It Works")
    s1, s2, s3 = st.columns(3)
    with s1:
        st.markdown(
            """
            <div class="br-surface-card">
                <div class="br-step-num">1</div>
                <h4>Paste Client Message</h4>
                <p>Drop in the email, Slack thread, or chat note exactly as
                the client sent it.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with s2:
        st.markdown(
            """
            <div class="br-surface-card">
                <div class="br-step-num">2</div>
                <h4>Review Scope & Gaps</h4>
                <p>Check Confirmed, Unclear, and Missing requirements alongside
                High, Medium, and Low priority questions.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with s3:
        st.markdown(
            """
            <div class="br-surface-card">
                <div class="br-step-num">3</div>
                <h4>Edit & Export</h4>
                <p>Refine the 13-section brief, track confirmed deliverables,
                and export to PDF, DOCX, or JSON.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )


main()
