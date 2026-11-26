# Optional semantic matching (local embeddings)

The default **V2 matcher** uses deterministic signals plus **TF-IDF** text similarity. Deep semantic matching is **disabled by default** and does not require paid APIs.

## Install optional dependencies

From `backend/` (after base requirements):

```bash
pip install -r requirements.txt -r requirements-semantic.txt
```

This installs `sentence-transformers` (and its PyTorch dependency). The first run with semantics enabled downloads the configured model from Hugging Face (`SEMANTIC_MODEL_NAME`, default `all-MiniLM-L6-v2`).

## Enable in configuration

In `backend/.env` (see `backend/.env.example`):

```env
SEMANTIC_MODEL_ENABLED=true
# SEMANTIC_MODEL_NAME=all-MiniLM-L6-v2
# SEMANTIC_CACHE_MAX_ENTRIES=256
```

If loading or inference fails, the server logs a **warning** (model name and exception type only — no resume or job text) and falls back to TF-IDF. The API exposes `components.semantic_method` as `sentence_transformer` or `text_similarity_only`; the results UI labels TF-IDF vs embedding-based relevance accordingly.

## Operations notes

- Embedding results are cached in-process with a bounded LRU (`SEMANTIC_CACHE_MAX_ENTRIES`, default `256`).
- Single-instance Render Free: cache is per worker; restarts clear it.
- No OpenAI or other cloud LLM is used for matching scores.