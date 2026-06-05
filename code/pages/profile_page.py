"""
profile_page.py — View and edit your profile
"""

import streamlit as st
import sys, os, json
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
from pipeline.feedback import get_improvement_stats, get_current_weights


def show_profile():
    profile = st.session_state.profile
    profile_id = st.session_state.profile_id

    st.markdown("## Your profile")
    st.caption("Your preferences and learning stats")
    st.markdown("---")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("### Profile settings")
        skills = profile.get("skills", [])
        if isinstance(skills, str):
            try: skills = json.loads(skills)
            except: skills = [skills]

        top_domains = profile.get("top_domains", [])
        if isinstance(top_domains, str):
            try: top_domains = json.loads(top_domains)
            except: top_domains = [top_domains]

        platforms = profile.get("platforms", [])
        if isinstance(platforms, str):
            try: platforms = json.loads(platforms)
            except: platforms = [platforms]

        st.markdown(f"**Name:** {profile.get('name', '')}")
        st.markdown(f"**Goal:** {profile.get('goal', '').replace('_', ' ').title()}")
        st.markdown(f"**Engagement style:** {profile.get('engagement', '').title()}")
        st.markdown(f"**Experience:** {profile.get('experience', '').title()}")
        st.markdown(f"**Time/week:** {profile.get('time_per_week', '')} hrs")
        st.markdown(f"**Skills:** {', '.join(skills)}")
        st.markdown(f"**Platforms:** {', '.join(platforms)}")
        st.markdown(f"**Top domains:** {', '.join(top_domains) if top_domains else 'All equal'}")

        if st.button("Edit profile (restart wizard)", use_container_width=True):
            st.session_state.profile = None
            st.session_state.profile_id = None
            st.session_state.ranked_opps = []
            st.rerun()

    with col2:
        st.markdown("### Learning stats")
        stats = get_improvement_stats(profile_id)

        rounds = stats.get("rounds", 0)
        st.metric("Feedback rounds", rounds)

        if rounds >= 5:
            early = stats.get("early_avg_score", 0)
            recent = stats.get("recent_avg_score", 0)
            improvement = stats.get("improvement", 0)
            col_a, col_b = st.columns(2)
            with col_a:
                st.metric("Early avg score", f"{early:.1f}")
            with col_b:
                st.metric("Recent avg score", f"{recent:.1f}", delta=f"{improvement:+.2f}")

            if improvement > 0:
                st.success(f"✓ Your recommendations improved by {improvement:.2f} points over {rounds} rounds")
            else:
                st.info("Keep engaging and skipping to improve your recommendations")
        else:
            st.info(f"Engage with {5 - rounds} more opportunities to see your improvement stats")

        st.markdown("### Current scoring weights")
        st.caption("Adjusted by your RL feedback loop")
        weights = get_current_weights(profile_id)
        if weights:
            for factor, value in weights.items():
                st.markdown(
                    f"<div style='display:flex;align-items:center;gap:8px;margin-bottom:4px'>"
                    f"<span style='width:100px;font-size:12px'>{factor.title()}</span>"
                    f"<div style='flex:1;background:#f0f0f0;border-radius:99px;height:8px'>"
                    f"<div style='background:#7F77DD;width:{value*100:.0f}%;height:8px;border-radius:99px'></div></div>"
                    f"<span style='font-size:11px;color:#666'>{value*100:.0f}%</span></div>",
                    unsafe_allow_html=True
                )
        else:
            st.caption("No weight data yet — engage with opportunities to start learning")
