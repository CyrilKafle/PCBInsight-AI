"""Local settings for the optional LLM layer.

Everything here lives on the user's own machine: environment variables, or
`backend/.env` (gitignored, never committed). The repository holds no API key,
no model name and no prices; `backend/.env.example` lists the variables.

    ANTHROPIC_API_KEY                  API key (or sign in with `ant auth login`)
    PCBINSIGHT_MODEL                   model ID to call, from the provider's model list
    PCBINSIGHT_PRICE_INPUT_PER_MTOK    USD per million input tokens (validation script)
    PCBINSIGHT_PRICE_OUTPUT_PER_MTOK   USD per million output tokens (validation script)
"""

from __future__ import annotations

import os
from pathlib import Path

MODEL_VAR = "PCBINSIGHT_MODEL"
PRICE_INPUT_VAR = "PCBINSIGHT_PRICE_INPUT_PER_MTOK"
PRICE_OUTPUT_VAR = "PCBINSIGHT_PRICE_OUTPUT_PER_MTOK"
# Tests point this at a missing file so they never read the real one.
ENV_FILE_VAR = "PCBINSIGHT_ENV_FILE"

_DEFAULT_ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


def env_file() -> Path:
    override = os.environ.get(ENV_FILE_VAR)
    return Path(override) if override else _DEFAULT_ENV_FILE


def load_local_env() -> None:
    """Copy non-empty values from backend/.env into the environment. Variables
    already set win, and empty values are skipped (an empty ANTHROPIC_API_KEY
    would otherwise hide an `ant auth login` profile)."""
    path = env_file()
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip().strip('"').strip("'")
        if value:
            os.environ.setdefault(key.strip(), value)


def api_model() -> str | None:
    load_local_env()
    return os.environ.get(MODEL_VAR) or None


def api_prices() -> dict[str, float] | None:
    """{"input": ..., "output": ...} in USD per million tokens, or None if
    either price is missing or not a number."""
    load_local_env()
    try:
        return {"input": float(os.environ[PRICE_INPUT_VAR]), "output": float(os.environ[PRICE_OUTPUT_VAR])}
    except (KeyError, ValueError):
        return None
