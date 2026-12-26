"""Parse Markdown into source-addressable passages without rewriting the note."""

import re
from collections.abc import Iterator
from dataclasses import dataclass

import yaml
from markdown_it import MarkdownIt

_MARKDOWN = MarkdownIt("commonmark").enable("table")
_MAX_CHARS = 1200


@dataclass(slots=True)
class Block:
    heading: str
    text: str
    start: int
    end: int
    keywords: str = ""


@dataclass(slots=True)
class ParsedDocument:
    title: str
    aliases: list[str]
    tags: list[str]
    blocks: list[Block]


def _frontmatter(lines: list[str]) -> tuple[dict, int]:
    if lines[0].rstrip() == "---":
        for end in range(1, len(lines)):
            if lines[end].rstrip() in ("---", "..."):
                try:
                    props = yaml.safe_load("\n".join(lines[1:end]))
                except (yaml.YAMLError, ValueError, RecursionError):
                    # A broken metadata field should not prevent indexing the body.
                    return {}, end + 1
                if isinstance(props, dict):
                    return props, end + 1
                break  # Thematic breaks around ordinary Markdown.
    return {}, 0


def _strings(value: object) -> list[str]:
    if isinstance(value, str):
        value = value.split(",")
    if not isinstance(value, list):
        return []
    return [s.strip() for s in value if isinstance(s, str) and s.strip()]


def _obsidian_terms(text: str) -> str:
    # Keep the spelling of paths, fragment titles, display names and nested tags.
    terms = []
    for link in re.findall(r"\[\[([^\[\]\n]+)\]\]", text):
        terms.extend(re.split(r"[|#]", link.replace(r"\|", "|")))
    terms.extend(re.findall(r"(?<![\w/#])#([\w-]+(?:/[\w-]+)*)", text))
    return " ".join(dict.fromkeys(t.strip() for t in terms if t.strip()))


def _passages(lines: list[str], start: int, stop: int) -> Iterator[tuple[int, int, str]]:
    """Split oversized blocks on source lines, splitting a line only as a last resort."""
    while stop > start and not lines[stop - 1].strip():
        stop -= 1
    while start < stop:
        line = lines[start]
        if not line.strip():
            start += 1
            continue
        if len(line) > _MAX_CHARS:
            # Share a short span so a phrase crossing the cut remains searchable.
            for pos in range(0, len(line), _MAX_CHARS - 32):
                yield start + 1, start + 1, line[pos : pos + _MAX_CHARS]
                if pos + _MAX_CHARS >= len(line):
                    break
            start += 1
            continue
        end = start + 1
        size = len(line)
        while end < stop and size + 1 + len(lines[end]) <= _MAX_CHARS:
            size += 1 + len(lines[end])
            end += 1
        yield start + 1, end, "\n".join(lines[start:end])
        start = end


def parse_markdown(text: str, *, obsidian: bool) -> ParsedDocument:
    """Return passages with inclusive, one-based line numbers in the original file."""
    lines = text.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    props, offset = _frontmatter(lines)
    title = props.get("title")
    doc = ParsedDocument(
        title=title.strip() if isinstance(title, str) else "",
        aliases=_strings(props.get("aliases", props.get("alias"))),
        tags=[s.removeprefix("#") for s in _strings(props.get("tags", props.get("tag")))],
        blocks=[],
    )
    tokens = _MARKDOWN.parse("\n".join(lines[offset:]))
    headings: list[tuple[int, str]] = []

    def emit(span: list[int], *, code: bool = False) -> None:
        breadcrumb = " > ".join(name for _, name in headings)
        for start, end, excerpt in _passages(lines, offset + span[0], offset + span[1]):
            keywords = _obsidian_terms(excerpt) if obsidian and not code else ""
            doc.blocks.append(Block(breadcrumb, excerpt, start, end, keywords))

    pending = None
    for i, token in enumerate(tokens):
        # Top-level maps already include the nested list items, rows and quotes.
        if token.level or token.map is None or token.type == "hr":
            continue
        if token.type == "html_block" and token.content.strip().startswith("<!--"):
            continue
        if token.type == "heading_open":
            depth = int(token.tag[1:])
            name = tokens[i + 1].content.strip()
            if pending and depth <= headings[-1][0]:
                emit(pending)
            while headings and headings[-1][0] >= depth:
                headings.pop()
            headings.append((depth, name))
            if depth == 1 and not doc.title:
                doc.title = name
            # Only emit a heading itself when the section has no body or children.
            pending = token.map
        else:
            pending = None
            emit(token.map, code=token.type in ("fence", "code_block"))
    if pending:
        emit(pending)
    return doc
