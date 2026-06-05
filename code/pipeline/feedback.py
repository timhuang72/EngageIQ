"""
feedback.py — Contextual bandit RL feedback loop
BAX-423 Technique: Reinforcement Learning
Adjusts scoring weights based on user engage/skip/bookmark actions
"""

import sys
import os
import json
import numpy as np
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
from utils.db import save_feedback, get_feedback_for_profile, save_rl_weights, get_rl_weights
from utils.config_loader import load_config, get_scoring_weights

cfg = load_config()
ENGAGE_REWARD  = cfg.get("rl_engage_reward", 1.0)
SKIP_REWARD    = cfg.get("rl_skip_reward", -0.5)
BOOKMARK_REWARD = cfg.get("rl_bookmark_reward", 0.5)
LEARNING_RATE  = cfg.get("rl_learning_rate", 0.1)


def record_feedback(profile_id: int, opportunity: dict, action: str, current_score: float):
    """
    Record a user feedback action and update RL weights.
    action: 'engage' | 'skip' | 'bookmark'
    """
    save_feedback(
        profile_id=profile_id,
        opportunity_id=opportunity["id"],
        action=action,
        score=current_score
    )
    update_weights(profile_id, opportunity, action)


def update_weights(profile_id: int, opportunity: dict, action: str):
    """
    Contextual bandit weight update.
    When user engages → boost weights for the factors that drove this recommendation
    When user skips   → reduce weights for those factors
    """
    # Get current weights
    current = get_rl_weights(profile_id)
    if current is None:
        # Will be initialized from config when profile is first created
        return

    weights = {
        "relevance": current["relevance_w"],
        "community": current["community_w"],
        "visibility": current["visibility_w"],
        "effort":    current["effort_w"],
    }
    rounds = current.get("feedback_rounds", 0) + 1

    # Determine reward
    reward_map = {"engage": ENGAGE_REWARD, "skip": SKIP_REWARD, "bookmark": BOOKMARK_REWARD}
    reward = reward_map.get(action, 0)

    # Get factor scores for this opportunity (normalized 0-1)
    community  = float(opportunity.get("community_score", 5)) / 10
    visibility = float(opportunity.get("visibility_score", 5)) / 10
    effort     = float(opportunity.get("effort_score", 5)) / 10

    # Update weights proportionally to each factor's contribution
    # Factors that were high when user engaged get boosted
    # Factors that were high when user skipped get penalized
    lr = LEARNING_RATE / (1 + rounds * 0.01)  # decaying learning rate

    weights["community"]  += lr * reward * community
    weights["visibility"] += lr * reward * visibility
    weights["effort"]     += lr * reward * effort
    weights["relevance"]  += lr * reward * 0.5  # relevance always gets partial update

    # Normalize so weights sum to 1.0
    total = sum(weights.values())
    if total > 0:
        weights = {k: max(v / total, 0.05) for k, v in weights.items()}
        # re-normalize after clamping
        total2 = sum(weights.values())
        weights = {k: round(v / total2, 4) for k, v in weights.items()}

    save_rl_weights(profile_id, weights, rounds)


def init_rl_weights(profile_id: int, goal: str, engagement: str):
    """
    Initialize RL weights for a new profile from the config scoring table
    Called when a new profile is created
    """
    base_weights = get_scoring_weights(goal, engagement)
    save_rl_weights(profile_id, base_weights, rounds=0)


def get_current_weights(profile_id: int) -> dict:
    """
    Get the current RL-adjusted weights for a profile
    Falls back to config defaults if no RL history exists
    """
    rl = get_rl_weights(profile_id)
    if rl:
        return {
            "relevance": rl["relevance_w"],
            "community": rl["community_w"],
            "visibility": rl["visibility_w"],
            "effort":    rl["effort_w"],
        }
    return None


def get_improvement_stats(profile_id: int) -> dict:
    """
    Calculate measurable improvement in recommendation quality over time
    Used to demonstrate RL effectiveness in the brief and Trends page
    """
    feedback = get_feedback_for_profile(profile_id)
    if len(feedback) < 5:
        return {"rounds": len(feedback), "improvement": None, "message": "Not enough feedback yet"}

    # Split feedback into first half and second half
    mid = len(feedback) // 2
    first_half = feedback[mid:]   # older (reversed order from DB)
    second_half = feedback[:mid]  # newer

    def avg_score(fb_list):
        engage_scores = [f["score_at_time"] for f in fb_list if f["action"] == "engage" and f["score_at_time"]]
        return np.mean(engage_scores) if engage_scores else 0

    early_avg = avg_score(first_half)
    recent_avg = avg_score(second_half)
    improvement = recent_avg - early_avg

    engage_count = sum(1 for f in feedback if f["action"] == "engage")
    skip_count   = sum(1 for f in feedback if f["action"] == "skip")
    bookmark_count = sum(1 for f in feedback if f["action"] == "bookmark")

    return {
        "rounds": len(feedback),
        "early_avg_score": round(early_avg, 2),
        "recent_avg_score": round(recent_avg, 2),
        "improvement": round(improvement, 2),
        "engage_count": engage_count,
        "skip_count": skip_count,
        "bookmark_count": bookmark_count,
        "message": f"Score improved by {improvement:+.2f} over {len(feedback)} feedback rounds"
    }
