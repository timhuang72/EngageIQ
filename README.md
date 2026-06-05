# EngageIQ ⚡
### Smart Engagement Opportunity Scorer
**BAX-423 Big Data · Spring 2026 · UC Davis GSM**

---

## What It Does

EngageIQ discovers, scores, and ranks where you should invest your time online. It pulls opportunities from GitHub, Reddit, and Hacker News, scores them using semantic embeddings and multi-factor ranking, and learns from your feedback to improve over time.

**BAX-423 Techniques Used:**
- **Streaming** — Live API ingestion pipeline with real-time deduplication
- **Sketching** — MinHash-based deduplication (datasketch library)
- **Embeddings** — Sentence-BERT (all-MiniLM-L6-v2) for semantic matching
- **Recommendation** — FAISS approximate nearest-neighbor retrieval
- **Ranking** — Multi-stage candidate generation → scoring → re-ranking pipeline
- **Reinforcement Learning** — Contextual bandit feedback loop (engage/skip/bookmark)

---

## Project Structure

```
engageiq/
├── app.py                          # Streamlit entry point — run this
├── config.yaml                     # All settings (edit without touching Python)
├── requirements.txt
├── .env.example                    # Copy to .env and add your API keys
├── .streamlit/
│   └── config.toml                 # Streamlit theme config
├── code/
│   ├── pipeline/
│   │   ├── collect_all.py          # Master collection script (run first)
│   │   ├── collect_github.py       # GitHub issues, discussions, PRs, repos
│   │   ├── collect_reddit.py       # Reddit posts, discussions, showcases
│   │   ├── collect_hn.py           # Hacker News Ask/Show/Top stories
│   │   ├── dedup.py                # MinHash sketching deduplication
│   │   ├── embed.py                # Sentence-BERT embeddings + FAISS index
│   │   ├── rank.py                 # Multi-stage ranking pipeline
│   │   └── feedback.py             # RL contextual bandit feedback loop
│   ├── pages/
│   │   ├── onboarding.py           # 6-step profile wizard
│   │   ├── feed.py                 # Main feed with two-column card layout
│   │   ├── trends.py               # Batch analytics and trend detection
│   │   ├── saved.py                # Bookmarked opportunities
│   │   └── profile_page.py         # Profile and learning stats
│   └── utils/
│       ├── db.py                   # SQLite database schema and helpers
│       ├── config_loader.py        # YAML config loader
│       ├── export.py               # PDF (fpdf2) and CSV export
│       └── trends.py               # Trend analytics queries
└── data/
    └── engageiq.db                 # SQLite database (created automatically)
```

---

## Setup Instructions

### Step 1 — Clone / unzip the project

```bash
cd engageiq
```

### Step 2 — Create a virtual environment

```bash
python -m venv venv
source venv/bin/activate        # Mac/Linux
venv\Scripts\activate           # Windows
```

### Step 3 — Install dependencies

```bash
pip install -r requirements.txt
```

### Step 4 — Set up API keys

```bash
cp .env.example .env
```

Open `.env` and fill in:
- `GITHUB_TOKEN` — get from https://github.com/settings/tokens (no special scopes needed)
- `REDDIT_CLIENT_ID` and `REDDIT_CLIENT_SECRET` — get from https://www.reddit.com/prefs/apps (create a "script" app)
- `REDDIT_USER_AGENT` — leave as `EngageIQ/1.0`

Hacker News requires no API key.

### Step 5 — Collect data (run once, takes 2-4 hours)

```bash
python code/pipeline/collect_all.py
```

This collects ~12,000 records from GitHub, Reddit, and HN across all 15 domains, deduplicates them, generates embeddings, and builds the FAISS index.

**If you want to test the app quickly before full collection:**
```bash
python code/pipeline/collect_hn.py   # HN only, no auth needed, ~500 records in 5 min
```

### Step 6 — Run the app

```bash
streamlit run app.py
```

Open http://localhost:8501 in your browser.

---

## Deploying to Streamlit Community Cloud

### Step 1 — Push to GitHub

Create a new GitHub repo and push the entire project:

```bash
git init
git add .
git commit -m "Initial EngageIQ submission"
git remote add origin https://github.com/YOURUSERNAME/engageiq.git
git push -u origin main
```

**Important:** Add `.env` to `.gitignore` (never commit API keys):
```bash
echo ".env" >> .gitignore
echo "data/engageiq.db" >> .gitignore
git add .gitignore
git commit -m "Add gitignore"
git push
```

### Step 2 — Deploy on Streamlit Community Cloud

1. Go to https://share.streamlit.io
2. Click "New app"
3. Connect your GitHub account
4. Select your repo, branch (main), and set main file to `app.py`
5. Click "Advanced settings" → add your secrets:

```toml
GITHUB_TOKEN = "your_token_here"
REDDIT_CLIENT_ID = "your_client_id"
REDDIT_CLIENT_SECRET = "your_client_secret"
REDDIT_USER_AGENT = "EngageIQ/1.0"
```

6. Click "Deploy"

### Step 3 — Upload your pre-collected database

Since Streamlit Cloud has no persistent storage, upload your `engageiq.db` file to the repo's `data/` folder before deploying:

```bash
git add data/engageiq.db
git commit -m "Add offline snapshot database"
git push
```

**Note:** GitHub has a 100MB file size limit. If your database is larger, use Git LFS:
```bash
git lfs track "data/*.db"
git add .gitattributes data/engageiq.db
git commit -m "Add database with LFS"
git push
```

---

## Test Personas

The app includes 4 pre-built demo personas for quick testing:

| Persona | Goal | Key domains |
|---|---|---|
| Sofia — ML Student | Portfolio builder | Machine Learning, AI Research, Python Data Eng |
| David — DevOps Engineer | Niche community | DevOps/K8s, Cloud APIs, Developer Tools |
| Lina — Data Journalist | Trend spotter | Trending Open-Source, AI Research, Cybersecurity |
| Raj — Startup Founder | Portfolio builder | B2B SaaS, Developer Tools, Trending Open-Source |

---

## Adjusting Settings

All major settings live in `config.yaml`. Edit without touching Python code:

```yaml
dedup_threshold: 0.8        # change to 0.7 for more aggressive dedup
top_k_candidates: 50        # increase for better ranking quality (slower)
export_top_n: 10            # how many items in PDF brief
```

---

## Troubleshooting

**"No opportunities found"**
→ Run `python code/pipeline/collect_all.py` first, or at minimum `python code/pipeline/collect_hn.py`

**"FAISS index not found"**  
→ Run `python code/pipeline/embed.py` to generate embeddings, then the index builds automatically on first app load

**GitHub API rate limit (403 error)**
→ The collector has a built-in delay. If you hit limits, wait 1 hour or increase `request_delay_seconds` in `config.yaml`

**Reddit PRAW auth error**
→ Double-check your `.env` values. Make sure you created a "script" type app on Reddit, not "web app"

**App crashes on Streamlit Cloud (memory error)**
→ The MiniLM model uses ~100MB RAM. Streamlit free tier allows 1GB — should be fine. If issues occur, reduce `top_k_candidates` to 20 in `config.yaml`

---

## Demo Flow (10 minutes)

1. **0:00–1:00** — Open live URL, explain what EngageIQ does
2. **1:00–2:30** — Walk through the 6-step onboarding wizard using Sofia's profile
3. **2:30–4:00** — Show the ranked feed, click a card to open the detail modal
4. **4:00–5:30** — Hit refresh, open the Pipeline Logs panel, walk through each stage
5. **5:30–7:00** — Click Engage on 2-3 cards, Skip 2-3 others, refresh to show re-ranking
6. **7:00–8:00** — Switch to David's profile, show the feed completely changes
7. **8:00–9:00** — Navigate to Trends page, show domain activity and personal history
8. **9:00–10:00** — Click Export brief, show PDF and CSV downloading

---

*Build something you would actually use. — Dr. Rahul Makhijani · BAX-423 · UC Davis GSM*
