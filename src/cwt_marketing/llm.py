from __future__ import annotations

import json
from typing import Any, TypeVar

from openai import (
    APIConnectionError,
    APITimeoutError,
    InternalServerError,
    OpenAI,
    RateLimitError,
)
from pydantic import BaseModel
from tenacity import Retrying, retry_if_exception_type, stop_after_attempt, wait_exponential

from .config import Settings

T = TypeVar("T", bound=BaseModel)

RETRIABLE_LLM_ERRORS = (
    APIConnectionError,
    APITimeoutError,
    InternalServerError,
    RateLimitError,
    TimeoutError,
    ConnectionError,
)


class LLMService:
    def __init__(self, settings: Settings, client: OpenAI | None = None):
        self.settings = settings
        self.client = client or OpenAI(
            api_key=settings.require_openai_key(),
            base_url=settings.llm_base_url,
            timeout=settings.project.llm.timeout_seconds,
        )

    def json_completion(
        self,
        *,
        system: str,
        prompt: str,
        schema: type[T] | None = None,
    ) -> T | dict[str, Any]:
        retrying = Retrying(
            stop=stop_after_attempt(self.settings.project.llm.max_retries),
            wait=wait_exponential(multiplier=1, min=1, max=8),
            retry=retry_if_exception_type(RETRIABLE_LLM_ERRORS),
            reraise=True,
        )
        for attempt in retrying:
            with attempt:
                return self._json_completion_once(system=system, prompt=prompt, schema=schema)
        raise RuntimeError("LLM retry loop ended without a result")

    def _json_completion_once(
        self,
        *,
        system: str,
        prompt: str,
        schema: type[T] | None,
    ) -> T | dict[str, Any]:
        schema_instruction = (
            f"\nReturn JSON matching this schema exactly:\n{json.dumps(schema.model_json_schema())}"
            if schema
            else "\nReturn one valid JSON object and no markdown."
        )
        response = self.client.chat.completions.create(
            model=self.settings.llm_model,
            temperature=self.settings.project.llm.temperature,
            max_tokens=self.settings.project.llm.max_output_tokens,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": system + schema_instruction},
                {"role": "user", "content": prompt},
            ],
        )
        content = response.choices[0].message.content
        if not content:
            raise RuntimeError("The configured LLM returned an empty response")
        parsed = json.loads(content)
        return schema.model_validate(parsed) if schema else parsed
