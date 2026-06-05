# EngageIQ ⚡
### Smart Engagement Opportunity Scorer

---

## What It Does

EngageIQ discovers, scores, and ranks where you should invest your time online. It pulls opportunities from GitHub and Hacker News, scores them using semantic embeddings and multi-factor ranking, and learns from your feedback to improve over time.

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
│   │   ├── collect_hn.py           # Hacker News Ask/Show/Top stories
│   │   ├── dedup.py                # MinHash sketching deduplication
│   │   ├── embed.py                # Sentence-BERT embeddings + FAISS index
│   │   ├── rank.py                 # Multi-stage ranking pipeline
│   │   └── feedback.py             # RL contextual bandit feedback loop
│   ├── pages/
│   │   ├── onboarding.py           # 6-step profile wizard
│   │   ├── feed.py                 # Main feed with two-column card layout
│   │   ├── trends.py               # Batch analytics and trend detection
│   │   ├── engaged.py              # Engaged opportunities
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

### Step 1 — Clone the project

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

Hacker News requires no API key.

### Step 5 — Collect data (run once, takes 2-4 hours)

```bash
python code/pipeline/collect_all.py
```

This collects ~10,000 records from GitHub and HN across all 15 domains, deduplicates them, generates embeddings, and builds the FAISS index.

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

```bash
git init
git add .
git commit -m "Initial EngageIQ submission"
git remote add origin https://github.com/YOURUSERNAME/engageiq.git
git push -u origin main
```

### Step 2 — Deploy on Streamlit Community Cloud

1. Go to https://share.streamlit.io
2. Click "New app"
3. Connect your GitHub account
4. Select your repo, branch (main), and set main file to `app.py`
5. Click "Advanced settings" → add your secrets:

```toml
GITHUB_TOKEN = "your_token_here"
REDDIT_USER_AGENT = "EngageIQ/1.0"
```

6. Click "Deploy"

### Step 3 — Upload your pre-collected database

```bash
git add data/engageiq.db
git commit -m "Add offline snapshot database"
git push
```

---

## Test Personas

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

**App crashes on Streamlit Cloud (memory error)**
→ The MiniLM model uses ~100MB RAM. Streamlit free tier allows 1GB — should be fine. If issues occur, reduce `top_k_candidates` to 20 in `config.yaml`
