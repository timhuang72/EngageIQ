"""
db.py — Database schema and helper functions for EngageIQ
Creates and manages the SQLite database for all opportunities and user data
"""

import sqlite3
import json
import os
from datetime import datetime

DB_PATH = os.path.join(os.getcwd(), "data", "engageiq.db")


def get_connection():
    """Get a SQLite connection with row_factory for dict-like access"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create all tables if they don't exist"""
    conn = get_connection()
    c = conn.cursor()

    # Main opportunities table
    c.execute("""
        CREATE TABLE IF NOT EXISTS opportunities (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            source          TEXT NOT NULL,      -- github / reddit / hn
            content_type    TEXT NOT NULL,      -- issue / discussion / pr / post / story etc
            title           TEXT NOT NULL,
            body            TEXT,
            url             TEXT UNIQUE,
            domain          TEXT NOT NULL,
            author          TEXT,
            community       TEXT,               -- repo name or subreddit or HN
            stars           INTEGER DEFAULT 0,
            forks           INTEGER DEFAULT 0,
            comments        INTEGER DEFAULT 0,
            upvotes         INTEGER DEFAULT 0,
            labels          TEXT,               -- JSON array of labels/tags
            created_at      TEXT,               -- original post date
            collected_at    TEXT NOT NULL,      -- when we scraped it
            embedding       BLOB,               -- stored as numpy bytes
            embed_text      TEXT,               -- the text that was embedded
            -- Scoring signals (0-10)
            community_score REAL DEFAULT 0,
            visibility_score REAL DEFAULT 0,
            effort_score    REAL DEFAULT 0,
            momentum        REAL DEFAULT 0      -- week-over-week growth signal
        )
    """)

    # User profiles table
    c.execute("""
        CREATE TABLE IF NOT EXISTS profiles (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            name            TEXT NOT NULL,
            goal            TEXT NOT NULL,      -- portfolio / learn / community / trends
            engagement      TEXT NOT NULL,      -- contribute / read / discuss / observe
            skills          TEXT NOT NULL,      -- JSON array
            experience      TEXT NOT NULL,      -- beginner / intermediate / advanced / expert
            time_per_week   TEXT NOT NULL,      -- 1-2 / 3-5 / 5-10 / 10+
            platforms       TEXT NOT NULL,      -- JSON array with rank order
            domains         TEXT NOT NULL,      -- JSON array of up to 6
            top_domains     TEXT NOT NULL,      -- JSON array of up to 3
            created_at      TEXT NOT NULL,
            updated_at      TEXT NOT NULL
        )
    """)

    # User feedback table (feeds the RL loop)
    c.execute("""
        CREATE TABLE IF NOT EXISTS feedback (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            profile_id      INTEGER NOT NULL,
            opportunity_id  INTEGER NOT NULL,
            action          TEXT NOT NULL,      -- engage / skip / bookmark
            score_at_time   REAL,               -- what score the item had when shown
            created_at      TEXT NOT NULL,
            FOREIGN KEY (profile_id) REFERENCES profiles(id),
            FOREIGN KEY (opportunity_id) REFERENCES opportunities(id)
        )
    """)

    # RL weights table (stores learned weights per user)
    c.execute("""
        CREATE TABLE IF NOT EXISTS rl_weights (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            profile_id      INTEGER NOT NULL UNIQUE,
            relevance_w     REAL NOT NULL,
            community_w     REAL NOT NULL,
            visibility_w    REAL NOT NULL,
            effort_w        REAL NOT NULL,
            feedback_rounds INTEGER DEFAULT 0,
            updated_at      TEXT NOT NULL,
            FOREIGN KEY (profile_id) REFERENCES profiles(id)
        )
    """)

    conn.commit()
    conn.close()
    print(f"Database initialized at {DB_PATH}")


def get_opportunity_count():
    """Return total number of opportunities in the database"""
    conn = get_connection()
    count = conn.execute("SELECT COUNT(*) FROM opportunities").fetchone()[0]
    conn.close()
    return count


def get_opportunities_by_domain(domain, limit=100):
    """Fetch opportunities for a specific domain"""
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM opportunities WHERE domain = ? ORDER BY momentum DESC LIMIT ?",
        (domain, limit)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_all_opportunities(limit=None):
    """Fetch all opportunities — used for embedding and FAISS indexing"""
    conn = get_connection()
    query = "SELECT * FROM opportunities"
    if limit:
        query += f" LIMIT {limit}"
    rows = conn.execute(query).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def save_opportunity(opp: dict):
    """Insert or update an opportunity by URL"""
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        INSERT OR REPLACE INTO opportunities (
            source, content_type, title, body, url, domain, author,
            community, stars, forks, comments, upvotes, labels,
            created_at, collected_at, embed_text,
            community_score, visibility_score, effort_score, momentum
        ) VALUES (
            :source, :content_type, :title, :body, :url, :domain, :author,
            :community, :stars, :forks, :comments, :upvotes, :labels,
            :created_at, :collected_at, :embed_text,
            :community_score, :visibility_score, :effort_score, :momentum
        )
    """, {
        "source": opp.get("source"),
        "content_type": opp.get("content_type"),
        "title": opp.get("title"),
        "body": opp.get("body", ""),
        "url": opp.get("url"),
        "domain": opp.get("domain"),
        "author": opp.get("author", ""),
        "community": opp.get("community", ""),
        "stars": opp.get("stars", 0),
        "forks": opp.get("forks", 0),
        "comments": opp.get("comments", 0),
        "upvotes": opp.get("upvotes", 0),
        "labels": json.dumps(opp.get("labels", [])),
        "created_at": opp.get("created_at", ""),
        "collected_at": datetime.utcnow().isoformat(),
        "embed_text": opp.get("embed_text", ""),
        "community_score": opp.get("community_score", 0),
        "visibility_score": opp.get("visibility_score", 0),
        "effort_score": opp.get("effort_score", 0),
        "momentum": opp.get("momentum", 0),
    })
    conn.commit()
    conn.close()


def save_profile(profile: dict) -> int:
    """Insert a new user profile and return its ID"""
    conn = get_connection()
    c = conn.cursor()
    now = datetime.utcnow().isoformat()
    c.execute("""
        INSERT INTO profiles (
            name, goal, engagement, skills, experience,
            time_per_week, platforms, domains, top_domains,
            created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        profile["name"],
        profile["goal"],
        profile["engagement"],
        json.dumps(profile["skills"]),
        profile["experience"],
        profile["time_per_week"],
        json.dumps(profile["platforms"]),
        json.dumps(profile["domains"]),
        json.dumps(profile["top_domains"]),
        now, now
    ))
    profile_id = c.lastrowid
    conn.commit()
    conn.close()
    return profile_id


def save_feedback(profile_id: int, opportunity_id: int, action: str, score: float):
    """Record a user feedback action"""
    conn = get_connection()
    conn.execute("""
        INSERT INTO feedback (profile_id, opportunity_id, action, score_at_time, created_at)
        VALUES (?, ?, ?, ?, ?)
    """, (profile_id, opportunity_id, action, score, datetime.utcnow().isoformat()))
    conn.commit()
    conn.close()


def get_feedback_for_profile(profile_id: int):
    """Get all feedback actions for a profile"""
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM feedback WHERE profile_id = ? ORDER BY created_at DESC",
        (profile_id,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def save_rl_weights(profile_id: int, weights: dict, rounds: int):
    """Save or update RL weights for a profile"""
    conn = get_connection()
    conn.execute("""
        INSERT OR REPLACE INTO rl_weights
        (profile_id, relevance_w, community_w, visibility_w, effort_w, feedback_rounds, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        profile_id,
        weights["relevance"],
        weights["community"],
        weights["visibility"],
        weights["effort"],
        rounds,
        datetime.utcnow().isoformat()
    ))
    conn.commit()
    conn.close()


def get_rl_weights(profile_id: int):
    """Get current RL weights for a profile"""
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM rl_weights WHERE profile_id = ?", (profile_id,)
    ).fetchone()
    conn.close()
    if row:
        return dict(row)
    return None


if __name__ == "__main__":
    init_db()
