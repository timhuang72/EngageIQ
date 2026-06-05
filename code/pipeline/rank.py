"""
rank.py — Multi-stage ranking pipeline using FAISS + composite scoring
BAX-423 Techniques: Recommendation (FAISS ANN) + Ranking (multi-stage)
"""

import os
import sys
import numpy as np
import faiss
import json
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
from utils.db import get_connection, get_all_opportunities
from utils.config_loader import load_config, get_scoring_weights
from pipeline.embed import embed_text, load_all_embeddings, build_profile_text

cfg = load_config()
TOP_K = cfg.get("top_k_candidates", 50)

_faiss_index = None
_faiss_ids = None


def build_faiss_index() -> tuple:
    """
    Build a FAISS flat inner-product index from all stored embeddings.
    Returns (index, ids_list)
    Since embeddings are L2-normalized, inner product = cosine similarity
    """
    global _faiss_index, _faiss_ids

    ids, embeddings = load_all_embeddings()
    if len(ids) == 0:
        print("No embeddings found. Run embed.py first.")
        return None, []

    dim = embeddings.shape[1]  # 384 for MiniLM
    index = faiss.IndexFlatIP(dim)  # Inner Product (cosine similarity)
    index.add(embeddings.astype(np.float32))

    _faiss_index = index
    _faiss_ids = ids
    print(f"FAISS index built: {index.ntotal} vectors, dim={dim}")
    return index, ids


def get_faiss_index():
    """Get or build the FAISS index"""
    global _faiss_index, _faiss_ids
    if _faiss_index is None:
        build_faiss_index()
    return _faiss_index, _faiss_ids


def retrieve_candidates(profile_embedding: np.ndarray, top_k: int = TOP_K) -> list:
    """
    Stage 1 — Candidate generation via FAISS ANN search
    Returns list of (opportunity_id, similarity_score) tuples
    """
    index, ids = get_faiss_index()
    if index is None or len(ids) == 0:
        return []

    query = profile_embedding.reshape(1, -1).astype(np.float32)
    distances, indices = index.search(query, min(top_k, index.ntotal))

    candidates = []
    for dist, idx in zip(distances[0], indices[0]):
        if idx < len(ids):
            candidates.append((ids[idx], float(dist)))

    return candidates


def compute_composite_score(
    opp: dict,
    relevance_score: float,
    weights: dict,
    profile: dict,
    domain_boost: float = 0.0,
    rl_weights: dict = None,
) -> float:
    """
    Stage 2 — Composite scoring
    Combines relevance (from FAISS) with community, visibility, effort signals
    Applies domain boost for user's top domains
    Applies RL-adjusted weights if available
    """
    # Use RL weights if available, fall back to config weights
    w = rl_weights if rl_weights else weights

    relevance = relevance_score * 10  # normalize cosine 0-1 to 0-10
    community = float(opp.get("community_score", 5))
    visibility = float(opp.get("visibility_score", 5))
    effort_raw = float(opp.get("effort_score", 5))

    # Invert effort score — lower effort is better for most users
    # Exception: expert users who want challenging work
    experience = profile.get("experience", "intermediate")
    if experience in ["advanced", "expert"]:
        effort = effort_raw  # experts want harder things
    else:
        effort = 10 - effort_raw  # beginners want easier things

    composite = (
        w["relevance"] * relevance +
        w["community"] * community +
        w["visibility"] * visibility +
        w["effort"] * effort
    )

    # Apply domain boost for user's top domains
    opp_domain = opp.get("domain", "")
    top_domains = profile.get("top_domains", [])
    if isinstance(top_domains, str):
        try:
            top_domains = json.loads(top_domains)
        except:
            top_domains = []

    if opp_domain in top_domains:
        composite += domain_boost

    return round(min(composite, 10.0), 2)


def rerank(candidates_with_scores: list) -> list:
    """
    Stage 3 — Re-ranking
    Applies diversity penalty to avoid showing too many items from the same source
    Ensures mix of GitHub, Reddit, and HN in top results
    """
    source_counts = {"github": 0, "reddit": 0, "hn": 0}
    max_per_source = max(len(candidates_with_scores) // 3, 3)
    reranked = []
    penalized = []

    for opp, score in candidates_with_scores:
        source = opp.get("source", "")
        if source_counts.get(source, 0) < max_per_source:
            reranked.append((opp, score))
            source_counts[source] = source_counts.get(source, 0) + 1
        else:
            # Apply diversity penalty
            penalized.append((opp, score * 0.85))

    # Add penalized items at the end
    reranked.extend(penalized)
    reranked.sort(key=lambda x: x[1], reverse=True)
    return reranked


def rank_opportunities(profile: dict, rl_weights: dict = None, top_n: int = 20) -> list:
    """
    Full ranking pipeline: retrieve → score → rerank
    Returns a list of (opportunity_dict, final_score) sorted by score desc
    """
    # Build profile embedding
    profile_text = build_profile_text(profile)
    profile_embedding = embed_text(profile_text)

    # Stage 1: Candidate retrieval via FAISS
    candidates = retrieve_candidates(profile_embedding, top_k=TOP_K)
    if not candidates:
        return []

    # Load opportunity details from DB
    opp_ids = [c[0] for c in candidates]
    similarity_map = {c[0]: c[1] for c in candidates}

    conn = get_connection()
    placeholders = ",".join("?" * len(opp_ids))
    rows = conn.execute(
        f"SELECT * FROM opportunities WHERE id IN ({placeholders})", opp_ids
    ).fetchall()
    conn.close()
    opps = [dict(r) for r in rows]

    # Get scoring weights
    weights = get_scoring_weights(profile.get("goal", "portfolio"), profile.get("engagement", "contribute"))

    # Stage 2: Composite scoring
    scored = []
    for opp in opps:
        relevance = similarity_map.get(opp["id"], 0)
        score = compute_composite_score(
            opp=opp,
            relevance_score=relevance,
            weights=weights,
            profile=profile,
            domain_boost=1.0,
            rl_weights=rl_weights,
        )
        scored.append((opp, score))

    scored.sort(key=lambda x: x[1], reverse=True)

    # Stage 3: Re-rank for diversity
    reranked = rerank(scored)

    return reranked[:top_n]


def explain_ranking(opp: dict, profile: dict, relevance: float, weights: dict, rl_weights: dict = None) -> dict:
    """
    Generate a score breakdown explanation for a single opportunity
    Returns dict with per-factor scores and a text explanation
    """
    w = rl_weights if rl_weights else weights
    community = float(opp.get("community_score", 5))
    visibility = float(opp.get("visibility_score", 5))
    effort_raw = float(opp.get("effort_score", 5))
    experience = profile.get("experience", "intermediate")
    effort = effort_raw if experience in ["advanced", "expert"] else 10 - effort_raw

    skills = profile.get("skills", [])
    if isinstance(skills, str):
        try:
            skills = json.loads(skills)
        except:
            skills = []

    explanation = {
        "relevance": round(relevance * 10, 1),
        "community": round(community, 1),
        "visibility": round(visibility, 1),
        "effort": "Low" if effort >= 7 else "Medium" if effort >= 4 else "High",
        "effort_raw": round(effort, 1),
        "weights_used": w,
        "why_text": (
            f"Matches your {profile.get('experience', '')} profile in {opp.get('domain', '')}. "
            f"Community health score: {community:.1f}/10. "
            f"Visibility potential: {visibility:.1f}/10. "
            f"Estimated effort: {'low' if effort >= 7 else 'medium' if effort >= 4 else 'high'} "
            f"— within your {profile.get('time_per_week', '')} hrs/week budget."
        )
    }
    return explanation
