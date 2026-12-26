# CLI and index reference

```text
loresift index ROOT [--kind auto|markdown|obsidian] [--db PATH] [--rebuild] [--json]
loresift search ROOT QUERY [--limit N] [--kind auto|markdown|obsidian] [--db PATH] [--json]
loresift serve ROOT [--kind auto|markdown|obsidian] [--db PATH]
```

| Command | What it does |
| --- | --- |
| `index` | Creates or updates the index and reports how many files changed. Use `--rebuild` to reparse every note. |
| `search` | Updates the index and returns up to three matches by default. Use `--limit` to request 1–10 matches. |
| `serve` | Starts the MCP server over stdio for the selected notes directory. |

All three commands accept a root directory. Auto mode selects Obsidian if `ROOT/.obsidian` exists. Use `--kind` to choose explicitly.

## Search results

Default output includes the note path relative to the root, one-based line numbers, a heading, and an excerpt. `search --json` returns the query, the source mode, full matching blocks, and files skipped for encoding. When there are no matches, the JSON result list is empty. If a natural-language question misses, retry with two or three distinctive terms.

## Indexed files and storage

LoreSift reads UTF-8 `.md` and `.markdown` files. It skips hidden paths, symbolic links, `node_modules`, and non-UTF-8 notes. Document titles, headings, aliases, tags, and Obsidian link text contribute search terms.

The index contains note text. It lives under `$XDG_CACHE_HOME/loresift/` or `~/.cache/loresift/` when the variable is unset. Use `--db` to select a path outside the notes directory. An index belongs to one root and one source mode. Remove its cache file while LoreSift is idle to build it from scratch on the next query.
