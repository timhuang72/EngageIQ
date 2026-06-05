"""
saved.py — Saved / bookmarked opportunities page
"""

import streamlit as st
import sys, os
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

SOURCE_COLORS = {
    "github": ("#EAF3DE", "#3B6D11", "GitHub"),
    "reddit": ("#FAECE7", "#993C1D", "Reddit"),
    "hn":     ("#FAEEDA", "#854F0B", "HN"),
}


def show_saved():
    st.markdown("## Saved opportunities")
    st.caption("Your bookmarked items from the feed")

    saved = st.session_state.get("saved_opps", [])

    if not saved:
        st.info("Nothing saved yet. Hit 'Save' on any feed card to bookmark it here.")
        return

    st.markdown(f"**{len(saved)} saved**")
    st.markdown("---")

    for i, opp in enumerate(saved):
        source = opp.get("source", "")
        bg, text_color, label = SOURCE_COLORS.get(source, ("#F1EFE8", "#444441", source.upper()))

        with st.container():
            c1, c2 = st.columns([5, 1])
            with c1:
                st.markdown(
                    f"<span style='background:{bg};color:{text_color};padding:2px 8px;border-radius:99px;font-size:11px;font-weight:600'>{label}</span> "
                    f"<span style='font-size:13px;font-weight:500'>{opp.get('title', '')[:100]}</span>",
                    unsafe_allow_html=True
                )
                url = opp.get("url", "")
                if url:
                    st.markdown(f"[Open →]({url})")
            with c2:
                if st.button("Remove", key=f"remove_{i}"):
                    saved.pop(i)
                    st.session_state.saved_opps = saved
                    st.rerun()

        st.markdown("---")
