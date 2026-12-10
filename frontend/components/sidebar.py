"""SaaS sidebar navigation and session summary component."""

from pathlib import Path

import streamlit as st

from frontend.components.status_badges import load_custom_css
from frontend.services.api_client import APIError
from frontend.services.auth_client import clear_auth_session, get_api_client, is_authenticated

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"


def setup_page(page_title: str, layout: str = "wide") -> None:
    """Configure Streamlit page metadata, inject CSS, and render sidebar."""
    logo_path = ASSETS_DIR / "logo.png"
    st.set_page_config(
        page_title=f"{page_title} | BriefReady",
        page_icon=str(logo_path) if logo_path.exists() else ":material/description:",
        layout=layout,
        initial_sidebar_state="expanded",
    )
    load_custom_css()
    render_sidebar()


def render_sidebar() -> None:
    """Render BriefReady branding, navigation links, and account actions in the sidebar."""
    with st.sidebar:
        logo_path = ASSETS_DIR / "logo.png"
        if logo_path.exists():
            st.image(str(logo_path), width=170)
        else:
            st.markdown("### BriefReady")

        st.caption("Structured project briefs built from verified client messages.")
        st.divider()

        if is_authenticated():
            user = st.session_state["current_user"]
            st.markdown(f"**{user.get('name', 'User')}**")
            st.caption(user.get("email", ""))
            st.divider()

            st.page_link("app.py", label="Home", icon=":material/home:")
            st.page_link("pages/3_Dashboard.py", label="Dashboard", icon=":material/dashboard:")
            st.page_link("pages/4_New_Analysis.py", label="New Analysis", icon=":material/add_circle:")
            st.page_link("pages/5_Analysis_Results.py", label="Analysis Results", icon=":material/fact_check:")
            st.page_link("pages/6_Brief_Editor.py", label="Brief Editor", icon=":material/edit_document:")
            st.page_link("pages/7_History.py", label="Analysis History", icon=":material/history:")
            st.page_link("pages/8_Settings.py", label="Settings & Profile", icon=":material/settings:")

            st.divider()
            if st.button("Sign Out", use_container_width=True, key="sidebar_logout_btn"):
                try:
                    get_api_client().logout()
                except APIError:
                    pass
                clear_auth_session()
                st.switch_page("app.py")
        else:
            st.page_link("app.py", label="Home", icon=":material/home:")
            st.page_link("pages/1_Login.py", label="Login", icon=":material/login:")
            st.page_link("pages/2_Register.py", label="Register", icon=":material/person_add:")
            st.divider()
            st.info("Sign in or create an account to analyze client requests and export briefs.")
