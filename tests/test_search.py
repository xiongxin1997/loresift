import json
import sqlite3
import subprocess
import sys
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from loresift.engine import explore, render
from loresift.index import connect, locations, refresh


class SearchTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name).resolve()
        self.root = self.base / "测试 笔记"
        self.root.mkdir()
        self.db = self.base / "index.sqlite3"

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(text, encoding="utf-8")
        return path

    def search(self, query, **kwargs):
        return explore(*locations(self.root, self.db, "auto"), query, **kwargs)

    def index(self, rebuild=False):
        with closing(connect(self.db)) as con:
            return refresh(con, self.root, "markdown", rebuild)

    def test_incremental_update_move_delete_and_rebuild(self):
        first = self.write("first.MD", "before")
        self.write("sub/keep.markdown", "preserved")
        self.assertEqual(self.index()["changed"], 2)
        self.assertEqual(self.index()["changed"], 0)
        self.assertEqual(self.index(rebuild=True)["changed"], 2)
        first.write_text("after edit", encoding="utf-8")
        self.assertEqual(self.search("before")["results"], [])
        moved = first.rename(self.root / "moved.md")
        hits = self.search("after")["results"]
        self.assertEqual([r["path"] for r in hits], ["moved.md"])
        moved.unlink()
        self.assertEqual(self.search("after")["results"], [])
        self.assertEqual(self.index()["blocks"], 1)
        self.assertEqual(self.search("preserved")["results"][0]["path"], "sub/keep.markdown")

    def test_failure_rolls_back_previous_version(self):
        file = self.write("a.md", "original")
        self.index()
        file.write_text("replacement", encoding="utf-8")
        with patch("loresift.index.parse_markdown", side_effect=OSError("read failed")):
            with self.assertRaises(OSError):
                self.index()
        with closing(connect(self.db)) as con:
            self.assertEqual(con.execute("SELECT text FROM blocks").fetchone()[0], "original")
        self.assertEqual(self.search("replacement")["results"][0]["text"], "replacement")

    def test_auto_kind_obsidian_fields_and_lines(self):
        (self.root / ".obsidian").mkdir()
        self.write("docs/入门.md", "---\naliases: [Voyager]\ntags: [深空]\n---\n"
                   "# 首页\n## 任务\n第一步见 [[轨道部署|Orbiter]] #航行/指南\n")
        for term in ("voyager", "深空", "任务", "轨道部署", "Orbiter", "指南", "入门"):
            with self.subTest(term=term):
                result = self.search(term)
                self.assertEqual(result["kind"], "obsidian")
                hit, = result["results"]
                self.assertEqual(hit["heading"], "首页 > 任务")
                self.assertIn("docs/入门.md:7", render(result))
                self.assertNotIn("aliases:", hit["text"])

    def test_queries_and_noisy_matches(self):
        self.write("A.md", "# IDEA MCP 启动\n通过 IDEA MCP 在集成终端启动前端。")
        self.write("B.md", "# IntelliJ IDEA\n快捷键切换为 Eclipse。")
        self.write("C.md", "# 数据统计\n统计个人数据。")
        for query, expected in (("如何通过 IDEA MCP 启动前端？", "A.md"),
                                ("IDEA 怎么切换到 Eclipse 快捷键？", "B.md")):
            hits = self.search(query)["results"]
            self.assertEqual([h["path"] for h in hits], [expected])
        self.assertFalse(self.search("冥王星探测器的轨道观测数据统计")["results"])
        self.assertFalse(self.search('"(ghost)*" OR missing:NOT')["results"])
        self.assertEqual(len(self.search("ＩＤＥＡ", limit=1)["results"]), 1)
        self.assertEqual(self.search("idea")["results"], self.search("IDEA")["results"])

    def test_long_lines_and_identical_answers(self):
        self.write("家用电脑.md", "# 自动同步\n关闭")
        self.write("公司电脑.md", "# 自动同步\n关闭")
        self.assertEqual(len(self.search("自动同步")["results"]), 2)
        self.write("long.md", "我的常用工具" + "甲" * 600 + " Git 提交前先确认授权。")
        self.assertIn("Git 提交前", render(self.search("我的 Git 提交规则是什么")))
        self.write("cut.md", "甲" * 1199 + "离线模式")
        self.assertIn("离线模式", render(self.search("离线")))

    def test_hidden_paths_bad_encoding_and_symlinks(self):
        self.write(".obsidian/cache.md", "hidden")
        self.write(".hidden.md", "hidden")
        self.write("bad.md", "ok").write_bytes(b"\xff\xfe")
        self.write("node_modules/library/README.md", "hidden")
        other = self.base / "other"
        other.mkdir()
        (other / "other.md").write_text("hidden", encoding="utf-8")
        try:
            (self.root / "sym.md").symlink_to(other / "other.md")
            (self.root / "folder").symlink_to(other, target_is_directory=True)
        except OSError:
            if sys.platform != "win32":
                raise
        result = self.search("hidden")
        self.assertFalse(result["results"])
        self.assertEqual(result["skipped"], ["bad.md"])

    def test_input_and_database_isolation(self):
        self.write("one.md", "personal")
        self.search("personal")
        foreign = self.base / "foreign"
        foreign.mkdir()
        with self.assertRaises(ValueError):
            explore(foreign, self.db, "markdown", "personal")
        with self.assertRaises(ValueError):
            locations(self.root, self.root / "file.sqlite3", "auto")
        with self.assertRaises(ValueError):
            locations(self.root / "missing", self.db, "auto")
        with self.assertRaises(ValueError):
            self.search("  ")
        with self.assertRaises(ValueError):
            self.search("word", limit=11)
        unrelated = self.base / "unrelated.sqlite3"
        with closing(sqlite3.connect(unrelated)) as con:
            con.execute("CREATE TABLE other (value TEXT)")
        with self.assertRaises(ValueError):
            explore(self.root, unrelated, "markdown", "personal")

    def test_cli_from_any_directory(self):
        self.write("演示.md", "# 颜色\n浅蓝色")
        def run(*args):
            return subprocess.run(
                [sys.executable, "-m", "loresift", *args, "--db", str(self.db)],
                cwd=self.base, capture_output=True, text=True, timeout=15,
            )
        indexed = run("index", str(self.root), "--json")
        self.assertEqual(indexed.returncode, 0, indexed.stderr)
        self.assertEqual(json.loads(indexed.stdout)["documents"], 1)
        search = run("search", str(self.root), "浅蓝", "--json")
        self.assertEqual(search.returncode, 0, search.stderr)
        self.assertEqual(json.loads(search.stdout)["results"][0]["start"], 2)
        bad = run("search", str(self.root), "浅蓝", "--limit", "0")
        self.assertNotEqual(bad.returncode, 0)
        self.assertNotIn("Traceback", bad.stderr)
        self.assertEqual(list(self.root.iterdir()), [self.root / "演示.md"])
