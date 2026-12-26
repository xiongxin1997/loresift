"""Passage search shared by the CLI and MCP. No model or network calls."""

from contextlib import closing
from pathlib import Path
import re
import sqlite3

from .index import connect, normalize, refresh, terms


def _candidates(con: sqlite3.Connection, words: set[str]):
    # Only tokenizer output goes into MATCH. User input is never FTS syntax.
    expression = " OR ".join(f'"{word}"' for word in sorted(words))
    rows = con.execute("""
        SELECT b.path, n.title, b.heading, b.start, b.end, b.text,
               p.body, p.heading AS section, p.label, p.extra,
               bm25(passages, 1, 1.5, 2, 1) AS rank
        FROM passages p
        JOIN blocks b ON b.id=p.rowid
        JOIN notes n ON n.path=b.path
        WHERE passages MATCH ?
        ORDER BY rank, b.path, b.start, b.id LIMIT 200
    """, (expression,))
    for row in rows:
        body = words.intersection(row["body"].split())
        label = words.intersection(row["label"].split())
        context = words.intersection(row["section"].split()) | label
        matched = body | context | words.intersection(row["extra"].split())
        if len(matched) * 3 < len(words):
            continue
        # Prefer coverage across the passage and its title to isolated mentions.
        # Navigation-only blocks such as a list of links are poor excerpts.
        score = 3 * len(matched) + 2 * len(body) + len(context) + len(label)
        if not re.sub(r"\[\[.*?\]\]|[\s*·\-]", "", row["text"]):
            score *= 0.25
        yield score, row


def _search(con: sqlite3.Connection, words: set[str], limit: int) -> list[dict]:
    candidates = sorted(_candidates(con, words), key=lambda pair: -pair[0])
    hits = []
    seen = set()
    for score, row in candidates:
        if score < candidates[0][0] * 0.5:
            break
        key = (row["path"], row["heading"], normalize(row["text"]))
        if key in seen:
            continue
        hits.append({k: row[k] for k in ("path", "title", "heading", "start", "end", "text")})
        seen.add(key)
        if len(hits) == limit:
            break
    return hits


def explore(root: Path, db: Path, kind: str, query: str, limit: int = 3) -> dict:
    if not 1 <= limit <= 10:
        raise ValueError("limit 应在 1 到 10 之间")
    if len(query) > 512:
        raise ValueError("查询最多 512 个字符")
    words = set(terms(query, query=True))
    if not words:
        raise ValueError("请输入可检索的词语")
    if len(words) > 64:
        raise ValueError("查询词过多，请缩短问题")
    with closing(connect(db)) as con:
        stats = refresh(con, root, kind)
        results = _search(con, words, limit)
    return {"query": query, "kind": kind, "results": results, "skipped": stats["skipped"]}


def _excerpt(text: str, query: str, width: int = 360) -> str:
    if len(text) <= width:
        return text
    # A common query word near the beginning may be far from the useful sentence.
    words = set(terms(query, query=True))
    starts = [*range(0, len(text) - width, width // 2), len(text) - width]
    start = max(starts, key=lambda i: len(words.intersection(terms(text[i:i + width]))))
    end = start + width
    return ("…" if start else "") + text[start:end] + ("…" if end < len(text) else "")


def render(result: dict) -> str:
    parts = []
    for hit in result["results"]:
        location = f'{hit["path"]}:{hit["start"]}'
        if hit["end"] != hit["start"]:
            location += f'-{hit["end"]}'
        heading = hit["heading"] or hit["title"]
        if heading and heading != Path(hit["path"]).stem:
            location += " · " + heading[:160]
        parts.append(location + "\n" + _excerpt(hit["text"], result["query"]))
    if not parts:
        parts.append("没有匹配的笔记。")
    if result["skipped"]:
        parts.append(f'已跳过 {len(result["skipped"])} 篇非 UTF-8 笔记。')
    return "\n\n".join(parts)
