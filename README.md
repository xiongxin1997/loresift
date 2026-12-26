# LoreSift

**English** · [简体中文](README.zh-CN.md)

Local knowledge search for AI agents. Point LoreSift at a Markdown or Obsidian notes folder and get the relevant excerpts, file paths, headings, and line numbers through a CLI or MCP.

LoreSift runs on SQLite FTS5 and supports Chinese and English queries. It updates the index as notes change. Searching requires no model, API key, or database service.

![LoreSift architecture from local Markdown and Obsidian notes through SQLite FTS5 to CLI and MCP results.](docs/images/overview.png)

## Get started

Use Python 3.11 or later with SQLite FTS5 and [uv](https://docs.astral.sh/uv/). Install the tagged release:

```sh
uv tool install 'git+https://github.com/xiongxin1997/loresift.git@v0.1.0'
loresift --version
```

Point it at a directory of Markdown files or the root of an Obsidian vault:

```sh
loresift index "/path/to/notes"
loresift search "/path/to/notes" "release checklist"
```

The first search can also build the index. Use `--json` for structured locations and full matching blocks.

## Connect Codex

```sh
codex mcp add loresift -- loresift serve "/path/to/notes"
```

Open a new conversation and ask Codex to use `memory_explore` to find a topic in those notes. If Codex cannot find the command, use the absolute path to the executable. See the [MCP setup and tool reference](docs/mcp.md) for a generic stdio configuration.

![MCP example showing a query and the matching source excerpt with its file path, heading, and line numbers.](docs/images/mcp-search.png)

## How it works

1. Parse Markdown into source-addressable blocks, preserving their heading hierarchy and line numbers.
2. Index words and Chinese character pairs in SQLite. Obsidian links, aliases, and tags help match terms.
3. Rank matching blocks and return a bounded excerpt from each. Each search refreshes changed files and removes stale index entries.

![Incremental index flow showing how new and changed notes are indexed, unchanged notes are reused, and deleted notes are removed from the index.](docs/images/incremental-index.png)

V0.1 supports lexical search in local notes. See the [CLI and index reference](docs/cli.md) for supported inputs, storage, and options.

## Docs and releases

- [CLI and index reference](docs/cli.md)
- [MCP setup and tool reference](docs/mcp.md)
- [Contributing](CONTRIBUTING.md)
- [Changelog](CHANGELOG.md) and [GitHub releases](https://github.com/xiongxin1997/loresift/releases)
- [MIT license](LICENSE)
