"""Login Page for BriefReady."""

from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import streamlit as st

from frontend.components.sidebar import setup_page
from frontend.config import BACKEND_BASE_URL
from frontend.services.api_client import APIError, BriefReadyAPIClient
from frontend.services.auth_client import is_authenticated, set_auth_session

setup_page("Login", layout="centered")

if is_authenticated():
    st.success("You are already signed in.")
    if st.button("Go to Dashboard", type="primary"):
        st.switch_page("pages/3_Dashboard.py")
    st.stop()

st.markdown("## Sign in to BriefReady")
st.caption("Access your saved analyses, editable project briefs, and exports.")

with st.form("login_form"):
    email = st.text_input("Email Address", placeholder="you@company.com")
    password = st.text_input("Password", type="password")
    submitted = st.form_submit_button("Sign In", type="primary", use_container_width=True)

if submitted:
    if not email.strip() or not password:
        st.error("Please enter both your email address and password.")
    else:
        try:
            with st.spinner("Signing in..."):
                client = BriefReadyAPIClient()
                token_data = client.login(email.strip(), password)
                set_auth_session(token_data)
            st.success("Signed in successfully.")
            st.switch_page("pages/3_Dashboard.py")
        except APIError as exc:
            st.error(exc.message)

st.divider()
st.markdown("#### Or continue with Google")
try:
    oauth_info = BriefReadyAPIClient().get_google_auth_url()
    if oauth_info.get("configured"):
        st.link_button(
            "Sign in with Google",
            url=f"{BACKEND_BASE_URL}/api/auth/google/login?redirect=true",
            use_container_width=True,
        )
except APIError as exc:
    st.caption(f"Google sign-in is unavailable: {exc.message}")

st.markdown("")
if st.button("Don't have an account? Register here", use_container_width=True):
    st.switch_page("pages/2_Register.py")
