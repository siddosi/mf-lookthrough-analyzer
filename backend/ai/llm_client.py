"""Free-tier Google Gemini 2.5 Flash client with graceful fallback."""

from __future__ import annotations

import os
from typing import TypeVar

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel

load_dotenv()

T = TypeVar("T", bound=BaseModel)
DEFAULT_GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")


def resolve_api_key(override_key: str | None = None) -> str | None:
    """Resolve Gemini API key from explicit override or environment variables."""
    if override_key and override_key.strip():
        return override_key.strip()
    for env_name in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        val = os.environ.get(env_name, "").strip()
        if val:
            return val
    return None


def get_gemini_client(override_key: str | None = None) -> genai.Client | None:
    """Create a Gemini client if an API key is configured, otherwise return None."""
    key = resolve_api_key(override_key)
    if not key:
        return None
    return genai.Client(api_key=key)


def generate_structured(
    prompt: str,
    response_schema: type[T],
    api_key: str | None = None,
    model: str = DEFAULT_GEMINI_MODEL,
) -> T | None:
    """Call Gemini 2.5 Flash with strict Pydantic structured JSON output."""
    client = get_gemini_client(api_key)
    if client is None:
        return None
    response = client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=response_schema,
            temperature=0.0,
        ),
    )
    if not response.text:
        return None
    return response_schema.model_validate_json(response.text)
