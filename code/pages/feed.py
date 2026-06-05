"""
feed.py — Main feed page with two-column card layout and modal detail view
"""

import streamlit as st
import sys, os, json, time
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
from utils.db import get_opportunity_count, save_opportunity
from pipeline.rank import rank_opportunities, explain_ranking
from pipeline.feedback import record_feedback, get_current_weights, get_improvement_stats
from pipeline.dedup import deduplicate_new_records
from pipeline.embed import embed_all_opportunities
from pipeline.rank import build_faiss_index
from utils.config_loader import get_scoring_weights

SOURCE_COLORS = {
    "github": ("#EAF3DE", "#3B6D11", "GitHub"),
    "reddit": ("#FAECE7", "#993C1D", "Reddit"),
    "hn":     ("#FAEEDA", "#854F0B", "HN"),
}


def show_feed():
    profile = st.session_state.profile
    profile_id = st.session_state.profile_id

    if "skipped_ids" not in st.session_state:
        st.session_state.skipped_ids = set()
    if "engaged_opps" not in st.session_state:
        st.session_state.engaged_opps = []
    # Top bar
    st.markdown("## Your feed")

    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("🔄 Refresh", use_container_width=True):
            st.session_state.ranked_opps = []
            st.session_state.skipped_ids = set()
            _run_pipeline(profile, profile_id)
            st.rerun()
    with col2:
        if st.button("📥 Export brief", use_container_width=True):
            _export_brief(profile, profile_id)
    with col3:
        filter_domain = st.selectbox(
        "Filter", ["All domains"] + profile.get("domains", []),
        label_visibility="collapsed"
        )
        

    # Metric cards
    stats = get_improvement_stats(profile_id)
    m1, m2, m3 = st.columns(3)
    with m1:
        count = get_opportunity_count()
        st.metric("Records in database", f"{count:,}")
    with m2:
        avg = stats.get("recent_avg_score", 0)
        early = stats.get("early_avg_score", 0)
        delta = f"+{avg - early:.1f}" if avg and early and avg > early else None
        st.metric("Avg score", f"{avg:.1f}" if avg else "—", delta=delta)
    with m3:
        st.metric("Engaged this session", stats.get("engage_count", 0))

    st.markdown("---")

    # Load ranked opportunities
    if not st.session_state.ranked_opps:
        with st.spinner("Finding your opportunities..."):
            _run_pipeline(profile, profile_id, silent=True)

    ranked = st.session_state.ranked_opps
    ranked = [(o, s) for o, s in ranked if o['id'] not in st.session_state.skipped_ids]
    # Apply domain filter
    if filter_domain != "All domains":
        ranked = [(o, s) for o, s in ranked if o.get("domain") == filter_domain]

    if not ranked:
        st.info("No opportunities found yet. Click Refresh to fetch from APIs, or run the data collection scripts first.")
        st.markdown("**Quick start:** Run `python code/pipeline/collect_all.py` from the project root.")
        return

    # Two-column card grid
    col1, col2 = st.columns(2)

    for i, (opp, score) in enumerate(ranked[:20]):
        col = col1 if i % 2 == 0 else col2
        with col:
            _render_card(opp, score, profile, profile_id, i)

    # Pipeline logs (hidden by default)
    st.markdown("---")
    with st.expander("🔧 Pipeline logs (demo mode)", expanded=False):
        if st.session_state.pipeline_logs:
            log_text = "\n".join(st.session_state.pipeline_logs)
            st.code(log_text, language=None)
        else:
            st.caption("Run a refresh to see pipeline logs here.")


def _render_card(opp: dict, score: float, profile: dict, profile_id: int, idx: int):
    """Render a single opportunity card"""
    source = opp.get("source", "")
    bg, text_color, label = SOURCE_COLORS.get(source, ("#F1EFE8", "#444441", source.upper()))

    score_color = "#085041" if score >= 8 else "#633806" if score >= 6 else "#993C1D"

    # Parse labels
    labels = opp.get("labels", "[]")
    if isinstance(labels, str):
        try: labels = json.loads(labels)
        except: labels = []

    with st.container():
        st.markdown(f"""
        <div style="border:1px solid #e0e0e0;border-radius:10px;padding:12px;margin-bottom:8px;background:white">
            <div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:6px">
                <span style="background:{bg};color:{text_color};padding:2px 8px;border-radius:99px;font-size:11px;font-weight:600">{label}</span>
                <span style="color:{score_color};font-size:18px;font-weight:700">{score:.1f}</span>
            </div>
            <div style="font-size:13px;font-weight:600;margin-bottom:6px;line-height:1.4">{opp.get('title', '')[:100]}</div>
            <div style="display:flex;gap:10px;font-size:11px;color:#888;margin-bottom:8px">
                <span>⏱ {_effort_label(opp)}</span>
                <span>💬 {opp.get('comments', 0)}</span>
                <span>📍 {opp.get('community', '')[:25]}</span>
            </div>
        </div>
        """, unsafe_allow_html=True)

        # Clickable title opens detail
        # Clickable title
        if st.button(opp.get('title', '')[:80], key=f"card_title_{opp['id']}", use_container_width=True):
            st.session_state[f"show_detail_{idx}"] = not st.session_state.get(f"show_detail_{idx}", False)
            st.rerun()

        # Action buttons
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            if st.button("Engage ✓", key=f"engage_{opp['id']}", use_container_width=True, type="primary"):
                record_feedback(profile_id, opp, "engage", score)
                if opp not in st.session_state.engaged_opps:
                    st.session_state.engaged_opps.append({**opp, "engaged_score": score})
                st.session_state.skipped_ids.add(opp['id'])
                # Don't clear ranked_opps — just filter in place
                st.rerun()
        with c2:
            if st.button("Save", key=f"save_{opp['id']}", use_container_width=True):
                record_feedback(profile_id, opp, "bookmark", score)
                _add_to_saved(opp)
                st.session_state.skipped_ids.add(opp['id'])
                st.rerun()
        with c3:
            if st.button("Skip", key=f"skip_{opp['id']}", use_container_width=True):
                record_feedback(profile_id, opp, "skip", score)
                st.session_state.skipped_ids.add(opp['id'])
                
                st.rerun()
        with c4:
            if st.button("Why?", key=f"why_{opp['id']}", use_container_width=True):
                st.session_state[f"show_detail_{idx}"] = not st.session_state.get(f"show_detail_{idx}", False)
                st.rerun()

        # Modal / detail expansion
        if st.session_state.get(f"show_detail_{idx}", False):
            _render_detail(opp, score, profile, profile_id)


def _render_detail(opp: dict, score: float, profile: dict, profile_id: int):
    """Render the detail panel for an opportunity"""
    with st.container():
        st.markdown(f"""
        <div style="background:#F8F7FF;border:1.5px solid #7F77DD;border-radius:10px;padding:14px;margin-bottom:10px">
            <div style="font-size:13px;font-weight:600;color:#3C3489;margin-bottom:10px">
                📊 Score breakdown — {opp.get('title', '')[:60]}
            </div>
        """, unsafe_allow_html=True)

        # Score breakdown
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            st.metric("Relevance", f"{opp.get('community_score', 0):.1f}")
        with c2:
            st.metric("Community", f"{opp.get('community_score', 0):.1f}")
        with c3:
            st.metric("Visibility", f"{opp.get('visibility_score', 0):.1f}")
        with c4:
            st.metric("Effort", _effort_label(opp))

        # Why text
        why = (
            f"Matches your {opp.get('domain', '')} interest. "
            f"Community health: {opp.get('community_score', 0):.1f}/10. "
            f"Visibility potential: {opp.get('visibility_score', 0):.1f}/10. "
            f"Estimated effort: {_effort_label(opp)} — "
            f"fits within your {profile.get('time_per_week', '')} hrs/week budget."
        )
        st.markdown(f"""<div class="why-box">{why}</div>""", unsafe_allow_html=True)

        # Suggested actions
        st.markdown("**Suggested actions:**")
        suggestions = _get_suggestions(opp)
        for s in suggestions:
            st.markdown(f"- {s}")

        # Link
        url = opp.get("url", "")
        if url:
            st.markdown(f"[Open in {opp.get('source', '').title()} →]({url})")

        st.markdown("</div>", unsafe_allow_html=True)


def _get_suggestions(opp: dict) -> list:
    """Generate contextual suggested actions based on source and content type"""
    source = opp.get("source", "")
    ctype = opp.get("content_type", "")

    if source == "github":
        if ctype == "issue":
            return [
                "Fork the repo and implement the fix or feature",
                "Comment on the issue to signal interest before starting",
                "Share your merged PR on LinkedIn for portfolio visibility",
            ]
        elif ctype == "discussion":
            return [
                "Share your experience or perspective in the discussion",
                "Ask a follow-up question to deepen the conversation",
                "Reference related resources or your own projects",
            ]
        else:
            return [
                "Star the repo to show support and track updates",
                "Open a well-researched issue with a clear proposal",
                "Check the contributing guide before submitting a PR",
            ]
    elif source == "reddit":
        return [
            "Leave a thoughtful comment sharing your experience",
            "Upvote quality responses to increase community health",
            "Cross-post to a related subreddit if highly relevant",
        ]
    else:  # HN
        return [
            "Reply to the thread with your perspective or a related project",
            "Ask a specific, insightful question to spark discussion",
            "Share a link to your relevant work if genuinely useful",
        ]


def _effort_label(opp: dict) -> str:
    effort = float(opp.get("effort_score", 5))
    if effort <= 3: return "Low"
    if effort <= 6: return "Medium"
    return "High"


def _add_to_saved(opp: dict):
    if "saved_opps" not in st.session_state:
        st.session_state.saved_opps = []
    if opp not in st.session_state.saved_opps:
        st.session_state.saved_opps.append(opp)


def _run_pipeline(profile: dict, profile_id: int, silent: bool = False):
    """Run the full pipeline: fetch → dedup → embed → rank"""
    logs = []

    def log(msg):
        logs.append(msg)
        st.session_state.pipeline_logs = logs

    if not silent:
        progress = st.progress(0, text="Starting pipeline...")

    log(f"[{_ts()}] Pipeline started for profile: {profile.get('name', 'User')}")

    # Stage 1: Check DB
    count = get_opportunity_count()
    log(f"[{_ts()}] Database has {count} records")
    if not silent: progress.progress(20, text=f"Database: {count:,} records loaded")

    # Stage 2: Dedup (on existing data)
    log(f"[{_ts()}] Running MinHash deduplication (threshold={0.8})...")
    if not silent: progress.progress(40, text="Deduplicating records...")
    from pipeline.dedup import deduplicate
    dedup_stats = deduplicate(log=False)
    log(f"[{_ts()}] Dedup complete: {dedup_stats.get('duplicates_removed', 0)} duplicates removed")

    # Stage 3: Embed any unembedded records
    log(f"[{_ts()}] Generating embeddings (MiniLM-L6-v2)...")
    if not silent: progress.progress(60, text="Generating embeddings...")
    embed_all_opportunities()
    log(f"[{_ts()}] Embeddings complete")

    # Stage 4: Build FAISS index
    log(f"[{_ts()}] Building FAISS index...")
    if not silent: progress.progress(75, text="Building FAISS index...")
    build_faiss_index()
    log(f"[{_ts()}] FAISS index ready")

    # Stage 5: Rank
    log(f"[{_ts()}] Ranking opportunities for {profile.get('name', 'User')}...")
    if not silent: progress.progress(90, text="Ranking opportunities...")
    rl_weights = get_current_weights(profile_id)
    ranked = rank_opportunities(profile, rl_weights=rl_weights, top_n=20)
    st.session_state.ranked_opps = ranked
    log(f"[{_ts()}] Ranking complete: {len(ranked)} opportunities surfaced")

    if not silent:
        progress.progress(100, text=f"Done! Found {len(ranked)} opportunities")
        time.sleep(0.5)
        progress.empty()

    st.session_state.pipeline_logs = logs
    st.rerun()


def _export_brief(profile: dict, profile_id: int):
    """Generate and offer PDF + CSV downloads"""
    from utils.export import generate_pdf, generate_csv
    from utils.trends import get_domain_activity, get_rising_opportunities
    from pipeline.feedback import get_improvement_stats

    ranked = st.session_state.ranked_opps
    ranked = [(o, s) for o, s in ranked if o['id'] not in st.session_state.skipped_ids]
    if not ranked:
        st.warning("No opportunities to export. Run a refresh first.")
        return

    trending = get_domain_activity()
    rising = [(r, 8.0) for r in get_rising_opportunities(profile, limit=5)]
    stats = get_improvement_stats(profile_id)

    # PDF
    pdf_bytes = generate_pdf(profile, ranked, trending, rising, stats)
    st.download_button(
        "📥 Download PDF brief",
        data=pdf_bytes,
        file_name=f"engageiq_brief_{profile.get('name', 'user')}.pdf",
        mime="application/pdf",
    )

    # CSV
    csv_str = generate_csv(ranked)
    st.download_button(
        "📥 Download CSV",
        data=csv_str,
        file_name=f"engageiq_opportunities_{profile.get('name', 'user')}.csv",
        mime="text/csv",
    )


def _ts():
    from datetime import datetime
    return datetime.utcnow().strftime("%H:%M:%S")
