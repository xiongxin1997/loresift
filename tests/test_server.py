import asyncio
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


class StdioServerTests(unittest.IsolatedAsyncioTestCase):
    async def test_explore_configured_vault(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "临时知识库"
            root.mkdir()
            note = root / "部署流程.md"
            excerpt = "启动前端前先确认服务端口。"
            note.write_text(f"# 本地启动\n\n{excerpt}\n", encoding="utf-8")
            server = StdioServerParameters(
                command=sys.executable,
                args=[
                    "-m", "loresift", "serve", str(root),
                    "--db", str(Path(tmp) / "index.sqlite3"),
                ],
                cwd=Path(__file__).resolve().parents[1],
            )
            async with (
                asyncio.timeout(30),
                stdio_client(server) as (reader, writer),
                ClientSession(reader, writer) as session,
            ):
                await session.initialize()
                tools = (await session.list_tools()).tools
                self.assertEqual([tool.name for tool in tools], ["memory_explore"])
                tool = tools[0]
                self.assertTrue(tool.annotations.readOnlyHint)
                params = tool.inputSchema["properties"]
                self.assertEqual(set(params), {"query", "limit"})
                self.assertEqual(params["limit"]["default"], 3)

                error = await session.call_tool(
                    "memory_explore", {"query": "启动前端", "limit": 0}
                )
                self.assertTrue(error.isError)

                result = await session.call_tool("memory_explore", {"query": "启动前端"})
                self.assertFalse(result.isError, result.content)
                self.assertIsNone(result.structuredContent)
                self.assertEqual(len(result.content), 1)
                text = result.content[0].text
                self.assertIn(note.name, text)
                self.assertEqual(text.count(excerpt), 1)
