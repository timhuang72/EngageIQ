"""
engaged.py — Engaged opportunities page
Shows all opportunities the user has engaged with
"""

import streamlit as st
import json
from datetime import datetime

SOURCE_COLORS = {
    "github": ("#EAF3DE", "#3B6D11", "GitHub"),
    "reddit": ("#FAECE7", "#993C1D", "Reddit"),
    "hn":     ("#FAEEDA", "#854F0B", "HN"),
}


def show_engaged():
    st.markdown("## Engaged opportunities")
    st.caption("Everything you've marked as engaged — your action history")

    engaged = st.session_state.get("engaged_opps", [])

    if not engaged:
        st.info("Nothing engaged yet. Go to your feed and click Engage on opportunities that interest you.")
        return

    st.markdown(f"**{len(engaged)} engaged**")
    st.markdown("---")

    for i, opp in enumerate(reversed(engaged)):
        source = opp.get("source", "")
        bg, text_color, label = SOURCE_COLORS.get(source, ("#F1EFE8", "#444441", source.upper()))
        score = opp.get("engaged_score", 0)

        with st.container():
            col1, col2 = st.columns([5, 1])
            with col1:
                st.markdown(
                    f"<span style='background:{bg};color:{text_color};padding:2px 8px;"
                    f"border-radius:99px;font-size:11px;font-weight:600'>{label}</span> "
                    f"<span style='font-size:13px;font-weight:500'>{opp.get('title', '')[:100]}</span>",
                    unsafe_allow_html=True
                )
                st.caption(
                    f"Score: {score:.1f} · "
                    f"{opp.get('domain', '')} · "
                    f"{opp.get('community', '')[:30]}"
                )
                url = opp.get("url", "")
                if url:
                    st.markdown(f"[Open →]({url})")
            with col2:
                score_color = "#085041" if score >= 8 else "#633806"
                st.markdown(
                    f"<div style='text-align:center;font-size:20px;font-weight:600;"
                    f"color:{score_color}'>{score:.1f}</div>",
                    unsafe_allow_html=True
                )

        st.markdown("---")

    # Summary stats
    if len(engaged) >= 3:
        st.markdown("### Your engagement patterns")
        
        # Domain breakdown
        domains = {}
        for opp in engaged:
            d = opp.get("domain", "Unknown")
            domains[d] = domains.get(d, 0) + 1
        
        top_domains = sorted(domains.items(), key=lambda x: x[1], reverse=True)[:3]
        
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Total engaged", len(engaged))
        with col2:
            avg = sum(o.get("engaged_score", 0) for o in engaged) / len(engaged)
            st.metric("Avg score", f"{avg:.1f}")
        with col3:
            st.metric("Top domain", top_domains[0][0] if top_domains else "—")