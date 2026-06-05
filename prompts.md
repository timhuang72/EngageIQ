# prompts.md — AI Tool Prompts Log
**EngageIQ · BAX-423 Final Project · [Your Name]**

This file documents key prompts used during development with AI tools (Claude, ChatGPT, Cursor, Copilot).
Per assignment requirements, each entry includes a one-sentence explanation of the purpose and how the output was modified.

---

## Architecture & Design

**Tool:** Claude
**Prompt:** "I'm building EngageIQ for BAX-423. Help me design a multi-stage ranking pipeline using FAISS for candidate retrieval and a contextual bandit for RL feedback. The pipeline needs to support 12,000 records across 15 domains."
**Purpose:** Initial architecture design for the core ranking pipeline.
**Modification:** Adjusted the weight normalization logic in feedback.py to use a decaying learning rate instead of fixed, and added a minimum weight floor of 0.05 per factor.

---

## Data Collection

**Tool:** Claude
**Prompt:** "Write a GitHub API collector in Python that fetches issues, discussions, trending repos, and PRs across 15 technical domains. Use the requests library and respect rate limits with a configurable delay."
**Purpose:** Generate the GitHub data collection script.
**Modification:** Added the domain-to-query keyword mapping manually based on the assignment's 15 required domains, and adjusted the scoring functions for community health and visibility.

---

## Deduplication

**Tool:** Claude
**Prompt:** "Implement MinHash-based deduplication using the datasketch library for a SQLite database of 12,000 text records. The threshold should be configurable from a YAML config file."
**Purpose:** Implement the Sketching technique (BAX-423 Lecture).
**Modification:** Changed from character n-grams to character 3-grams for tokenization, and added the live dedup function for incoming records during refresh.

---

## Embeddings

**Tool:** Claude
**Prompt:** "Write a Sentence-BERT embedding pipeline using all-MiniLM-L6-v2 that stores embeddings as binary blobs in SQLite and can load them back into a numpy matrix for FAISS indexing."
**Purpose:** Implement the Embeddings technique (BAX-423 Lecture).
**Modification:** Added the build_profile_text function to combine user profile fields into a single embedding string, and adjusted batch size from 512 to 256 for memory efficiency.

---

## Ranking

**Tool:** Claude
**Prompt:** "Implement a 3-stage ranking pipeline: FAISS cosine similarity retrieval, composite scoring with 4 weighted factors, and diversity re-ranking to ensure mix of sources."
**Purpose:** Implement the Ranking technique (BAX-423 Lecture).
**Modification:** Added the effort score inversion logic (beginners prefer low effort, experts prefer high effort) and the domain boost multiplier for user's top 3 domains.

---

## Streamlit UI

**Tool:** Claude
**Prompt:** "Build a Streamlit 6-step onboarding wizard with a progress bar, clickable option cards, skill search with tags, platform ranking with arrows, and domain selection with a top-3 highlight."
**Purpose:** Build the onboarding UI as designed in our brainstorming sessions.
**Modification:** Added the 4 pre-built demo personas (Sofia, David, Lina, Raj) as quick-start buttons based on the assignment's test personas.

---

## PDF Export

**Tool:** Claude
**Prompt:** "Generate a multi-section PDF brief using fpdf2 with a custom header/footer, colored source badges, bar charts for scores, and 5 sections: profile summary, top opportunities, trending domains, rising opportunities, and engagement summary."
**Purpose:** Build the export brief (Capability 6 requirement).
**Modification:** Adjusted font sizes and color palette to match the app's purple theme, and added the effort label mapping.

---

## Debugging

**Tool:** Claude
**Prompt:** "My FAISS index returns wrong IDs when I reload the app — the numpy ID array gets out of sync with the database. How do I fix this?"
**Purpose:** Debug a session state issue with the FAISS index.
**Modification:** Implemented the fix as suggested but added a cache invalidation check on every refresh.

---

*Add additional entries as you use AI tools during development.*
