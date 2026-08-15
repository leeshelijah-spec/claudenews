---
name: news
description: Read the developer-news item cached by the claudenews Codex lifecycle hook.
---

# Developer news

Use this skill when the user asks for the current developer news item shown by claudenews.

The Codex hook stores its latest item at `~/.claudenews/.codex-current-news.json`.
Read that JSON file and present its title, source, score when present, and URL. Do not invent a summary if the cached record does not contain one.

If the file does not exist yet, explain that the news hook needs to run once through a Codex `SessionStart` or `Stop` event.
