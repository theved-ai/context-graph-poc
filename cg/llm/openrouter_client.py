from __future__ import annotations

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from .. import config
from ..exceptions import ConfigError, NetworkError, RateLimited


class OpenRouterLlmClient:
    def __init__(self, api_key: str | None = None, model: str | None = None, timeout: float = 60.0):
        self._api_key = api_key or config.OPENROUTER_API_KEY
        if not self._api_key:
            raise ConfigError("OPENROUTER_API_KEY not set")
        self._model = model or config.OPENROUTER_MODEL
        self._client = httpx.Client(
            base_url=config.OPENROUTER_BASE_URL,
            timeout=timeout,
            headers={"Authorization": f"Bearer {self._api_key}"},
        )

    @retry(
        retry=retry_if_exception_type((RateLimited, NetworkError)),
        wait=wait_exponential(multiplier=2, min=2, max=60),
        stop=stop_after_attempt(4),
        reraise=True,
    )
    def complete(self, prompt: str, *, model: str | None = None, system: str | None = None) -> str:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        try:
            r = self._client.post(
                "/chat/completions",
                json={"model": model or self._model, "messages": messages, "temperature": 0},
            )
        except httpx.RequestError as e:
            raise NetworkError(cause=e) from e
        if r.status_code == 429:
            raise RateLimited(retry_after=int(r.headers.get("retry-after", "0") or 0))
        if r.status_code >= 500:
            raise NetworkError(cause=Exception(f"openrouter {r.status_code}"))
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]
