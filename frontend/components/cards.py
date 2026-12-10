"""Metric cards and analysis list card components."""

from html import escape
from typing import Callable

import streamlit as st


def render_metric_card(label: str, value: int | str, accent_color: str = "#0F2744") -> None:
    """Render a clean KPI metric card."""
    st.markdown(
        f"""
        <div class="br-metric-card">
            <div class="br-metric-label">{escape(str(label))}</div>
            <div class="br-metric-value" style="color: {accent_color};">{escape(str(value))}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_analysis_card(
    item: dict,
    *,
    key_prefix: str,
    on_delete: Callable[[int], None],
) -> None:
    """Render an analysis summary card with open, edit, and confirmed delete actions."""
    aid = item["id"]
    title = escape(item.get("project_title") or f"Project Request #{aid}")
    summary = escape(item.get("summary") or "")
    created = str(item.get("created_at", ""))[:10]
    status = str(item.get("analysis_status", "completed")).title()
    counts = item.get("counts", {})

    with st.container(border=True):
        top_col, badge_col = st.columns([4, 2])
        with top_col:
            st.markdown(f"#### {title}")
            st.caption(f"Created: {created}  •  Status: {status}  •  Model: `{item.get('model_name', '')}`")
        with badge_col:
            st.markdown(
                f"""
                <div style="text-align:right; padding-top:0.25rem;">
                    <span class="br-badge br-badge-confirmed">{counts.get('confirmed', 0)} Confirmed</span>
                    <span class="br-badge br-badge-unclear">{counts.get('unclear', 0)} Unclear</span>
                    <span class="br-badge br-badge-missing">{counts.get('missing', 0)} Missing</span>
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.write(summary)

        confirm_key = f"{key_prefix}_confirm_del_{aid}"
        col1, col2, col3, col4 = st.columns([1.4, 1.4, 1.6, 3])
        with col1:
            if st.button("Open Results", key=f"{key_prefix}_open_{aid}", type="primary", use_container_width=True):
                st.session_state["selected_analysis_id"] = aid
                st.switch_page("pages/5_Analysis_Results.py")
        with col2:
            if st.button("Edit Brief", key=f"{key_prefix}_edit_{aid}", use_container_width=True):
                st.session_state["selected_analysis_id"] = aid
                st.switch_page("pages/6_Brief_Editor.py")
        with col3:
            if not st.session_state.get(confirm_key):
                if st.button("Delete", key=f"{key_prefix}_del_{aid}", use_container_width=True):
                    st.session_state[confirm_key] = True
                    st.rerun()
            else:
                c_yes, c_no = st.columns(2)
                with c_yes:
                    if st.button("Confirm", key=f"{key_prefix}_yes_{aid}", type="primary", use_container_width=True):
                        st.session_state[confirm_key] = False
                        on_delete(aid)
                with c_no:
                    if st.button("Cancel", key=f"{key_prefix}_no_{aid}", use_container_width=True):
                        st.session_state[confirm_key] = False
                        st.rerun()
