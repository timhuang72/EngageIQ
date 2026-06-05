"""
collect_hn.py — Collects Ask HN, Show HN, and top stories from Hacker News
Targets all 15 BAX-423 domains via keyword matching
Run: python collect_hn.py
"""

import os
import json
import time
import requests
from datetime import datetime
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
from utils.db import save_opportunity, init_db
from utils.config_loader import load_config

cfg = load_config()
DELAY = cfg.get("request_delay_seconds", 1.0)
HN_BASE = "https://hacker-news.firebaseio.com/v0"

# Keywords per domain for classifying HN stories
DOMAIN_KEYWORDS = {
    "Machine Learning":             ["machine learning", "deep learning", "pytorch", "tensorflow", "neural"],
    "DevOps/K8s":                   ["kubernetes", "k8s", "devops", "terraform", "docker", "ci/cd"],
    "Trending Open-Source":         ["open source", "github", "open-source", "oss"],
    "Developer Tools":              ["developer tool", "cli", "editor", "terminal", "vscode", "vim"],
    "Cybersecurity":                ["security", "vulnerability", "hack", "ctf", "exploit", "privacy"],
    "Frontend (React/Web)":         ["react", "css", "frontend", "javascript", "typescript", "web"],
    "B2B SaaS":                     ["saas", "startup", "revenue", "mrr", "stripe", "api"],
    "Blockchain":                   ["blockchain", "ethereum", "web3", "crypto", "nft", "defi"],
    "Python Data Eng":              ["python", "pandas", "spark", "airflow", "data pipeline", "dbt"],
    "GameDev (C++)":                ["game", "unity", "unreal", "c++", "graphics", "opengl"],
    "AI Research":                  ["llm", "gpt", "transformer", "hugging face", "nlp", "diffusion"],
    "Embedded Systems (C/RTOS)":    ["embedded", "rtos", "firmware", "arduino", "raspberry", "microcontroller"],
    "Cloud APIs":                   ["aws", "gcp", "azure", "cloud", "serverless", "lambda"],
    "Mobile Dev (iOS/Flutter)":     ["flutter", "ios", "android", "swift", "kotlin", "mobile"],
    "Beginner Coding":              ["beginner", "learn to code", "first project", "tutorial", "getting started"],
}


def classify_domain(title: str, text: str) -> str:
    """Classify a story into a domain based on keyword matching"""
    combined = (title + " " + (text or "")).lower()
    for domain, keywords in DOMAIN_KEYWORDS.items():
        if any(kw in combined for kw in keywords):
            return domain
    return "Developer Tools"  # default domain


def fetch_story(story_id: int) -> dict:
    """Fetch a single HN story by ID"""
    try:
        resp = requests.get(f"{HN_BASE}/item/{story_id}.json", timeout=5)
        if resp.status_code == 200:
            return resp.json() or {}
    except:
        pass
    return {}


def score_community(story: dict) -> float:
    score = 0
    points = story.get("score", 0)
    comments = story.get("descendants", 0)
    age_hours = (time.time() - story.get("time", time.time())) / 3600

    score += min(points / 100, 4)
    score += min(comments / 30, 3)
    if age_hours < 6: score += 3
    elif age_hours < 24: score += 2
    elif age_hours < 72: score += 1

    return min(score, 10.0)


def score_visibility(points: int) -> float:
    if points > 500: return 10.0
    if points > 200: return 8.0
    if points > 100: return 6.0
    if points > 50:  return 4.0
    if points > 10:  return 2.0
    return 1.0


def build_embed_text(title: str, story_type: str, text: str, max_chars: int = 200) -> str:
    parts = [p for p in [title, story_type, (text or "")[:max_chars]] if p]
    return " | ".join(parts)


def collect_ask_show_hn(limit: int = 2000) -> list:
    """Collect Ask HN and Show HN stories"""
    results = []
    try:
        # Get top 500 Ask HN and Show HN stories
        ask_ids = requests.get(f"{HN_BASE}/askstories.json", timeout=10).json() or []
        show_ids = requests.get(f"{HN_BASE}/showstories.json", timeout=10).json() or []

        all_ids = ask_ids[:limit // 2] + show_ids[:limit // 2]

        for i, story_id in enumerate(all_ids):
            story = fetch_story(story_id)
            if not story or story.get("type") != "story":
                continue

            title = story.get("title", "")
            text = story.get("text", "") or ""
            ctype = "ask_hn" if title.startswith("Ask HN") else "show_hn"
            domain = classify_domain(title, text)

            opp = {
                "source": "hn",
                "content_type": ctype,
                "title": title,
                "body": text[:500],
                "url": story.get("url") or f"https://news.ycombinator.com/item?id={story_id}",
                "domain": domain,
                "author": story.get("by", ""),
                "community": "Hacker News",
                "stars": 0,
                "forks": 0,
                "comments": story.get("descendants", 0),
                "upvotes": story.get("score", 0),
                "labels": json.dumps([ctype]),
                "created_at": datetime.utcfromtimestamp(story.get("time", 0)).isoformat(),
                "embed_text": build_embed_text(title, ctype, text),
                "community_score": score_community(story),
                "visibility_score": score_visibility(story.get("score", 0)),
                "effort_score": 3.0,  # HN discussions are generally low effort to engage with
                "momentum": min(story.get("score", 0) / 50, 10.0),
            }
            results.append(opp)

            if i % 50 == 0:
                print(f"  HN Ask/Show: {i}/{len(all_ids)} fetched")
            time.sleep(DELAY * 0.5)

    except Exception as e:
        print(f"Error collecting Ask/Show HN: {e}")

    return results


def collect_top_stories(limit: int = 1000) -> list:
    """Collect top/best HN stories"""
    results = []
    try:
        top_ids = requests.get(f"{HN_BASE}/topstories.json", timeout=10).json() or []
        best_ids = requests.get(f"{HN_BASE}/beststories.json", timeout=10).json() or []
        all_ids = list(set(top_ids[:limit // 2] + best_ids[:limit // 2]))

        for i, story_id in enumerate(all_ids[:limit]):
            story = fetch_story(story_id)
            if not story or story.get("type") != "story":
                continue

            title = story.get("title", "")
            text = story.get("text", "") or ""
            domain = classify_domain(title, text)

            opp = {
                "source": "hn",
                "content_type": "top_story",
                "title": title,
                "body": text[:500],
                "url": story.get("url") or f"https://news.ycombinator.com/item?id={story_id}",
                "domain": domain,
                "author": story.get("by", ""),
                "community": "Hacker News",
                "stars": 0,
                "forks": 0,
                "comments": story.get("descendants", 0),
                "upvotes": story.get("score", 0),
                "labels": json.dumps(["top_story"]),
                "created_at": datetime.utcfromtimestamp(story.get("time", 0)).isoformat(),
                "embed_text": build_embed_text(title, "top story", text),
                "community_score": score_community(story),
                "visibility_score": score_visibility(story.get("score", 0)),
                "effort_score": 4.0,
                "momentum": min(story.get("score", 0) / 50, 10.0),
            }
            results.append(opp)

            if i % 50 == 0:
                print(f"  HN Top: {i}/{limit} fetched")
            time.sleep(DELAY * 0.5)

    except Exception as e:
        print(f"Error collecting top HN stories: {e}")

    return results

def collect_category(category: str, limit: int = 500) -> list:
    """Collect stories from a specific HN category endpoint"""
    results = []
    try:
        ids = requests.get(
            f"{HN_BASE}/{category}.json", timeout=10
        ).json() or []

        for i, story_id in enumerate(ids[:limit]):
            story = fetch_story(story_id)
            if not story or story.get("type") != "story":
                continue

            title = story.get("title", "")
            text = story.get("text", "") or ""
            domain = classify_domain(title, text)

            opp = {
                "source": "hn",
                "content_type": category.replace("stories", ""),
                "title": title,
                "body": text[:500],
                "url": story.get("url") or f"https://news.ycombinator.com/item?id={story_id}",
                "domain": domain,
                "author": story.get("by", ""),
                "community": "Hacker News",
                "stars": 0,
                "forks": 0,
                "comments": story.get("descendants", 0),
                "upvotes": story.get("score", 0),
                "labels": json.dumps([category]),
                "created_at": datetime.utcfromtimestamp(story.get("time", 0)).isoformat(),
                "embed_text": build_embed_text(title, category, text),
                "community_score": score_community(story),
                "visibility_score": score_visibility(story.get("score", 0)),
                "effort_score": 3.0,
                "momentum": min(story.get("score", 0) / 50, 10.0),
            }
            results.append(opp)

            if i % 50 == 0:
                print(f"  HN {category}: {i}/{limit} fetched")
            time.sleep(DELAY * 0.5)

    except Exception as e:
        print(f"Error collecting {category}: {e}")

    return results


def collect_all(target_per_source: int = 4000):
    """Main HN collection — hits all story categories"""
    init_db()
    total = 0

    print(f"Starting HN collection: target {target_per_source} records")

    # Category 1: Ask HN + Show HN
    ask_show = collect_ask_show_hn(limit=500)
    for opp in ask_show:
        save_opportunity(opp)
        total += 1
    print(f"Ask/Show HN saved: {len(ask_show)}")

    # Category 2: Top stories
    top = collect_top_stories(limit=500)
    for opp in top:
        save_opportunity(opp)
        total += 1
    print(f"Top stories saved: {len(top)}")

    # Category 3: New stories
    new_stories = collect_category("newstories", limit=500)
    for opp in new_stories:
        save_opportunity(opp)
        total += 1
    print(f"New stories saved: {len(new_stories)}")

    # Category 4: Best stories
    best = collect_category("beststories", limit=500)
    for opp in best:
        save_opportunity(opp)
        total += 1
    print(f"Best stories saved: {len(best)}")

    # Category 5: Job stories
    jobs = collect_category("jobstories", limit=200)
    for opp in jobs:
        save_opportunity(opp)
        total += 1
    print(f"Job stories saved: {len(jobs)}")

    print(f"\nHN collection complete. Total records: {total}")
    return total


if __name__ == "__main__":
    collect_all()
