"""Load project `.env` and wire `OpenAIResponses` with an explicit API key.

Ensures the key from `brand-ai-agent/.env` wins over a stale shell/user
`OPENAI_API_KEY`, and strips common copy-paste issues (quotes, whitespace).
"""

from __future__ import annotations

import os
from pathlib import Path

from agno.models.openai import OpenAIResponses
from dotenv import load_dotenv

_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(_ROOT / ".env", override=True, encoding="utf-8-sig")

_MISSING_KEY_MSG = (
    "OPENAI_API_KEY is not set. Add OPENAI_API_KEY to brand-ai-agent/.env "
    "(see .env.example)."
)


def _normalized_key() -> str | None:
    raw = os.getenv("OPENAI_API_KEY")
    if raw is None:
        return None
    cleaned = raw.strip().strip('"').strip("'")
    if cleaned and cleaned != raw:
        os.environ["OPENAI_API_KEY"] = cleaned
    return cleaned or None


def _require_key() -> str:
    k = _normalized_key()
    if not k:
        raise EnvironmentError(_MISSING_KEY_MSG)
    return k


def ensure_openai_configured() -> None:
    _require_key()


def openai_model(model_id: str) -> OpenAIResponses:
    """Responses API client using the project API key."""
    return OpenAIResponses(id=model_id, api_key=_require_key())
