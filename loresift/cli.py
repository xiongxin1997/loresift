"""LoreSift command line."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys

from .engine import explore, render
from .index import KINDS, connect, locations, refresh


def main() -> int:
    parser = argparse.ArgumentParser(prog="loresift", description="本地 Markdown 和 Obsidian 检索")
    parser.add_argument("--version", action="version", version="%(prog)s 0.1.0")
    commands = parser.add_subparsers(dest="command", required=True, metavar="命令")
    for name, help_text in [
        ("index", "创建或增量更新索引"),
        ("search", "自动更新索引并检索原文"),
        ("serve", "通过 MCP stdio 提供只读检索"),
    ]:
        command = commands.add_parser(name, help=help_text, description=help_text)
        command.add_argument("root", type=Path, help="知识库目录")
        command.add_argument("--kind", choices=KINDS, default="auto", help="默认自动识别 .obsidian")
        command.add_argument("--db", type=Path, help="库外的 SQLite 索引路径，默认按库分开缓存")
        if name == "index":
            command.add_argument("--rebuild", action="store_true", help="重新解析所有笔记")
        if name == "search":
            command.add_argument("query", nargs="+", help="问题或关键词")
            command.add_argument("--limit", type=int, default=3, help="返回条数 1–10，默认 3")
        if name != "serve":
            command.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args()
    try:
        root, db, kind = locations(args.root, args.db, args.kind)
        if args.command == "serve":
            from .server import serve

            serve(root, db, kind)
            return 0
        if args.command == "index":
            with closing(connect(db)) as con:
                data = refresh(con, root, kind, args.rebuild)
            data["db"] = str(db)
            output = (
                f'{kind} · {data["documents"]} 篇笔记 · {data["blocks"]} 个内容块\n'
                f'重新解析 {data["changed"]}，移除 {data["removed"]}，跳过 {len(data["skipped"])}\n'
                f'索引 {db}'
            )
        else:
            data = explore(root, db, kind, " ".join(args.query), args.limit)
            output = render(data)
        print(json.dumps(data, ensure_ascii=False) if args.json else output)
        return 0
    except (OSError, ValueError, sqlite3.Error) as error:
        print(f"loresift: {error}", file=sys.stderr)
        return 1
