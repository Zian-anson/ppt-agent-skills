#!/usr/bin/env python3
"""Minimal config stub for PPT Agent v5 — TTS/narration support.

Provides the config functions needed by notes_to_audio.py without
requiring ppt-master's full config.py. Can be replaced with the
full config.py if all ppt-master features are needed.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

SKILL_DIR = Path(__file__).resolve().parent
REPO_ROOT = SKILL_DIR.parent
USER_CONFIG_DIR = Path.home() / '.ppt-agent'


def get_env_candidates() -> list[Path]:
    return [
        Path.cwd() / '.env',
        REPO_ROOT / '.env',
        USER_CONFIG_DIR / '.env',
    ]


def resolve_env_path() -> Path:
    for candidate in get_env_candidates():
        if candidate.exists():
            return candidate
    return get_env_candidates()[0]


def strip_env_quotes(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return value[1:-1]
    return value


def strip_inline_env_comment(value: str) -> str:
    in_quote = False
    quote_char = None
    for i, ch in enumerate(value):
        if ch in ("'", '"'):
            if not in_quote:
                in_quote = True
                quote_char = ch
            elif ch == quote_char:
                in_quote = False
        elif ch == '#' and not in_quote:
            return value[:i].rstrip()
    return value


def load_prefixed_env_file(
    prefixes: tuple[str, ...],
    *,
    deprecated_keys: Optional[dict[str, str]] = None,
) -> Optional[Path]:
    env_path = resolve_env_path()
    if not env_path.exists():
        return None
    deprecated_keys = deprecated_keys or {}
    with env_path.open('r', encoding='utf-8') as fh:
        for lineno, raw_line in enumerate(fh, start=1):
            line = raw_line.strip()
            if not line or line.startswith('#'):
                continue
            if line.startswith('export '):
                line = line[7:].lstrip()
            if '=' not in line:
                raise ValueError(f"Invalid line in {env_path}:{lineno}. Expected KEY=VALUE.")
            key, value = line.split('=', 1)
            key = key.strip()
            if not key:
                raise ValueError(f"Invalid line in {env_path}:{lineno}. Missing variable name.")
            if not any(key.startswith(prefix) for prefix in prefixes):
                continue
            if key in deprecated_keys:
                raise ValueError(f"Unsupported key in {env_path}:{lineno}: {key}\n{deprecated_keys[key]}")
            cleaned = strip_inline_env_comment(value).strip()
            os.environ.setdefault(key, strip_env_quotes(cleaned))
    return env_path


# For pptx_dimensions.py compatibility
CANVAS_FORMATS = {
    'ppt169': {'name': 'PPT 16:9', 'dimensions': '1280×720', 'viewbox': '0 0 1280 720'},
    'ppt43': {'name': 'PPT 4:3', 'dimensions': '1024×768', 'viewbox': '0 0 1024 768'},
}
