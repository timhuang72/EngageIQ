"""
config.py — Loads and provides access to config.yaml settings
"""

import yaml
import os

_CONFIG = None
CONFIG_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "config.yaml")


def load_config():
    global _CONFIG
    if _CONFIG is None:
        with open(CONFIG_PATH, "r") as f:
            _CONFIG = yaml.safe_load(f)
    return _CONFIG


def get(key, default=None):
    """Get a top-level config value by key"""
    cfg = load_config()
    return cfg.get(key, default)


def get_scoring_weights(goal: str, engagement: str) -> dict:
    """
    Get scoring weights for a goal + engagement combination
    Returns dict with keys: relevance, community, visibility, effort
    Falls back to equal weights if combination not found
    """
    cfg = load_config()
    key = f"{goal}__{engagement}"
    weights_list = cfg.get("scoring_weights", {}).get(key)

    if weights_list:
        return {
            "relevance": weights_list[0],
            "community": weights_list[1],
            "visibility": weights_list[2],
            "effort": weights_list[3],
        }

    # fallback to equal weights
    return {"relevance": 0.25, "community": 0.25, "visibility": 0.25, "effort": 0.25}
