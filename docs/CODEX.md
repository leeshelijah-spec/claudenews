# Codex MVP

This fork keeps the existing Claude Code integration intact and adds an experimental Codex integration.

## What the MVP does

- Runs on Codex `SessionStart` and `Stop` lifecycle events.
- Reuses the existing claudenews HTTP news endpoint and `~/.claudenews/config.json` source selection.
- Defaults to Hacker News and GitHub when no source selection exists yet.
- Avoids recently displayed URLs using a small Codex-specific recent-items cache.
- Returns the selected headline to Codex as hook `additionalContext`.
- Stores the latest Codex item in `~/.claudenews/.codex-current-news.json`.
- Adds a `news` skill for reading that cached item.

## Deliberate limitations

This first version does **not** try to reproduce Claude Code's custom rotating status-line HUD. Codex's status-line customization model is different, so forcing the Claude HUD into Codex would couple the project to terminal internals.

The MVP also does not invoke `claude --print`, `codex exec`, or an external model for translation/summarization. This keeps Codex support independent of Claude credentials and avoids recursive agent calls from lifecycle hooks.

The next architectural step should be to extract translation/summarization behind a provider interface so Claude, Codex/OpenAI, or no-model operation can be selected explicitly.

## Layout

```text
.codex-plugin/
  plugin.json
  hooks/hooks.json
  skills/news/SKILL.md
codex/
  codex_news_hook.py
```

The existing `plugin/` directory remains the Claude Code implementation.

## Configuration

The Codex adapter intentionally reads the existing file:

```text
~/.claudenews/config.json
```

Recognized settings in the MVP are:

- `newsEnabled`: set to `false` to disable the hook.
- `apiUrl`: override the claudenews API endpoint.
- `sources`: existing source-selection map; enabled keys are sent to the API.

If `sources` is absent, the adapter requests `hn` and `github`.

## Validation

The hook is designed to fail open. Network errors, malformed configuration, or an empty feed return a successful hook response without blocking Codex.

For a local smoke test, pipe any JSON object to the adapter:

```sh
echo '{}' | python3 codex/codex_news_hook.py stop
```

A successful online run prints JSON with `continue: true` and, when a news item is available, `hookSpecificOutput.additionalContext`.
