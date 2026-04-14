"""Thin OpenAI client wrapper with timeouts and retry.

Uses the official `openai` SDK. Pulled out as a service so handlers
stay free of HTTP details and we can mock this single class in tests.
"""

from __future__ import annotations

import logging
from typing import Any

import httpx
from openai import AsyncOpenAI, APIConnectionError, APITimeoutError, RateLimitError

from .config import settings

log = logging.getLogger(__name__)


class OpenAIService:
    def __init__(self, model: str | None = None, timeout_sec: float = 30.0) -> None:
        if not settings.openai_api_key:
            raise RuntimeError("OPENAI_API_KEY is not configured")
        self._client = AsyncOpenAI(
            api_key=settings.openai_api_key,
            timeout=httpx.Timeout(timeout_sec),
            max_retries=2,
        )
        self._model = model or settings.openai_model

    async def chat(
        self,
        prompt: str,
        *,
        system: str | None = None,
        max_output_tokens: int = 512,
    ) -> str:
        """Single-turn completion. Returns the assistant text or raises."""
        messages: list[dict[str, Any]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        try:
            response = await self._client.chat.completions.create(
                model=self._model,
                messages=messages,
                max_tokens=max_output_tokens,
                temperature=0.7,
            )
        except (APITimeoutError, APIConnectionError) as exc:
            log.warning("OpenAI transient error: %s", exc)
            raise
        except RateLimitError as exc:
            log.warning("OpenAI rate-limited: %s", exc)
            raise

        choice = response.choices[0].message.content if response.choices else ""
        return (choice or "").strip()
