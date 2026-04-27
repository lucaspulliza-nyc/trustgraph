"""
Configuration for the Readwise → Obsidian research digest pipeline.

All secrets are read from environment variables. File paths can be
overridden via env vars or left at sensible defaults.
"""

import os
from pathlib import Path

READWISE_TOKEN = os.environ.get("READWISE_TOKEN", "")

OBSIDIAN_VAULT_PATH = Path(
    os.environ.get("OBSIDIAN_VAULT_PATH", os.path.expanduser("~/obsidian-vault"))
)

ARTICLES_FOLDER = OBSIDIAN_VAULT_PATH / os.environ.get(
    "ARTICLES_SUBFOLDER", "Research/Articles"
)
PODCASTS_FOLDER = OBSIDIAN_VAULT_PATH / os.environ.get(
    "PODCASTS_SUBFOLDER", "Research/Podcasts"
)
STOCKS_FOLDER = OBSIDIAN_VAULT_PATH / os.environ.get(
    "STOCKS_SUBFOLDER", "Research/Stocks"
)
DIGEST_FOLDER = OBSIDIAN_VAULT_PATH / os.environ.get(
    "DIGEST_SUBFOLDER", "Research/Digests"
)
STATE_DIR = Path(
    os.environ.get(
        "DIGEST_STATE_DIR",
        os.path.expanduser("~/.readwise-digest-state"),
    )
)

STATE_FILE = STATE_DIR / "last_sync.json"

ANTHROPIC_MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-20250514")

TAGS_TAXONOMY = {
    "companies": "Known public / private companies (use official ticker or full name)",
    "sectors": "GICS-style sectors or sub-industries (e.g. Semiconductors, SaaS, Biotech)",
    "mega_trends": "Secular macro themes (e.g. AI, Deglobalization, Energy Transition, Aging Demographics)",
}
