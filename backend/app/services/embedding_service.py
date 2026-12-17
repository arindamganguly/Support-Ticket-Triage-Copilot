from abc import ABC, abstractmethod
import hashlib
import math
import re
import struct

import httpx

from app.core.config import Settings

LOCAL_EMBEDDING_DIM = 384

_STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did", "will", "would", "could",
    "should", "may", "might", "can", "to", "of", "in", "for", "on", "with",
    "at", "by", "from", "as", "into", "about", "or", "and", "but", "if",
    "then", "than", "so", "that", "this", "these", "those", "it", "its",
    "my", "our", "your", "their", "we", "you", "they", "i", "me", "us",
}


class EmbeddingProviderError(Exception):
    """Base error raised by embedding providers."""


class EmbeddingConfigError(EmbeddingProviderError):
    """Raised when embedding provider credentials or configuration are invalid."""


class EmbeddingTimeoutError(EmbeddingProviderError):
    """Raised when the embedding API request times out."""


class EmbeddingRateLimitError(EmbeddingProviderError):
    """Raised when the embedding provider returns HTTP 429."""


class EmbeddingResponseError(EmbeddingProviderError):
    """Raised when the embedding provider returns an invalid response."""


def normalize_l2(vector: list[float]) -> list[float]:
    """Normalize a float vector to unit L2 length."""
    norm = math.sqrt(sum(v * v for v in vector))
    if norm <= 1e-12:
        return [0.0 for _ in vector]
    return [round(v / norm, 8) for v in vector]


class EmbeddingProvider(ABC):
    """Backend-only embedding provider interface."""

    provider_name: str
    model_name: str
    default_similarity_threshold: float

    @abstractmethod
    async def embed_texts(
        self,
        texts: list[str],
        *,
        task_type: str = "RETRIEVAL_DOCUMENT",
    ) -> list[list[float]]:
        """Generate normalized embedding vectors for a list of text chunks."""

    async def embed_query(self, query: str) -> list[float]:
        """Generate a normalized embedding vector for a retrieval query."""
        vectors = await self.embed_texts([query], task_type="RETRIEVAL_QUERY")
        return vectors[0]


class GeminiEmbeddingProvider(EmbeddingProvider):
    """Google Gemini Embedding REST API provider using httpx batch requests."""

    provider_name = "gemini"
    base_url = "https://generativelanguage.googleapis.com/v1beta"
    default_similarity_threshold = 0.45

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "gemini-embedding-001",
        timeout_seconds: float = 20.0,
        batch_size: int = 50,
    ) -> None:
        if not api_key or not api_key.strip():
            raise EmbeddingConfigError("Gemini embedding API key is not configured.")
        self._api_key = api_key.strip()
        self.model_name = model.strip() or "gemini-embedding-001"
        self._timeout = timeout_seconds
        self._batch_size = max(1, min(100, batch_size))

    async def embed_texts(
        self,
        texts: list[str],
        *,
        task_type: str = "RETRIEVAL_DOCUMENT",
    ) -> list[list[float]]:
        if not texts:
            return []

        model_resource = (
            self.model_name
            if self.model_name.startswith("models/")
            else f"models/{self.model_name}"
        )
        url = f"{self.base_url}/{model_resource}:batchEmbedContents"
        all_vectors: list[list[float]] = []

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            for offset in range(0, len(texts), self._batch_size):
                batch = texts[offset : offset + self._batch_size]
                payload = {
                    "requests": [
                        {
                            "model": model_resource,
                            "content": {"parts": [{"text": text}]},
                            "taskType": task_type,
                        }
                        for text in batch
                    ]
                }

                try:
                    response = await client.post(
                        url,
                        headers={
                            "Content-Type": "application/json",
                            "x-goog-api-key": self._api_key,
                        },
                        json=payload,
                    )
                except httpx.TimeoutException as exc:
                    raise EmbeddingTimeoutError(
                        "Embedding provider request timed out."
                    ) from exc
                except httpx.HTTPError as exc:
                    raise EmbeddingResponseError(
                        "Network error communicating with embedding provider."
                    ) from exc

                if response.status_code == 429:
                    raise EmbeddingRateLimitError(
                        "Embedding provider rate limit exceeded."
                    )
                if response.status_code in (401, 403):
                    raise EmbeddingConfigError(
                        "Embedding provider rejected the configured API credentials."
                    )
                if response.status_code >= 400:
                    raise EmbeddingResponseError(
                        f"Embedding provider returned HTTP {response.status_code}."
                    )

                try:
                    data = response.json()
                    embeddings = data.get("embeddings") or []
                    if len(embeddings) != len(batch):
                        raise ValueError("Embedding count mismatch.")
                    for item in embeddings:
                        values = item.get("values")
                        if not isinstance(values, list) or not values:
                            raise ValueError("Missing vector values.")
                        all_vectors.append(normalize_l2([float(x) for x in values]))
                except (ValueError, TypeError, KeyError) as exc:
                    raise EmbeddingResponseError(
                        "Embedding provider returned an unreadable vector payload."
                    ) from exc

        return all_vectors


def _stem_token(token: str) -> str:
    """Lightweight deterministic English suffix normalizer for local lexical vectors."""
    if len(token) <= 4:
        return token
    for suffix in ("ation", "ment", "ness", "able", "ible", "ing", "ies", "ied", "ed", "es", "s"):
        if token.endswith(suffix) and len(token) - len(suffix) >= 3:
            if suffix == "ies":
                return token[:-3] + "y"
            if suffix == "ied":
                return token[:-3] + "y"
            return token[: -len(suffix)]
    return token


def _hash_feature(feature: str, dim: int) -> tuple[int, float]:
    digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
    raw = struct.unpack("<Q", digest)[0]
    bucket = raw % dim
    sign = 1.0 if ((raw >> 63) & 1) == 0 else -1.0
    return bucket, sign


class LocalLexicalEmbeddingProvider(EmbeddingProvider):
    """Deterministic local feature-hashed lexical embedding fallback when no API key is configured."""

    provider_name = "local_lexical_fallback"
    model_name = "local-hashed-lexical-v1"
    default_similarity_threshold = 0.24

    def __init__(self, dim: int = LOCAL_EMBEDDING_DIM) -> None:
        self._dim = dim

    def _embed_one(self, text: str) -> list[float]:
        vec = [0.0] * self._dim
        raw_tokens = re.findall(r"[a-z0-9]+", text.lower())
        tokens = [_stem_token(tok) for tok in raw_tokens if tok not in _STOPWORDS]
        if not tokens:
            tokens = raw_tokens

        for tok in tokens:
            idx, sign = _hash_feature(f"w:{tok}", self._dim)
            vec[idx] += sign * 1.0

        for idx_pos in range(len(tokens) - 1):
            bigram = f"b:{tokens[idx_pos]}_{tokens[idx_pos + 1]}"
            idx, sign = _hash_feature(bigram, self._dim)
            vec[idx] += sign * 0.8

        for tok in tokens:
            if len(tok) >= 4:
                for pos in range(len(tok) - 2):
                    trigram = f"c:{tok[pos : pos + 3]}"
                    idx, sign = _hash_feature(trigram, self._dim)
                    vec[idx] += sign * 0.35

        return normalize_l2(vec)

    async def embed_texts(
        self,
        texts: list[str],
        *,
        task_type: str = "RETRIEVAL_DOCUMENT",
    ) -> list[list[float]]:
        return [self._embed_one(text) for text in texts]


def create_embedding_provider(settings: Settings) -> EmbeddingProvider:
    """Create the configured embedding provider, or transparent local fallback if unconfigured."""
    provider_name = settings.embedding_provider.strip().lower()
    if provider_name == "gemini" and settings.has_valid_embedding_key:
        return GeminiEmbeddingProvider(
            api_key=settings.resolved_embedding_api_key,
            model=settings.embedding_model,
            timeout_seconds=settings.llm_timeout_seconds,
        )
    return LocalLexicalEmbeddingProvider()
