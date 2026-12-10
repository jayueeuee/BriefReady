"""Registration Page for BriefReady."""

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

setup_page("Register", layout="centered")

if is_authenticated():
    st.success("You are already signed in.")
    if st.button("Go to Dashboard", type="primary"):
        st.switch_page("pages/3_Dashboard.py")
    st.stop()

st.markdown("## Create your BriefReady Account")
st.caption("Start converting unclear client requests into structured project briefs.")

with st.form("register_form"):
    name = st.text_input("Full Name", placeholder="Alex Rivera")
    email = st.text_input("Work Email", placeholder="alex@studio.com")
    password = st.text_input("Password (minimum 8 characters)", type="password")
    confirm_password = st.text_input("Confirm Password", type="password")
    submitted = st.form_submit_button("Create Account", type="primary", use_container_width=True)

if submitted:
    if not name.strip() or not email.strip() or not password:
        st.error("All fields are required.")
    elif len(password) < 8:
        st.error("Password must be at least 8 characters long.")
    elif password != confirm_password:
        st.error("Passwords do not match.")
    else:
        try:
            with st.spinner("Creating account..."):
                client = BriefReadyAPIClient()
                token_data = client.register(name.strip(), email.strip(), password)
                set_auth_session(token_data)
            st.success("Account created! Redirecting to dashboard...")
            st.switch_page("pages/3_Dashboard.py")
        except APIError as exc:
            st.error(exc.message)

st.divider()
try:
    oauth_info = BriefReadyAPIClient().get_google_auth_url()
    if oauth_info.get("configured"):
        st.link_button(
            "Sign up with Google",
            url=f"{BACKEND_BASE_URL}/api/auth/google/login?redirect=true",
            use_container_width=True,
        )
except APIError as exc:
    st.caption(f"Google sign-up is unavailable: {exc.message}")

st.markdown("")
if st.button("Already have an account? Sign in", use_container_width=True):
    st.switch_page("pages/1_Login.py")
