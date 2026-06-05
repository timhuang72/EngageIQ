"""
embed.py — Generates Sentence-BERT embeddings for all opportunities and user profiles
BAX-423 Technique: Embeddings (all-MiniLM-L6-v2)
"""

import os
import sys
import numpy as np
from sentence_transformers import SentenceTransformer
import sqlite3
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
from utils.db import get_connection, get_all_opportunities
from utils.config_loader import load_config

cfg = load_config()
MODEL_NAME = cfg.get("embedding_model", "all-MiniLM-L6-v2")

_model = None


def get_model() -> SentenceTransformer:
    """Lazy-load the embedding model (downloads on first use)"""
    global _model
    if _model is None:
        print(f"Loading embedding model: {MODEL_NAME}...")
        _model = SentenceTransformer(MODEL_NAME)
        print("Model loaded.")
    return _model


def embed_text(text: str) -> np.ndarray:
    """Embed a single text string → numpy array of shape (384,)"""
    model = get_model()
    return model.encode(text, normalize_embeddings=True)


def embed_texts(texts: list) -> np.ndarray:
    """Embed a list of texts → numpy array of shape (N, 384)"""
    model = get_model()
    return model.encode(texts, normalize_embeddings=True, show_progress_bar=True)


def build_profile_text(profile: dict) -> str:
    """
    Combine user profile fields into one string for embedding.
    This is what gets compared against opportunity embeddings.
    """
    import json
    skills = profile.get("skills", [])
    if isinstance(skills, str):
        try:
            skills = json.loads(skills)
        except:
            skills = [skills]

    top_domains = profile.get("top_domains", [])
    if isinstance(top_domains, str):
        try:
            top_domains = json.loads(top_domains)
        except:
            top_domains = [top_domains]

    parts = [
        profile.get("goal", ""),
        profile.get("engagement", ""),
        profile.get("experience", ""),
        ", ".join(skills),
        ", ".join(top_domains),
    ]
    return " | ".join(p for p in parts if p)


def embed_all_opportunities(batch_size: int = 256):
    """
    Compute and store embeddings for all opportunities that don't have one yet.
    Stores embeddings as binary blobs in the database.
    """
    conn = get_connection()
    rows = conn.execute(
        "SELECT id, embed_text FROM opportunities WHERE embedding IS NULL"
    ).fetchall()
    conn.close()

    if not rows:
        print("All opportunities already have embeddings.")
        return 0

    print(f"Embedding {len(rows)} opportunities in batches of {batch_size}...")
    model = get_model()
    total = 0

    for i in range(0, len(rows), batch_size):
        batch = rows[i:i + batch_size]
        texts = [r["embed_text"] or "" for r in batch]
        embeddings = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)

        conn = get_connection()
        for j, row in enumerate(batch):
            embedding_bytes = embeddings[j].astype(np.float32).tobytes()
            conn.execute(
                "UPDATE opportunities SET embedding = ? WHERE id = ?",
                (embedding_bytes, row["id"])
            )
        conn.commit()
        conn.close()
        total += len(batch)
        print(f"  Embedded {total}/{len(rows)}")

    print(f"Embedding complete: {total} records processed")
    return total


def load_all_embeddings() -> tuple:
    """
    Load all stored embeddings from the database.
    Returns (ids, embeddings_matrix) where embeddings_matrix is shape (N, 384)
    """
    conn = get_connection()
    rows = conn.execute(
        "SELECT id, embedding FROM opportunities WHERE embedding IS NOT NULL"
    ).fetchall()
    conn.close()

    if not rows:
        return [], np.array([])

    ids = [r["id"] for r in rows]
    embeddings = np.stack([
        np.frombuffer(r["embedding"], dtype=np.float32)
        for r in rows
    ])
    return ids, embeddings


if __name__ == "__main__":
    embed_all_opportunities()
