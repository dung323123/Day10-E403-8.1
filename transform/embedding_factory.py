from __future__ import annotations

import os


def _resolve_provider(provider: str, model_name: str) -> str:
    p = (provider or "auto").strip().lower()
    if p in {"openai", "sentence-transformers", "auto"}:
        if p != "auto":
            return p
    else:
        raise ValueError("EMBEDDING_PROVIDER must be one of: auto, openai, sentence-transformers")

    model = (model_name or "").strip().lower()
    if model.startswith("text-embedding-") or model.startswith("openai:"):
        return "openai"
    return "sentence-transformers"


def build_embedding_function(embedding_functions, *, provider: str, model_name: str):
    resolved = _resolve_provider(provider, model_name)

    if resolved == "openai":
        api_key = (os.environ.get("OPENAI_API_KEY") or "").strip()
        if not api_key:
            raise ValueError("OPENAI_API_KEY is missing. Set it in .env to use OpenAI embeddings.")
        return (
            embedding_functions.OpenAIEmbeddingFunction(
                api_key=api_key,
                model_name=model_name,
            ),
            resolved,
        )

    try:
        emb = embedding_functions.SentenceTransformerEmbeddingFunction(model_name=model_name)
    except ValueError as e:
        raise ValueError(
            f"{e} (To avoid sentence-transformers, set EMBEDDING_PROVIDER=openai)"
        ) from e
    return emb, resolved
