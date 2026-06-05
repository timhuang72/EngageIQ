"""
collect_github.py — Collects issues, discussions, PRs, trending repos and releases from GitHub
Targets all 15 BAX-423 domains
Run: python collect_github.py
"""

import os
import time
import json
import requests
from datetime import datetime, timedelta
from dotenv import load_dotenv
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
from utils.db import save_opportunity, init_db
from utils.config_loader import load_config

load_dotenv()
TOKEN = os.getenv("GITHUB_TOKEN")
HEADERS = {"Authorization": f"token {TOKEN}", "Accept": "application/vnd.github.v3+json"}
cfg = load_config()
DELAY = cfg.get("request_delay_seconds", 1.0)

# Domain → search keywords mapping
DOMAIN_QUERIES = {
    "Machine Learning":         ["machine learning", "deep learning", "pytorch", "tensorflow", "sklearn"],
    "DevOps/K8s":               ["kubernetes", "terraform", "ci cd", "devops", "helm"],
    "Trending Open-Source":     ["open source", "hacktoberfest", "good first issue", "trending"],
    "Developer Tools":          ["developer tools", "cli tool", "vscode extension", "debugging"],
    "Cybersecurity":            ["cybersecurity", "penetration testing", "ctf", "vulnerability"],
    "Frontend (React/Web)":     ["react", "nextjs", "typescript", "css framework", "web components"],
    "B2B SaaS":                 ["saas", "api integration", "stripe", "auth", "multitenant"],
    "Blockchain":               ["solidity", "web3", "smart contract", "ethereum", "defi"],
    "Python Data Eng":          ["data engineering", "apache spark", "airflow", "dbt", "pandas"],
    "GameDev (C++)":            ["game development", "unity", "unreal engine", "opengl", "c++ game"],
    "AI Research":              ["llm", "transformer", "huggingface", "nlp research", "diffusion model"],
    "Embedded Systems (C/RTOS)":["embedded systems", "rtos", "arduino", "raspberry pi", "firmware"],
    "Cloud APIs":               ["aws", "gcp", "azure", "serverless", "cloud functions"],
    "Mobile Dev (iOS/Flutter)": ["flutter", "swift", "kotlin", "react native", "ios development"],
    "Beginner Coding":          ["good first issue", "beginner friendly", "learn to code", "first contribution"],
}


def score_community(item: dict) -> float:
    """Score community health 0-10 based on activity signals"""
    score = 0
    stars = item.get("stars", 0)
    forks = item.get("forks", 0)
    comments = item.get("comments", 0)

    if stars > 10000: score += 3
    elif stars > 1000: score += 2
    elif stars > 100: score += 1

    if forks > 1000: score += 2
    elif forks > 100: score += 1

    if comments > 10: score += 2
    elif comments > 3: score += 1

    # recently active
    created = item.get("created_at", "")
    if created:
        try:
            dt = datetime.fromisoformat(created.replace("Z", ""))
            days_ago = (datetime.utcnow() - dt).days
            if days_ago < 7: score += 3
            elif days_ago < 30: score += 2
            elif days_ago < 90: score += 1
        except:
            pass

    return min(score, 10.0)


def score_visibility(item: dict) -> float:
    """Score visibility potential 0-10"""
    stars = item.get("stars", 0)
    forks = item.get("forks", 0)
    if stars > 50000: return 10.0
    if stars > 10000: return 8.0
    if stars > 1000:  return 6.0
    if stars > 100:   return 4.0
    if stars > 10:    return 2.0
    return 1.0


def score_effort(labels: list, body: str, content_type: str) -> float:
    """Score effort estimate 0-10 (lower = easier)"""
    label_str = " ".join(labels).lower()
    body_lower = (body or "").lower()

    if "good first issue" in label_str: return 2.0
    if "beginner" in label_str or "easy" in label_str: return 3.0
    if "help wanted" in label_str: return 5.0
    if "complex" in label_str or "hard" in label_str: return 8.0
    if content_type == "discussion": return 3.0
    if "cuda" in body_lower or "distributed" in body_lower: return 8.0
    return 5.0


def build_embed_text(title: str, labels: list, body: str, max_chars: int = 200) -> str:
    """Combine title + labels + body snippet for embedding"""
    label_str = ", ".join(labels) if labels else ""
    body_snippet = (body or "")[:max_chars]
    parts = [p for p in [title, label_str, body_snippet] if p]
    return " | ".join(parts)


def fetch_issues(query: str, domain: str, max_items: int = 50):
    """Search GitHub issues matching a query"""
    url = "https://api.github.com/search/issues"
    params = {
        "q": f"{query} is:issue is:open",
        "sort": "updated",
        "per_page": min(max_items, 30)
    }
    try:
        resp = requests.get(url, headers=HEADERS, params=params, timeout=30)
        if resp.status_code != 200:
            return []
        items = resp.json().get("items", [])
        results = []
        for item in items:
            repo_url = item.get("repository_url", "")
            repo_data = {}
            if repo_url:
                r = requests.get(repo_url, headers=HEADERS, timeout=5)
                if r.status_code == 200:
                    repo_data = r.json()
                time.sleep(DELAY)

            labels = [l["name"] for l in item.get("labels", [])]
            body = item.get("body", "") or ""
            opp = {
                "source": "github",
                "content_type": "issue",
                "title": item.get("title", ""),
                "body": body[:500],
                "url": item.get("html_url", ""),
                "domain": domain,
                "author": item.get("user", {}).get("login", ""),
                "community": repo_data.get("full_name", ""),
                "stars": repo_data.get("stargazers_count", 0),
                "forks": repo_data.get("forks_count", 0),
                "comments": item.get("comments", 0),
                "upvotes": item.get("reactions", {}).get("+1", 0),
                "labels": labels,
                "created_at": item.get("created_at", ""),
                "embed_text": build_embed_text(item.get("title", ""), labels, body),
                "community_score": 0,
                "visibility_score": 0,
                "effort_score": 0,
                "momentum": 0,
            }
            opp["community_score"] = score_community({**opp, "stars": opp["stars"]})
            opp["visibility_score"] = score_visibility(opp)
            opp["effort_score"] = score_effort(labels, body, "issue")
            opp["labels"] = json.dumps(labels)
            results.append(opp)
        return results
    except Exception as e:
        print(f"Error fetching issues for {query}: {e}")
        return []


def fetch_repos(query: str, domain: str, max_items: int = 20):
    """Search GitHub repositories"""
    url = "https://api.github.com/search/repositories"
    params = {"q": query, "sort": "stars", "per_page": min(max_items, 30)}
    try:
        resp = requests.get(url, headers=HEADERS, params=params, timeout=30)
        if resp.status_code != 200:
            return []
        items = resp.json().get("items", [])
        results = []
        for item in items:
            desc = item.get("description", "") or ""
            opp = {
                "source": "github",
                "content_type": "trending_repo",
                "title": f"{item.get('full_name', '')} — {desc[:100]}",
                "body": desc[:500],
                "url": item.get("html_url", ""),
                "domain": domain,
                "author": item.get("owner", {}).get("login", ""),
                "community": item.get("full_name", ""),
                "stars": item.get("stargazers_count", 0),
                "forks": item.get("forks_count", 0),
                "comments": item.get("open_issues_count", 0),
                "upvotes": item.get("watchers_count", 0),
                "labels": json.dumps([item.get("language", "")]),
                "created_at": item.get("created_at", ""),
                "embed_text": build_embed_text(
                    item.get("full_name", ""),
                    [item.get("language") or "", (item.get("topics") or [""])[0]],
                    desc
                ),                
                "community_score": 0,
                "visibility_score": 0,
                "effort_score": 5.0,
                "momentum": 0,
            }
            opp["community_score"] = score_community({**opp})
            opp["visibility_score"] = score_visibility(opp)
            results.append(opp)
        return results
    except Exception as e:
        print(f"Error fetching repos for {query}: {e}")
        return []


def collect_all(target_per_source: int = 4000):
    """Main collection function — collects across all domains"""
    init_db()
    total = 0
    per_domain = target_per_source // len(DOMAIN_QUERIES)
    issues_per = int(per_domain * 0.6)
    repos_per = int(per_domain * 0.4)

    print(f"Starting GitHub collection: target {target_per_source} records")
    print(f"Per domain: {per_domain} ({issues_per} issues + {repos_per} repos)")

    for domain, queries in DOMAIN_QUERIES.items():
        domain_count = 0
        print(f"\n[{domain}]")

        for query in queries:
            if domain_count >= per_domain:
                break

            # Fetch issues
            issues = fetch_issues(query, domain, max_items=issues_per // len(queries) + 5)
            for opp in issues:
                save_opportunity(opp)
                domain_count += 1
                total += 1
            print(f"  issues '{query}': +{len(issues)}")
            time.sleep(DELAY)

            # Fetch repos
            repos = fetch_repos(query, domain, max_items=repos_per // len(queries) + 5)
            for opp in repos:
                save_opportunity(opp)
                domain_count += 1
                total += 1
            print(f"  repos  '{query}': +{len(repos)}")
            time.sleep(DELAY)

        print(f"  Domain total: {domain_count}")

    print(f"\nGitHub collection complete. Total records: {total}")
    return total


if __name__ == "__main__":
    collect_all()
