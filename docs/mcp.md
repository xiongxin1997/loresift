# MCP setup and tool reference

## Setup

Install LoreSift from the [quick start](../README.md). In Codex, register the server with the notes directory it should search:

```sh
codex mcp add loresift -- loresift serve "/path/to/notes"
codex mcp get loresift
```

Start a new conversation to load the server. Use an absolute executable path if the client cannot find `loresift`.

For MCP clients that accept an `mcpServers` object, replace the two paths in this stdio example:

```json
{
  "mcpServers": {
    "loresift": {
      "command": "/absolute/path/to/loresift",
      "args": ["serve", "/absolute/path/to/notes"]
    }
  }
}
```

For a source checkout, the executable is `.venv/bin/loresift` on macOS and Linux or `.venv/Scripts/loresift.exe` on Windows. For a `uv tool install`, find its directory with `uv tool dir --bin`.

## Tool

LoreSift exposes one read-only note search tool, `memory_explore`.

| Argument | Meaning |
| --- | --- |
| `query` | Required. A question or a few keywords. |
| `limit` | Optional. Maximum number of excerpts, from 1 to 10. Defaults to 3. |

The result contains relevant original excerpts, relative file paths, headings, and line numbers. The CLI equivalent is `loresift search ROOT QUERY`. Verify enough surrounding text before acting on a short excerpt.

The server searches the root chosen when it starts and refreshes its local index as needed. It reads the selected notes without editing them. The client can pass returned excerpts to its model, so choose a directory appropriate for that client.
