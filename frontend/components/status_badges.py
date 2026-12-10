"""CSS loader and status/priority badge HTML helpers."""

from html import escape
from pathlib import Path

import streamlit as st

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"


def load_custom_css() -> None:
    """Inject BriefReady's clean SaaS dashboard stylesheet into the Streamlit page."""
    css_path = ASSETS_DIR / "style.css"
    if css_path.exists():
        st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def status_badge_html(status: str) -> str:
    """Return a styled HTML pill badge for confirmed / unclear / missing statuses."""
    s = (status or "").strip().lower()
    if s == "confirmed":
        return '<span class="br-badge br-badge-confirmed">✓ Confirmed</span>'
    if s == "unclear":
        return '<span class="br-badge br-badge-unclear">! Unclear</span>'
    if s == "missing":
        return '<span class="br-badge br-badge-missing">✕ Missing</span>'
    return f'<span class="br-badge br-badge-neutral">{escape(s.title() or "Unknown")}</span>'


def priority_badge_html(priority: str) -> str:
    """Return a styled HTML pill badge for High / Medium / Low priorities."""
    p = (priority or "").strip().lower()
    if p == "high":
        return '<span class="br-badge br-badge-missing">High Priority</span>'
    if p == "medium":
        return '<span class="br-badge br-badge-unclear">Medium Priority</span>'
    if p == "low":
        return '<span class="br-badge br-badge-neutral">Low Priority</span>'
    return f'<span class="br-badge br-badge-neutral">{escape(p.title())}</span>'
