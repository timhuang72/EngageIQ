"""
trends.py (page) — Trends and batch analytics page
"""

import streamlit as st
from utils.db import get_opportunity_count
import sys, os, json
import plotly.graph_objects as go
import plotly.express as px
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
from utils.trends import (
    get_domain_activity, get_top_communities,
    get_volume_over_time, get_personal_engagement_history
)

SOURCE_COLORS = {"github": "#1D9E75", "reddit": "#D85A30", "hn": "#EF9F27"}
STATUS_COLORS = {"rising": "#1D9E75", "active": "#7F77DD", "steady": "#EF9F27"}


def show_trends():
    profile = st.session_state.profile
    profile_id = st.session_state.profile_id

    col_title, col_filter = st.columns([3, 1])
    with col_title:
        st.markdown("## Trends")
        st.caption(f"Aggregate insights across all {get_opportunity_count():,} records in your dataset")
    with col_filter:
        timeframe = st.selectbox("Timeframe", ["This week", "Last 2 weeks", "Last month"], label_visibility="collapsed")

    st.markdown("---")

    # --- Row 1: Domain Activity + Top Communities ---
    col_left, col_right = st.columns(2)

    with col_left:
        st.markdown("### Domain activity this week")
        st.caption("Week-over-week change in post/issue volume")
        domain_data = get_domain_activity()

        top_domains = profile.get("top_domains", [])
        if isinstance(top_domains, str):
            try: top_domains = json.loads(top_domains)
            except: top_domains = []

        for item in domain_data[:10]:
            domain = item["domain"]
            change = item["change_pct"]
            count = item["count"]
            is_top = domain in top_domains

            bar_color = "#7F77DD" if is_top else ("#1D9E75" if change >= 0 else "#E24B4A")
            arrow = "↑" if change >= 0 else "↓"
            star = " ★" if is_top else ""

            col_name, col_bar, col_pct = st.columns([3, 4, 1])
            with col_name:
                st.markdown(
                    f"<span style='font-size:12px;font-weight:{'600' if is_top else '400'};color:{'#3C3489' if is_top else 'inherit'}'>{domain}{star}</span>",
                    unsafe_allow_html=True
                )
            with col_bar:
                pct_width = min(abs(change) / 50 * 100, 100)
                st.markdown(
                    f"<div style='background:#f0f0f0;border-radius:99px;height:8px;margin-top:6px'>"
                    f"<div style='background:{bar_color};width:{pct_width}%;height:8px;border-radius:99px'></div></div>",
                    unsafe_allow_html=True
                )
            with col_pct:
                color = "#1D9E75" if change >= 0 else "#E24B4A"
                st.markdown(f"<span style='font-size:11px;color:{color}'>{arrow}{abs(change):.0f}%</span>", unsafe_allow_html=True)

        st.caption("★ = your top domains")

    with col_right:
        st.markdown("### Top communities this week")
        st.caption("Most active repos, subreddits, and HN threads")
        communities = get_top_communities(limit=8)

        for item in communities:
            source = item["source"]
            status = item["status"]
            src_color = SOURCE_COLORS.get(source, "#888")
            status_color = STATUS_COLORS.get(status, "#888")

            with st.container():
                c1, c2 = st.columns([4, 1])
                with c1:
                    st.markdown(
                        f"<span style='background:{src_color}22;color:{src_color};padding:1px 6px;border-radius:4px;font-size:10px;font-weight:600'>{source.upper()}</span> "
                        f"<span style='font-size:13px;font-weight:500'>{item['community'][:35]}</span>",
                        unsafe_allow_html=True
                    )
                    st.caption(f"{item['count']} items · health {item['avg_community_score']:.1f}/10")
                with c2:
                    st.markdown(
                        f"<span style='background:{status_color}22;color:{status_color};padding:2px 8px;border-radius:99px;font-size:10px'>{status}</span>",
                        unsafe_allow_html=True
                    )

    st.markdown("---")

    # --- Row 2: Volume over time + Personal history ---
    col_left2, col_right2 = st.columns(2)

    with col_left2:
        st.markdown("### Engagement volume — last 8 weeks")
        st.caption("Total opportunities across all 15 domains and 2 sources")
        volume_data = get_volume_over_time(weeks=8)

        labels = [v["week_label"] for v in volume_data]
        counts = [v["count"] for v in volume_data]
        colors = ["#7F77DD" if v["is_current"] else "#CECBF6" for v in volume_data]

        fig = go.Figure(go.Bar(
            x=labels, y=counts,
            marker_color=colors,
            text=counts,
            textposition="outside",
            textfont=dict(size=10),
        ))
        fig.update_layout(
            height=220,
            margin=dict(l=0, r=0, t=10, b=0),
            showlegend=False,
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)",
            yaxis=dict(showgrid=True, gridcolor="#f0f0f0", showticklabels=False),
            xaxis=dict(showgrid=False),
        )
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

        if counts:
            current = counts[-1]
            previous = counts[-2] if len(counts) > 1 else 0
            change = current - previous
            arrow = "↑" if change >= 0 else "↓"
            color = "#1D9E75" if change >= 0 else "#E24B4A"
            total = sum(counts)
            st.markdown(
                f"<span style='color:{color}'>{arrow} {abs(change)} vs last week</span> · {total:,} total",
                unsafe_allow_html=True
            )

    with col_right2:
        st.markdown("### Your engagement history")
        st.caption("How your feed quality has improved over time")

        history = get_personal_engagement_history(profile_id)
        weekly = history.get("weekly_counts", [])
        top_domains_hist = history.get("top_domains", [])

        if weekly:
            wlabels = [w["week"] for w in weekly]
            wcounts = [w["count"] for w in weekly]

            fig2 = go.Figure(go.Scatter(
                x=wlabels, y=wcounts,
                mode="lines+markers",
                line=dict(color="#7F77DD", width=2),
                marker=dict(color="#7F77DD", size=6),
                fill="tozeroy",
                fillcolor="rgba(127,119,221,0.1)"
            ))
            fig2.update_layout(
                height=140,
                margin=dict(l=0, r=0, t=5, b=0),
                showlegend=False,
                plot_bgcolor="rgba(0,0,0,0)",
                paper_bgcolor="rgba(0,0,0,0)",
                yaxis=dict(showgrid=True, gridcolor="#f0f0f0"),
                xaxis=dict(showgrid=False),
            )
            st.plotly_chart(fig2, use_container_width=True, config={"displayModeBar": False})
        else:
            st.info("Engage with opportunities to build your history")

        if top_domains_hist:
            st.markdown("**Your most engaged domains:**")
            for item in top_domains_hist[:4]:
                c1, c2 = st.columns([3, 1])
                with c1:
                    pct = min(item["count"] / max(top_domains_hist[0]["count"], 1) * 100, 100)
                    st.markdown(
                        f"<div style='font-size:12px;margin-bottom:2px'>{item['domain']}</div>"
                        f"<div style='background:#f0f0f0;border-radius:99px;height:5px'>"
                        f"<div style='background:#7F77DD;width:{pct:.0f}%;height:5px;border-radius:99px'></div></div>",
                        unsafe_allow_html=True
                    )
                with c2:
                    st.caption(f"{item['count']} ✓")
