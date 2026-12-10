"""Settings, Profile, System Health, and Privacy Information Page."""

from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import streamlit as st

from frontend.components.sidebar import setup_page
from frontend.services.api_client import APIError
from frontend.services.auth_client import clear_auth_session, get_api_client, require_auth

setup_page("Settings & Profile")
user = require_auth()
client = get_api_client()

st.markdown("## Settings & Profile")
st.caption("Manage your profile, review privacy commitments, and inspect backend service health.")

col1, col2 = st.columns(2)

with col1:
    with st.container(border=True):
        st.markdown("### Account Profile")
        try:
            fresh_user = client.get_me()
            st.session_state["current_user"] = fresh_user
            user = fresh_user
        except APIError as exc:
            st.warning(f"Showing cached profile: {exc.message}")

        st.write(f"**Email:** {user.get('email', '')}")
        st.write(f"**Sign-In Provider:** `{user.get('auth_provider', 'local')}`")
        st.write(f"**Member Since:** {str(user.get('created_at', ''))[:10]}")

        with st.form("profile_update_form"):
            new_name = st.text_input("Display Name", value=user.get("name", ""))
            save_btn = st.form_submit_button("Update Profile", type="primary")

        if save_btn:
            if len(new_name.strip()) < 2:
                st.error("Display name must be at least 2 characters.")
            else:
                try:
                    updated = client.update_me(new_name.strip())
                    st.session_state["current_user"] = updated
                    st.success("Profile updated successfully.")
                    st.rerun()
                except APIError as exc:
                    st.error(exc.message)

        if st.button("Sign Out", type="secondary", use_container_width=True):
            try:
                client.logout()
            except APIError:
                pass
            clear_auth_session()
            st.switch_page("app.py")

with col2:
    with st.container(border=True):
        st.markdown("### Data Privacy & Security")
        st.write(
            "- **Strict Data Isolation:** Your analyses, briefs, and deliverables are scoped "
            "exclusively to your authenticated account."
        )
        st.write(
            "- **Zero Third-Party Sharing:** Client project request text is never sent to any "
            "external service except the configured AI inference provider required to "
            "perform your requested analysis."
        )
        st.write(
            "- **Evidence Integrity:** BriefReady verifies that every quoted phrase appears in "
            "your original request and never fabricates missing timelines, budgets, or scope."
        )

    with st.container(border=True):
        st.markdown("### Backend Service Status")
        try:
            health = client.health()
            st.success(f"API Status: {health.get('status', 'ok').upper()}")
            st.write(f"- **Database:** `{health.get('database', 'unknown')}`")
            st.write(f"- **AI Provider Configured:** `{health.get('ai_configured')}`")
            st.write(f"- **Google OAuth Configured:** `{health.get('google_oauth_configured')}`")
        except APIError as exc:
            st.error(f"Backend health check failed: {exc.message}")
