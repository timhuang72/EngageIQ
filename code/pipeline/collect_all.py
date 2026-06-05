"""
collect_all.py — Master data collection script
Runs GitHub, Reddit, and HN collectors sequentially
Run: python code/pipeline/collect_all.py

This will collect ~12,000 records total (4,000 per source)
Estimated time: 2-4 hours depending on API rate limits
"""

import sys
import os
import time
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
from utils.db import init_db, get_opportunity_count
from pipeline.collect_github import collect_all as collect_github
from pipeline.collect_reddit import collect_all as collect_reddit
from pipeline.collect_hn import collect_all as collect_hn
from pipeline.dedup import deduplicate
from pipeline.embed import embed_all_opportunities
from pipeline.rank import build_faiss_index

TARGET_PER_SOURCE = 4000


def run_full_collection():
    print("=" * 60)
    print("EngageIQ — Full Data Collection Pipeline")
    print("=" * 60)
    print(f"Target: {TARGET_PER_SOURCE * 3:,} total records ({TARGET_PER_SOURCE:,} per source)")
    print()

    # Initialize DB
    init_db()
    start = time.time()

    # Step 1: Collect from all sources
    print("\n[1/5] Collecting from GitHub...")
    gh_count = collect_github(TARGET_PER_SOURCE)

    print("\n[2/5] Skipping Reddit (API access restricted)...")
    rd_count = 0

    print("\n[3/5] Collecting from Hacker News...")
    hn_count = collect_hn(TARGET_PER_SOURCE)

    total_collected = get_opportunity_count()
    print(f"\nTotal collected: {total_collected:,} records")

    # Step 2: Deduplicate
    print("\n[4/5] Running MinHash deduplication...")
    stats = deduplicate()
    print(f"Dedup complete: {stats['duplicates_removed']} duplicates removed, {stats['remaining']} remaining")

    # Step 3: Generate embeddings
    print("\n[5/5] Generating Sentence-BERT embeddings (this takes a while)...")
    embedded = embed_all_opportunities()
    print(f"Embedded {embedded} records")

    # Build FAISS index
    print("\nBuilding FAISS index...")
    build_faiss_index()

    elapsed = time.time() - start
    final_count = get_opportunity_count()

    print("\n" + "=" * 60)
    print("Collection complete!")
    print(f"  GitHub:  {gh_count:,} records")
    print(f"  Reddit:  {rd_count:,} records")
    print(f"  HN:      {hn_count:,} records")
    print(f"  After dedup: {final_count:,} records")
    print(f"  Time elapsed: {elapsed/60:.1f} minutes")
    print("=" * 60)
    print("\nYou can now run the app with: streamlit run app.py")


if __name__ == "__main__":
    run_full_collection()
