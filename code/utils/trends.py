"""
trends.py — Batch analytics and trend detection
BAX-423 Technique: Streaming + Batch processing
Computes aggregate insights across the full 12,000 record dataset
"""

import sys
import os
import json
from datetime import datetime, timedelta
import sqlite3
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
from utils.db import get_connection
from utils.config_loader import load_config

cfg = load_config()
DOMAINS = cfg.get("domains", [])


def get_domain_activity(days_current: int = 7, days_previous: int = 14) -> list:
    """
    Compute domain activity: record count this week vs last week
    Returns list of {domain, count, prev_count, change_pct} sorted by change_pct desc
    """
    conn = get_connection()
    now = datetime.utcnow()
    week_start = (now - timedelta(days=days_current)).isoformat()
    prev_start = (now - timedelta(days=days_previous)).isoformat()

    results = []
    for domain in DOMAINS:
        # Current week count
        curr = conn.execute(
            "SELECT COUNT(*) FROM opportunities WHERE domain = ? AND collected_at >= ?",
            (domain, week_start)
        ).fetchone()[0]

        # Previous week count
        prev = conn.execute(
            "SELECT COUNT(*) FROM opportunities WHERE domain = ? AND collected_at >= ? AND collected_at < ?",
            (domain, prev_start, week_start)
        ).fetchone()[0]

        change_pct = ((curr - prev) / max(prev, 1)) * 100 if prev > 0 else 0

        results.append({
            "domain": domain,
            "count": curr,
            "prev_count": prev,
            "change_pct": round(change_pct, 1),
        })

    conn.close()
    results.sort(key=lambda x: x["change_pct"], reverse=True)
    return results


def get_top_communities(limit: int = 10) -> list:
    """
    Get most active communities (repos/subreddits/HN) by recent activity
    Returns list of {community, source, count, avg_score, status}
    """
    conn = get_connection()
    week_start = (datetime.utcnow() - timedelta(days=7)).isoformat()

    rows = conn.execute("""
        SELECT community, source,
               COUNT(*) as count,
               AVG(community_score) as avg_community,
               AVG(visibility_score) as avg_visibility,
               AVG(momentum) as avg_momentum
        FROM opportunities
        WHERE collected_at >= ? AND community != ''
        GROUP BY community, source
        ORDER BY avg_momentum DESC, count DESC
        LIMIT ?
    """, (week_start, limit)).fetchall()
    conn.close()

    results = []
    for row in rows:
        momentum = float(row["avg_momentum"] or 0)
        status = "rising" if momentum > 7 else "active" if momentum > 4 else "steady"
        results.append({
            "community": row["community"],
            "source": row["source"],
            "count": row["count"],
            "avg_community_score": round(float(row["avg_community"] or 0), 1),
            "avg_visibility_score": round(float(row["avg_visibility"] or 0), 1),
            "momentum": round(momentum, 1),
            "status": status,
        })
    return results


def get_volume_over_time(weeks: int = 8) -> list:
    """
    Get total opportunity volume per week for the last N weeks
    Returns list of {week_label, count, is_current}
    """
    conn = get_connection()
    now = datetime.utcnow()
    results = []

    for i in range(weeks, 0, -1):
        week_end = now - timedelta(weeks=i - 1)
        week_start = now - timedelta(weeks=i)
        count = conn.execute(
            "SELECT COUNT(*) FROM opportunities WHERE collected_at >= ? AND collected_at < ?",
            (week_start.isoformat(), week_end.isoformat())
        ).fetchone()[0]
        results.append({
            "week_label": f"W{weeks - i + 1}",
            "week_start": week_start.strftime("%b %d"),
            "count": count,
            "is_current": i == 1,
        })

    conn.close()
    return results


def get_rising_opportunities(profile: dict = None, limit: int = 10) -> list:
    """
    Find rising opportunities: high momentum, low comment count (low competition)
    Optionally filtered by user's domains
    """
    conn = get_connection()
    week_start = (datetime.utcnow() - timedelta(days=3)).isoformat()

    query = """
        SELECT * FROM opportunities
        WHERE collected_at >= ?
        AND momentum >= 6
        AND comments <= 10
        ORDER BY momentum DESC, visibility_score DESC
        LIMIT ?
    """
    params = [week_start, limit * 2]

    # Filter by user domains if profile provided
    if profile:
        domains = profile.get("domains", [])
        if isinstance(domains, str):
            try: domains = json.loads(domains)
            except: domains = []
        if domains:
            placeholders = ",".join("?" * len(domains))
            query = f"""
                SELECT * FROM opportunities
                WHERE collected_at >= ?
                AND momentum >= 6
                AND comments <= 10
                AND domain IN ({placeholders})
                ORDER BY momentum DESC, visibility_score DESC
                LIMIT ?
            """
            params = [week_start] + domains + [limit * 2]

    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in rows[:limit]]


def get_personal_engagement_history(profile_id: int) -> dict:
    """
    Get personal engagement stats for the Trends page
    """
    conn = get_connection()

    # Weekly engagement counts for last 8 weeks
    now = datetime.utcnow()
    weekly = []
    for i in range(8, 0, -1):
        week_end = now - timedelta(weeks=i - 1)
        week_start = now - timedelta(weeks=i)
        count = conn.execute(
            "SELECT COUNT(*) FROM feedback WHERE profile_id = ? AND created_at >= ? AND created_at < ? AND action = 'engage'",
            (profile_id, week_start.isoformat(), week_end.isoformat())
        ).fetchone()[0]
        weekly.append({"week": f"W{8 - i + 1}", "count": count})

    # Top domains engaged with
    domain_rows = conn.execute("""
        SELECT o.domain, COUNT(*) as cnt
        FROM feedback f
        JOIN opportunities o ON f.opportunity_id = o.id
        WHERE f.profile_id = ? AND f.action = 'engage'
        GROUP BY o.domain
        ORDER BY cnt DESC
        LIMIT 5
    """, (profile_id,)).fetchall()

    conn.close()
    return {
        "weekly_counts": weekly,
        "top_domains": [{"domain": r["domain"], "count": r["cnt"]} for r in domain_rows],
    }
