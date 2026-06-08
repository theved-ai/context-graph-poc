from __future__ import annotations

import hashlib
import json
import os
from datetime import timedelta
from pathlib import Path

REPO = "langchain-ai/langgraph"
DELTA_INITIAL = timedelta(minutes=10)

EXTERNAL_LABELS = [label.strip() for label in os.getenv("CG_EXTERNAL_LABELS", "external").split(",") if label.strip()]
INTERNAL_LABELS = [label.strip() for label in os.getenv("CG_INTERNAL_LABELS", "internal").split(",") if label.strip()]

BOT_ALLOWLIST = {
    "github-actions[bot]",
    "stale[bot]",
    "dependabot[bot]",
    "codecov[bot]",
    "vercel[bot]",
}

PR_LINK_REGEX = r"\b(?:fixes|closes|resolves|fix|close|resolve)\s+#(\d+)\b"

FILE_EXTENSIONS = {
    ".py", ".pyi", ".toml", ".md", ".rst", ".txt",
    ".ts", ".tsx", ".js", ".jsx",
    ".json", ".yaml", ".yml",
    ".sh", ".sql", ".ipynb",
    ".cfg", ".ini",
}

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "anthropic/claude-haiku-4.5")
FILE_EXTRACT_PROMPT_VERSION = "v1"
DECISIVE_SIGNAL_VERSION = "v2"
CLOSURE_RULE_VERSION = "v2"
TRAJECTORY_RULE_VERSION = "v2"

DATA_DIR = Path(os.getenv("CG_DATA_DIR", "data")).resolve()
CACHE_DIR = DATA_DIR / "cache"
LLM_CACHE_DIR = DATA_DIR / "llm_cache"

PG_DSN = os.getenv("PG_DSN", "postgresql+psycopg://cg:cg@localhost:5432/cg")
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")

LOG_FORMAT = os.getenv("LOG_FORMAT", "pretty")
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")


def _config_hash() -> str:
    payload = json.dumps(
        {
            "delta_initial_s": int(DELTA_INITIAL.total_seconds()),
            "external_labels": sorted(EXTERNAL_LABELS),
            "internal_labels": sorted(INTERNAL_LABELS),
            "bot_allowlist": sorted(BOT_ALLOWLIST),
            "file_extract_prompt_version": FILE_EXTRACT_PROMPT_VERSION,
            "openrouter_model": OPENROUTER_MODEL,
            "decisive_signal_version": DECISIVE_SIGNAL_VERSION,
            "closure_rule_version": CLOSURE_RULE_VERSION,
            "trajectory_rule_version": TRAJECTORY_RULE_VERSION,
        },
        sort_keys=True,
    ).encode()
    return hashlib.sha1(payload).hexdigest()[:10]


SCHEMA_VERSION = f"langgraph-mention-routing-v0.1-{_config_hash()}"
