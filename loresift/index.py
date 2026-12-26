"""Incremental, local-only index. Each database belongs to one vault and one reader."""

import hashlib
import os
from pathlib import Path
import re
import sqlite3
import unicodedata

from .markdown import parse_markdown

KINDS = ("auto", "markdown", "obsidian")
SCHEMA = 1
_WORD = re.compile(r"[\u3400-\u9fff]+|[^\W_\u3400-\u9fff]+")
_QUERY_FILLER = re.compile(r"为什么|怎么样|是什么|有什么|如何|怎么|什么|是否|哪些|怎样|请问|能否|可以|应该")


def normalize(text: str) -> str:
    return unicodedata.normalize("NFKC", text).casefold()


def terms(text: str, *, query: bool = False):
    """Use the same Unicode words and overlapping Han bigrams on both sides."""
    text = normalize(text)
    if query:
        text = _QUERY_FILLER.sub(" ", text)
    for word in _WORD.findall(text):
        if len(word) == 1 or not "\u3400" <= word[0] <= "\u9fff":
            yield word
        else:
            for index in range(len(word) - 1):
                yield word[index:index + 2]
            if not query:
                yield from word


def locations(root: Path, db: Path | None, kind: str) -> tuple[Path, Path, str]:
    root = root.expanduser().resolve()
    if not root.is_dir():
        raise ValueError(f"知识库目录不存在或不可访问：{root}")
    if kind == "auto":
        kind = "obsidian" if (root / ".obsidian").is_dir() else "markdown"
    if kind not in KINDS:
        raise ValueError("未知的知识库类型")
    if db is None:
        cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
        name = hashlib.sha256(f"{kind}\0{root}".encode()).hexdigest()[:24]
        db = cache / "loresift" / f"{name}.sqlite3"
    db = db.expanduser().resolve()
    if db.is_relative_to(root):
        raise ValueError("索引需放在知识库目录外，请用 --db 指定其他路径")
    return root, db, kind


def _raise_walk_error(error: OSError):
    # A failed walk must never be interpreted as a mass deletion.
    raise error


def _notes(root: Path):
    for folder, dirs, files in os.walk(root, onerror=_raise_walk_error):
        base = Path(folder)
        dirs[:] = sorted(
            d for d in dirs
            if not d.startswith(".") and d != "node_modules" and not (base / d).is_symlink()
        )
        for name in sorted(files):
            path = base / name
            if name.startswith(".") or path.suffix.lower() not in {".md", ".markdown"}:
                continue
            if path.is_symlink() or not path.is_file():
                continue
            stat = path.stat()
            stamp = f"{stat.st_mtime_ns}:{stat.st_ctime_ns}:{stat.st_size}"
            yield path.relative_to(root).as_posix(), stamp


def connect(db: Path) -> sqlite3.Connection:
    db.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    con = sqlite3.connect(db, timeout=15)
    con.row_factory = sqlite3.Row
    return con


def _prepare(con: sqlite3.Connection, root: Path, kind: str):
    tables = {row[0] for row in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if tables:
        if "loresift" not in tables:
            raise ValueError("指定文件已有其他数据，请换一个空的索引路径")
        owner = con.execute("SELECT root, kind, version FROM loresift").fetchone()
        if not owner or tuple(owner) != (str(root), kind, SCHEMA):
            raise ValueError("索引的知识库、类型或版本不匹配，请换用新的 --db 路径")
        return
    con.execute("CREATE TABLE loresift(root TEXT, kind TEXT, version INTEGER)")
    con.execute("INSERT INTO loresift VALUES (?, ?, ?)", (str(root), kind, SCHEMA))
    con.execute("CREATE TABLE notes(path TEXT PRIMARY KEY, stamp TEXT, title TEXT, skipped INTEGER)")
    con.execute("""CREATE TABLE blocks(
        id INTEGER PRIMARY KEY, path TEXT, heading TEXT, start INTEGER, end INTEGER, text TEXT)""")
    con.execute("CREATE INDEX by_path ON blocks(path)")
    # Keep raw excerpts separate from pre-tokenized search fields.
    con.execute("CREATE VIRTUAL TABLE passages USING fts5(body, heading, label, extra)")


def _remove(con: sqlite3.Connection, path: str):
    con.execute("DELETE FROM passages WHERE rowid IN (SELECT id FROM blocks WHERE path=?)", (path,))
    con.execute("DELETE FROM blocks WHERE path=?", (path,))
    con.execute("DELETE FROM notes WHERE path=?", (path,))


def _insert(con: sqlite3.Connection, root: Path, kind: str, path: str, stamp: str):
    try:
        text = (root / path).read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        con.execute("INSERT INTO notes VALUES (?, ?, '', 1)", (path, stamp))
        return
    doc = parse_markdown(text, obsidian=kind == "obsidian")
    stem = Path(path).stem
    title = doc.title or stem
    con.execute("INSERT INTO notes VALUES (?, ?, ?, 0)", (path, stamp, title))
    label = " ".join(dict.fromkeys([title, stem, *doc.aliases]))
    label_terms = " ".join(terms(label))
    for block in doc.blocks:
        row = con.execute("INSERT INTO blocks(path, heading, start, end, text) VALUES (?,?,?,?,?)",
                          (path, block.heading, block.start, block.end, block.text))
        extra = " ".join([*doc.tags, block.keywords])
        con.execute("INSERT INTO passages(rowid, body, heading, label, extra) VALUES (?,?,?,?,?)",
                    (row.lastrowid, " ".join(terms(block.text)), " ".join(terms(block.heading)),
                     label_terms, " ".join(terms(extra))))


def refresh(con: sqlite3.Connection, root: Path, kind: str, rebuild: bool = False) -> dict:
    """Keep deletes and replacements atomic, including on a forced reparse."""
    with con:
        con.execute("BEGIN IMMEDIATE")
        _prepare(con, root, kind)
        previous = dict(con.execute("SELECT path, stamp FROM notes"))
        changed = 0
        for path, stamp in _notes(root):
            old = previous.pop(path, None)
            if old == stamp and not rebuild:
                continue
            if old is not None:
                _remove(con, path)
            _insert(con, root, kind, path, stamp)
            changed += 1
        for path in previous:
            _remove(con, path)
        skipped = [r[0] for r in con.execute("SELECT path FROM notes WHERE skipped ORDER BY path")]
        return {
            "kind": kind,
            "documents": con.execute("SELECT count(*) FROM notes WHERE NOT skipped").fetchone()[0],
            "blocks": con.execute("SELECT count(*) FROM blocks").fetchone()[0],
            "changed": changed, "removed": len(previous), "skipped": skipped,
        }
