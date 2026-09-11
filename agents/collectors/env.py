"""Tiny .env loader -- stdlib only, no new dependency for one small need.

Reads KEY=VALUE lines from a .env file at the project root (gitignored,
never committed) into os.environ, without overwriting anything already
set in the real environment. Missing file is a no-op, not an error --
collectors that need a token already raise a clear CollectorError when
it's absent.
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
ENV_FILE = ROOT / ".env"


def load_dotenv(path: Path = ENV_FILE) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip())
