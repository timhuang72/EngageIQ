"""
app.py — EngageIQ main Streamlit entry point
Run: streamlit run app.py
"""

import streamlit as st
import sys
import os

sys.path.append(os.path.join(os.path.dirname(__file__), "code"))

from utils.db import init_db, get_opportunity_count
from utils.config_loader import load_config

# Page config
st.set_page_config(
    page_title="EngageIQ",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Initialize DB on first run
if "db_initialized" not in st.session_state:
    init_db()
    st.session_state.db_initialized = True
cfg = load_config()

# CSS overrides for cleaner look
st.markdown("""
<style>
    .main .block-container { padding-top: 1rem; padding-bottom: 1rem; }
    .stButton > button { border-radius: 8px; }
    div[data-testid="stSidebarNav"] { display: none; }
    .engage-badge { background: #EEEDFE; color: #3C3489; padding: 2px 10px; border-radius: 99px; font-size: 12px; }
    .score-high { color: #085041; font-weight: 600; }
    .score-med  { color: #633806; font-weight: 600; }
    .why-box { background: #F8F7FF; border-left: 3px solid #7F77DD; padding: 8px 12px; border-radius: 4px; font-size: 13px; }
    .pipeline-log { background: #1e1e1e; color: #d4d4d4; padding: 10px; border-radius: 6px; font-family: monospace; font-size: 12px; }
</style>
""", unsafe_allow_html=True)


def main():
    # Session state defaults
    if "profile" not in st.session_state:
        st.session_state.profile = None
    if "profile_id" not in st.session_state:
        st.session_state.profile_id = None
    if "page" not in st.session_state:
        st.session_state.page = "onboarding"
    if "ranked_opps" not in st.session_state:
        st.session_state.ranked_opps = []
    if "pipeline_logs" not in st.session_state:
        st.session_state.pipeline_logs = []

    # Route to correct page
    if st.session_state.profile is None:
        from pages.onboarding import show_onboarding
        show_onboarding()
    else:
        show_main_app()


def show_main_app():
    """Show the main app with sidebar navigation"""
    profile = st.session_state.profile
    record_count = get_opportunity_count()

    # Sidebar
    with st.sidebar:
        st.markdown(f"### ⚡ EngageIQ")
        st.markdown("---")

        page = st.radio(
            "Navigate",
            ["Feed", "Trends", "Engaged", "Saved", "Profile"],
            index=["Feed", "Trends", "Engaged", "Saved", "Profile"].index(
                st.session_state.get("page", "Feed")
            ),
            label_visibility="collapsed"
        )
        st.session_state.page = page

        st.markdown("---")
        st.markdown(f"**{profile.get('name', 'User')}**")
        st.caption(f"{profile.get('goal', '').replace('_', ' ').title()} · {profile.get('experience', '').title()}")
        st.caption(f"🟢 Live · {record_count:,} records")

        if st.button("Switch profile", use_container_width=True):
            st.session_state.profile = None
            st.session_state.profile_id = None
            st.session_state.ranked_opps = []
            st.rerun()

    # Page routing
    if page == "Feed":
        from pages.feed import show_feed
        show_feed()
    elif page == "Trends":
        from pages.trends import show_trends
        show_trends()
    elif page == "Engaged":
        from pages.engaged import show_engaged
        show_engaged()
    elif page == "Saved":
        from pages.saved import show_saved
        show_saved()
    elif page == "Profile":
        from pages.profile_page import show_profile
        show_profile()


if __name__ == "__main__":
    main()
