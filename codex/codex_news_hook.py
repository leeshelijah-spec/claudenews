#!/usr/bin/env python3
"""Codex lifecycle hook adapter for claudenews.

This intentionally does not invoke Claude or another LLM. The MVP reuses the
existing claudenews HTTP feed and local config, picks a fresh item, caches it,
and exposes the headline to Codex through hook additionalContext.

Claude Code integration under plugin/ is unchanged.
"""

from __future__ import annotations

import json
import os
import random
import re
import sys
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlencode

CONFIG_DIR = Path(os.path.expanduser("~/.claudenews"))
CONFIG_FILE = CONFIG_DIR / "config.json"
CURRENT_NEWS_FILE = CONFIG_DIR / ".codex-current-news.json"
RECENT_FILE = CONFIG_DIR / ".codex-recent.json"
LOG_FILE = CONFIG_DIR / "codex-hook.log"
DEFAULT_API = "https://web-olive-three-47.vercel.app"
RECENT_MAX = 20


def log(message: str) -> None:
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        with LOG_FILE.open("a", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%H:%M:%S')}] {message}\n")
    except Exception:
        pass


def load_json(path: Path, default):
    try:
        with path.open(encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def atomic_write_json(path: Path, value) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.tmp.{os.getpid()}")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False)
    os.replace(tmp, path)


def load_config() -> dict:
    value = load_json(CONFIG_FILE, {})
    return value if isinstance(value, dict) else {}


def selected_sources(config: dict) -> list[str]:
    sources = config.get("sources")
    if isinstance(sources, dict):
        enabled = [str(k) for k, v in sources.items() if v]
        if enabled:
            return enabled
    return ["hn", "github"]


def fetch_news(config: dict) -> list[dict]:
    api_url = str(config.get("apiUrl") or DEFAULT_API).rstrip("/")
    params = {"limit": "60", "sources": ",".join(selected_sources(config))}
    url = f"{api_url}/api/news?{urlencode(params)}"
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "claudenews-codex/0.1"},
        method="GET",
    )
    with urllib.request.urlopen(request, timeout=3) as response:
        payload = json.loads(response.read())
    items = payload.get("items") if isinstance(payload, dict) else None
    return [item for item in (items or []) if isinstance(item, dict)]


def load_recent() -> list[str]:
    value = load_json(RECENT_FILE, [])
    return [str(x) for x in value if x] if isinstance(value, list) else []


def remember(url: str) -> None:
    if not url:
        return
    recent = [item for item in load_recent() if item != url]
    atomic_write_json(RECENT_FILE, [url] + recent[: RECENT_MAX - 1])


def choose_item(items: list[dict]) -> dict | None:
    candidates = [item for item in items if item.get("title") and item.get("url")]
    if not candidates:
        return None
    recent = set(load_recent())
    fresh = [item for item in candidates if item.get("url") not in recent]
    return random.choice(fresh or candidates)


def clean_text(value) -> str:
    text = re.sub(r"[\x00-\x1f\x7f]", " ", str(value or ""))
    return re.sub(r"\s+", " ", text).strip()


def format_news(item: dict) -> str:
    title = clean_text(item.get("title"))
    source = clean_text(item.get("source")) or "dev news"
    url = clean_text(item.get("url"))
    score = item.get("score")
    meta = source
    if score not in (None, ""):
        meta += f" · {score} points"
    return f"Dev news: {title} ({meta}) — {url}"


def hook_output(additional_context: str | None = None) -> None:
    output = {"continue": True}
    if additional_context:
        output["hookSpecificOutput"] = {"additionalContext": additional_context}
    print(json.dumps(output, ensure_ascii=False))


def main() -> int:
    event = sys.argv[1] if len(sys.argv) > 1 else "stop"

    # Consume the hook payload even though the MVP does not depend on its
    # fields. This keeps stdin handling compatible with Codex lifecycle hooks.
    try:
        json.load(sys.stdin)
    except Exception:
        pass

    config = load_config()
    if config.get("newsEnabled") is False:
        hook_output()
        return 0

    try:
        item = choose_item(fetch_news(config))
    except Exception as exc:
        log(f"fetch failed: {exc}")
        hook_output()
        return 0

    if not item:
        log("no news item available")
        hook_output()
        return 0

    record = {
        "title": clean_text(item.get("title")),
        "url": clean_text(item.get("url")),
        "source": clean_text(item.get("source")),
        "score": item.get("score"),
        "comments": item.get("comments"),
        "timestamp": int(time.time() * 1000),
        "event": event,
    }
    atomic_write_json(CURRENT_NEWS_FILE, record)
    remember(record["url"])
    context = format_news(record)
    log(f"{event}: {record['title'][:80]}")
    hook_output(context)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
