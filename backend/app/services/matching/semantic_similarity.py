from __future__ import annotations

import hashlib
import logging
from collections import OrderedDict
from functools import lru_cache
from typing import TYPE_CHECKING

from app.services.matching.text_similarity import tfidf_cosine_similarity

if TYPE_CHECKING:
    from app.config import Settings

logger = logging.getLogger(__name__)


class _EmbeddingResultCache:
    """Bounded LRU cache for (semantic_score, text_similarity, method) tuples — keys are content hashes only."""

    def __init__(self, maxsize: int = 256) -> None:
        self._maxsize = max(1, maxsize)
        self._data: OrderedDict[str, tuple[float | None, float, str]] = OrderedDict()

    def configure(self, maxsize: int) -> None:
        self._maxsize = max(1, maxsize)
        while len(self._data) > self._maxsize:
            self._data.popitem(last=False)

    def get(self, key: str) -> tuple[float | None, float, str] | None:
        if key not in self._data:
            return None
        self._data.move_to_end(key)
        return self._data[key]

    def set(self, key: str, value: tuple[float | None, float, str]) -> None:
        if key in self._data:
            self._data.move_to_end(key)
        self._data[key] = value
        while len(self._data) > self._maxsize:
            self._data.popitem(last=False)

    def clear(self) -> None:
        self._data.clear()

    def __len__(self) -> int:
        return len(self._data)


_embedding_cache = _EmbeddingResultCache()


def clear_embedding_cache() -> None:
    """Test helper — clears in-process embedding result cache."""
    _embedding_cache.clear()


def _cache_key(resume_text: str, job_description: str) -> str:
    digest = hashlib.sha256((resume_text + "\n---\n" + job_description).encode("utf-8", errors="ignore")).hexdigest()
    return digest


@lru_cache(maxsize=1)
def _load_sentence_model(model_name: str):
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(model_name)


def compute_semantic_signal(
    resume_text: str,
    job_description: str,
    settings: Settings,
) -> tuple[float | None, float, str]:
    """
    Returns (semantic_score_0_100_or_none, text_similarity_0_100, method_label).
    Semantic score is only set when an embedding model is enabled and available.
    """
    _embedding_cache.configure(settings.semantic_cache_max_entries)
    cache_key = _cache_key(resume_text, job_description)
    cached = _embedding_cache.get(cache_key)
    if cached is not None:
        return cached

    text_sim = round(tfidf_cosine_similarity(resume_text, job_description) * 100.0, 1)
    semantic_score: float | None = None
    method = "text_similarity_only"

    if settings.semantic_model_enabled:
        try:
            model = _load_sentence_model(settings.semantic_model_name)
            embeddings = model.encode([resume_text[:8000], job_description[:8000]], normalize_embeddings=True)
            import numpy as np

            sim = float(np.clip(float(np.dot(embeddings[0], embeddings[1])), 0.0, 1.0))
            semantic_score = round(sim * 100.0, 1)
            method = "sentence_transformer"
        except Exception as exc:
            logger.warning(
                "Semantic embedding unavailable; using TF-IDF fallback (model=%s, error_type=%s)",
                settings.semantic_model_name,
                type(exc).__name__,
            )
            semantic_score = None
            method = "text_similarity_only"

    result = (semantic_score, text_sim, method)
    _embedding_cache.set(cache_key, result)
    return result