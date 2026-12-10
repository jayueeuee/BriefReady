"""Session-state authentication helpers for Streamlit pages."""

import streamlit as st

from frontend.services.api_client import APIError, BriefReadyAPIClient


def init_auth_state() -> None:
    """Ensure authentication keys exist in Streamlit session state."""
    st.session_state.setdefault("access_token", None)
    st.session_state.setdefault("current_user", None)
    st.session_state.setdefault("selected_analysis_id", None)


def is_authenticated() -> bool:
    """Return True if a valid token and user object are active in session state."""
    init_auth_state()
    return bool(st.session_state.get("access_token") and st.session_state.get("current_user"))


def set_auth_session(token_response: dict) -> None:
    """Persist JWT token and user details in Streamlit session state."""
    st.session_state["access_token"] = token_response["access_token"]
    st.session_state["current_user"] = token_response["user"]


def clear_auth_session() -> None:
    """Clear authentication state on logout or token expiration."""
    st.session_state["access_token"] = None
    st.session_state["current_user"] = None
    st.session_state["selected_analysis_id"] = None


def get_api_client() -> BriefReadyAPIClient:
    """Return an API client bound to the current user's JWT token."""
    init_auth_state()
    return BriefReadyAPIClient(access_token=st.session_state.get("access_token"))


def require_auth() -> dict:
    """
    Protect private Streamlit pages.

    Redirects/halts rendering with a clear login prompt if unauthenticated.
    """
    init_auth_state()
    if not is_authenticated():
        st.warning("Please sign in to access this page.")
        col1, col2 = st.columns([1, 3])
        with col1:
            if st.button("Go to Login", type="primary", use_container_width=True):
                st.switch_page("pages/1_Login.py")
        with col2:
            if st.button("Create an Account", type="secondary"):
                st.switch_page("pages/2_Register.py")
        st.stop()
    return st.session_state["current_user"]


def handle_google_oauth_callback() -> None:
    """Process ?oauth_code= or ?oauth_error= query parameters returned by FastAPI OAuth callback."""
    init_auth_state()
    params = st.query_params
    oauth_error = params.get("oauth_error")
    if oauth_error:
        st.error(str(oauth_error))
        st.query_params.clear()
        return

    oauth_code = params.get("oauth_code")
    if oauth_code:
        try:
            client = BriefReadyAPIClient()
            token_data = client.exchange_google_code(str(oauth_code))
            set_auth_session(token_data)
            st.query_params.clear()
            st.success("Signed in with Google successfully.")
            st.switch_page("pages/3_Dashboard.py")
        except APIError as exc:
            st.query_params.clear()
            st.error(f"Google sign-in failed: {exc.message}")
