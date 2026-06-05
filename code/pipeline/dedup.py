"""
dedup.py — Deduplication using MinHash sketching (BAX-423 Technique: Sketching)
Removes near-duplicate records from the database using MinHash + Jaccard similarity
"""

import re
import sys
import os
from datasketch import MinHash, MinHashLSH
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
from utils.db import get_connection, get_all_opportunities
from utils.config_loader import load_config

cfg = load_config()
THRESHOLD = cfg.get("dedup_threshold", 0.8)
NUM_PERM = cfg.get("minhash_num_perm", 128)


def tokenize(text: str) -> set:
    """Convert text to a set of character 3-grams for MinHash"""
    text = re.sub(r'\s+', ' ', (text or "").lower().strip())
    if len(text) < 3:
        return {text}
    return {text[i:i+3] for i in range(len(text) - 2)}


def build_minhash(text: str) -> MinHash:
    """Build a MinHash signature for a text"""
    m = MinHash(num_perm=NUM_PERM)
    for gram in tokenize(text):
        m.update(gram.encode("utf8"))
    return m


def deduplicate(log=True) -> dict:
    """
    Run MinHash deduplication on the full opportunities table.
    Marks duplicates by deleting them from the database.
    Returns stats dict.
    """
    opps = get_all_opportunities()
    if not opps:
        return {"total": 0, "duplicates_removed": 0, "remaining": 0}

    if log:
        print(f"Running MinHash dedup on {len(opps)} records (threshold={THRESHOLD})...")

    # Build LSH index
    lsh = MinHashLSH(threshold=THRESHOLD, num_perm=NUM_PERM)
    minhashes = {}
    seen_ids = set()
    duplicate_ids = set()

    for opp in opps:
        opp_id = opp["id"]
        text = opp.get("embed_text") or opp.get("title", "")
        m = build_minhash(text)
        minhashes[opp_id] = m

        # Check for near-duplicates already in the index
        try:
            neighbors = lsh.query(m)
            if neighbors:
                # This record is a near-duplicate — mark for deletion
                duplicate_ids.add(opp_id)
            else:
                lsh.insert(str(opp_id), m)
                seen_ids.add(opp_id)
        except Exception:
            lsh.insert(str(opp_id), m)
            seen_ids.add(opp_id)

    # Delete duplicates from database
    if duplicate_ids:
        conn = get_connection()
        placeholders = ",".join("?" * len(duplicate_ids))
        conn.execute(
            f"DELETE FROM opportunities WHERE id IN ({placeholders})",
            list(duplicate_ids)
        )
        conn.commit()
        conn.close()

    remaining = len(opps) - len(duplicate_ids)
    stats = {
        "total": len(opps),
        "duplicates_removed": len(duplicate_ids),
        "remaining": remaining,
        "threshold_used": THRESHOLD,
    }

    if log:
        print(f"Dedup complete: {len(duplicate_ids)} duplicates removed, {remaining} records remaining")

    return stats


def deduplicate_new_records(new_opps: list, existing_embed_texts: list) -> list:
    """
    Deduplicate a list of new incoming records against existing embed_texts.
    Used during live refresh to filter out records already in the database.
    Returns only the new records that are not duplicates.
    """
    if not new_opps or not existing_embed_texts:
        return new_opps

    # Build LSH index from existing records
    lsh = MinHashLSH(threshold=THRESHOLD, num_perm=NUM_PERM)
    for i, text in enumerate(existing_embed_texts):
        m = build_minhash(text)
        try:
            lsh.insert(f"existing_{i}", m)
        except Exception:
            pass

    # Filter new records
    unique_new = []
    for opp in new_opps:
        text = opp.get("embed_text") or opp.get("title", "")
        m = build_minhash(text)
        neighbors = lsh.query(m)
        if not neighbors:
            unique_new.append(opp)
            try:
                lsh.insert(f"new_{len(unique_new)}", m)
            except Exception:
                pass

    return unique_new


if __name__ == "__main__":
    stats = deduplicate()
    print(stats)
