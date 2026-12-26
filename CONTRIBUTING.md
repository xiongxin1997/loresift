# Contributing to LoreSift

## Run locally

Use Python 3.11 or later with SQLite FTS5 and uv:

```sh
uv sync --locked
uv run --locked python -m unittest discover -s tests -v
uv build --wheel
```

The tests use temporary notes and exercise Markdown parsing, index updates, CLI search, and MCP over stdio.

## Report a search issue

Include a small synthetic Markdown example, the query, what LoreSift returned, and what you expected. If the issue depends on the environment, include the operating system, Python version, and `loresift --version`. Use invented notes and paths when sharing a reproduction.
