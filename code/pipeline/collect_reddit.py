"""
collect_reddit.py — Collects posts, discussions, showcases from Reddit
Targets all 15 BAX-423 domains
Run: python collect_reddit.py
"""

import os
import json
import time
from datetime import datetime
from dotenv import load_dotenv
import praw
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
from utils.db import save_opportunity, init_db
from utils.config_loader import load_config

load_dotenv()
cfg = load_config()
DELAY = cfg.get("request_delay_seconds", 1.0)

# Domain → subreddits mapping
DOMAIN_SUBREDDITS = {
    "Machine Learning":             ["MachineLearning", "learnmachinelearning", "MLQuestions"],
    "DevOps/K8s":                   ["devops", "kubernetes", "Terraform"],
    "Trending Open-Source":         ["opensource", "programming", "github"],
    "Developer Tools":              ["vim", "vscode", "commandline", "devtools"],
    "Cybersecurity":                ["netsec", "cybersecurity", "hacking", "AskNetsec"],
    "Frontend (React/Web)":         ["reactjs", "webdev", "Frontend", "javascript"],
    "B2B SaaS":                     ["SaaS", "startups", "Entrepreneur"],
    "Blockchain":                   ["ethereum", "solidity", "web3", "defi"],
    "Python Data Eng":              ["dataengineering", "apachespark", "Python", "datascience"],
    "GameDev (C++)":                ["gamedev", "Unity3D", "unrealengine", "cpp"],
    "AI Research":                  ["LocalLLaMA", "LanguageModelResearch", "MachineLearning"],
    "Embedded Systems (C/RTOS)":    ["embedded", "arduino", "raspberrypi", "RTOS"],
    "Cloud APIs":                   ["aws", "googlecloud", "AZURE", "serverless"],
    "Mobile Dev (iOS/Flutter)":     ["FlutterDev", "iOSProgramming", "androiddev"],
    "Beginner Coding":              ["learnprogramming", "learnpython", "cscareerquestions"],
}


def get_reddit_client():
    return praw.Reddit(
        client_id=os.getenv("REDDIT_CLIENT_ID"),
        client_secret=os.getenv("REDDIT_CLIENT_SECRET"),
        user_agent=os.getenv("REDDIT_USER_AGENT", "EngageIQ/1.0"),
        check_for_async=False
    )


def score_community(post) -> float:
    score = 0
    score += min(post.score / 1000, 3)
    score += min(post.num_comments / 50, 3)
    age_days = (datetime.utcnow().timestamp() - post.created_utc) / 86400
    if age_days < 1: score += 4
    elif age_days < 7: score += 3
    elif age_days < 30: score += 2
    elif age_days < 90: score += 1
    return min(score, 10.0)


def score_visibility(subreddit_subscribers: int) -> float:
    if subreddit_subscribers > 1_000_000: return 10.0
    if subreddit_subscribers > 500_000:  return 8.0
    if subreddit_subscribers > 100_000:  return 6.0
    if subreddit_subscribers > 10_000:   return 4.0
    return 2.0


def score_effort(post) -> float:
    """Lower score = less effort needed"""
    flair = (post.link_flair_text or "").lower()
    title = post.title.lower()
    if "discussion" in flair or "question" in title: return 3.0
    if "showcase" in flair or "project" in flair: return 5.0
    if "weekly" in title or "thread" in title: return 2.0
    return 5.0


def build_embed_text(title: str, subreddit: str, flair: str, body: str, max_chars: int = 200) -> str:
    parts = [p for p in [title, subreddit, flair, body[:max_chars]] if p]
    return " | ".join(parts)


def collect_subreddit(reddit, subreddit_name: str, domain: str, limit: int = 100):
    """Collect hot + rising posts from a subreddit"""
    results = []
    try:
        sub = reddit.subreddit(subreddit_name)
        subscribers = sub.subscribers

        for post in list(sub.hot(limit=limit // 2)) + list(sub.rising(limit=limit // 2)):
            if post.is_self is False and not post.selftext:
                continue  # skip pure link posts with no discussion

            body = post.selftext[:500] if post.selftext else ""
            flair = post.link_flair_text or ""

            # determine content type
            title_lower = post.title.lower()
            if "weekly" in title_lower or "thread" in title_lower:
                ctype = "weekly_thread"
            elif "showcase" in flair.lower() or "project" in flair.lower():
                ctype = "showcase"
            elif "discussion" in flair.lower() or post.is_self:
                ctype = "discussion"
            else:
                ctype = "post"

            opp = {
                "source": "reddit",
                "content_type": ctype,
                "title": post.title,
                "body": body,
                "url": f"https://reddit.com{post.permalink}",
                "domain": domain,
                "author": str(post.author) if post.author else "",
                "community": f"r/{subreddit_name}",
                "stars": 0,
                "forks": 0,
                "comments": post.num_comments,
                "upvotes": post.score,
                "labels": json.dumps([flair] if flair else []),
                "created_at": datetime.utcfromtimestamp(post.created_utc).isoformat(),
                "embed_text": build_embed_text(post.title, f"r/{subreddit_name}", flair, body),
                "community_score": score_community(post),
                "visibility_score": score_visibility(subscribers),
                "effort_score": score_effort(post),
                "momentum": min(post.upvote_ratio * 10, 10.0),
            }
            results.append(opp)
            time.sleep(0.1)

    except Exception as e:
        print(f"  Error on r/{subreddit_name}: {e}")

    return results


def collect_all(target_per_source: int = 4000):
    """Main collection — targets all 15 domains"""
    init_db()
    reddit = get_reddit_client()
    total = 0
    per_domain = target_per_source // len(DOMAIN_SUBREDDITS)

    print(f"Starting Reddit collection: target {target_per_source} records")

    for domain, subreddits in DOMAIN_SUBREDDITS.items():
        domain_count = 0
        per_sub = max(per_domain // len(subreddits), 10)
        print(f"\n[{domain}]")

        for subreddit_name in subreddits:
            if domain_count >= per_domain:
                break
            posts = collect_subreddit(reddit, subreddit_name, domain, limit=per_sub)
            for opp in posts:
                save_opportunity(opp)
                domain_count += 1
                total += 1
            print(f"  r/{subreddit_name}: +{len(posts)}")
            time.sleep(DELAY)

        print(f"  Domain total: {domain_count}")

    print(f"\nReddit collection complete. Total records: {total}")
    return total


if __name__ == "__main__":
    collect_all()
