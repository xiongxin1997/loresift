"""Expose the configured knowledge base over MCP stdio."""

from pathlib import Path

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from .engine import explore, render


def serve(root: Path, db: Path, kind: str) -> None:
    server = FastMCP("LoreSift", log_level="WARNING")

    @server.tool(
        annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False),
        # Return excerpts once, without a second copy in structuredContent.
        structured_output=False,
    )
    def memory_explore(query: str, limit: int = 3) -> str:
        """Search the configured notes by question or keywords.

        Return up to `limit` excerpts with sources (1–10, default 3).
        """
        return render(explore(root, db, kind, query, limit))

    server.run(transport="stdio")
