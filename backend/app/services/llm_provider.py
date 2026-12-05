from abc import ABC, abstractmethod
import httpx

from app.core.config import Settings


class LLMProviderError(Exception):
    """Base error raised by LLM provider implementations."""


class ProviderConfigError(LLMProviderError):
    """Raised when provider configuration or API credentials are missing/invalid."""


class ProviderTimeoutError(LLMProviderError):
    """Raised when the provider request times out."""


class ProviderRateLimitError(LLMProviderError):
    """Raised when the provider returns HTTP 429 rate-limit response."""


class ProviderResponseError(LLMProviderError):
    """Raised when the provider returns an unexpected HTTP status or empty payload."""


class LLMProvider(ABC):
    """Minimal provider interface for structured ticket triage."""

    provider_name: str

    @abstractmethod
    async def generate_json(self, system_instruction: str, user_prompt: str) -> str:
        """Send prompts to the LLM and return the raw text/JSON response."""


class GeminiLLMProvider(LLMProvider):
    """Gemini REST API provider using httpx with strict timeout and structured JSON mode."""

    provider_name = "gemini"
    base_url = "https://generativelanguage.googleapis.com/v1beta"

    def __init__(self, api_key: str, model: str, timeout_seconds: float = 20.0) -> None:
        if not api_key or not api_key.strip():
            raise ProviderConfigError("Gemini API key is not configured.")
        self._api_key = api_key.strip()
        self._model = model.strip() or "gemini-2.5-flash"
        self._timeout = timeout_seconds

    async def generate_json(self, system_instruction: str, user_prompt: str) -> str:
        """Call Gemini generateContent endpoint and return response text."""
        url = f"{self.base_url}/models/{self._model}:generateContent"
        payload = {
            "systemInstruction": {
                "parts": [{"text": system_instruction}],
            },
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": user_prompt}],
                }
            ],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json",
            },
        }

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.post(
                    url,
                    headers={
                        "Content-Type": "application/json",
                        "x-goog-api-key": self._api_key,
                    },
                    json=payload,
                )
        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError("LLM provider request timed out.") from exc
        except httpx.HTTPError as exc:
            raise ProviderResponseError("Network error communicating with LLM provider.") from exc

        if response.status_code == 429:
            raise ProviderRateLimitError("LLM provider rate limit exceeded.")
        if response.status_code in (401, 403):
            raise ProviderConfigError("LLM provider rejected the configured credentials.")
        if response.status_code >= 400:
            raise ProviderResponseError(f"LLM provider returned HTTP {response.status_code}.")

        try:
            data = response.json()
            candidates = data.get("candidates") or []
            parts = candidates[0]["content"]["parts"]
            text = "".join(part.get("text", "") for part in parts).strip()
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise ProviderResponseError("LLM provider returned an unreadable response structure.") from exc

        if not text:
            raise ProviderResponseError("LLM provider returned an empty response.")

        return text


def create_llm_provider(settings: Settings) -> LLMProvider | None:
    """Instantiate the configured LLM provider, or return None if unconfigured."""
    provider_name = settings.llm_provider.strip().lower()
    if provider_name == "gemini" and settings.has_valid_api_key:
        return GeminiLLMProvider(
            api_key=settings.gemini_api_key,
            model=settings.llm_model,
            timeout_seconds=settings.llm_timeout_seconds,
        )
    return None
