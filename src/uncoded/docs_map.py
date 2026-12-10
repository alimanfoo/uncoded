"""Build the documentation index from Markdown files for agent orientation."""

from __future__ import annotations

from pathlib import Path

from markdown_it import MarkdownIt

from uncoded.map_tree import build_maps, nest_by_path
from uncoded.markers import GENERATED_MARKER
from uncoded.read_helpers import failure_reason, root_files

DOCS_MAP_DIRECTORY = Path(".uncoded/docs")
_MAP_HEADER = f"""\
# Docs map for agent orientation. Keys are relative to this map's directory.
# {GENERATED_MARKER}
#
# Directory keys end with "/". A key with a count is folded: open the
# directory's map under .uncoded/docs/ at its project-relative path with
# .yaml appended, or read the Markdown file for a folded file or heading.
# ./ counts entries directly in this directory. List the directory to find them.
#
# A " (N)" suffix marks the Nth heading with the same text under one
# parent. Read the parent's section to find it.
"""


def _extract_headings(*, text: str) -> list[tuple[int, str]]:
    """Return non-empty CommonMark ATX headings as (level, title) pairs."""
    headings: list[tuple[int, str]] = []
    tokens = MarkdownIt("commonmark").parse(text)
    for index, token in enumerate(tokens):
        if token.type != "heading_open" or set(token.markup) != {"#"}:
            continue
        title = tokens[index + 1].content
        if title:
            headings.append((int(token.tag[1:]), title))

    return headings


def _unique_key(*, parent: dict, title: str) -> str:
    """Return title, or a ` (n)` suffixed variant if title already exists."""
    if title not in parent:
        return title
    n = 2
    while f"{title} ({n})" in parent:
        n += 1
    return f"{title} ({n})"


def _collapse_empty(*, mapping: dict) -> dict | None:
    """Recursively replace empty dicts with None (leaf headings map to null)."""
    if not mapping:
        return None
    return {k: _collapse_empty(mapping=v) for k, v in mapping.items()}


def _read_doc_files(
    *, doc_roots: list[Path], project_directory: Path
) -> tuple[dict[str, dict | None], dict[str, str]]:
    """Read each file's headings once, in project-relative path order."""
    files: dict[str, dict | None] = {}
    markdown_files, skipped = root_files(
        roots=doc_roots, pattern="*.md", project_directory=project_directory
    )
    for md_file, rel_path in markdown_files:
        try:
            text = md_file.read_text(encoding="utf-8-sig")
        except (UnicodeDecodeError, OSError) as e:
            skipped[rel_path] = failure_reason(error=e)
            continue
        files[rel_path] = _file_headings(text=text)
    return files, skipped


def _file_headings(*, text: str) -> dict | None:
    """Return the docs map entry of a Markdown file's ``text``: its headings.

    Headings nest under the nearest preceding heading of a smaller level;
    level skips attach to the nearest shallower heading. Duplicate sibling
    headings are disambiguated with " (2)", " (3)", … A file with no
    headings maps to None.
    """
    file_dict: dict = {}
    # Stack of (level, children_dict) — the active path from file root.
    stack: list[tuple[int, dict]] = [(0, file_dict)]

    for level, title in _extract_headings(text=text):
        while stack[-1][0] >= level:
            stack.pop()
        parent_dict = stack[-1][1]
        key = _unique_key(parent=parent_dict, title=title)
        heading_dict: dict = {}
        parent_dict[key] = heading_dict
        stack.append((level, heading_dict))

    return _collapse_empty(mapping=file_dict)


def build_docs_index(
    *, doc_roots: list[Path], project_directory: Path
) -> tuple[str | None, dict[Path, str], dict[str, str]]:
    """Return the project's map, directory maps by output path, and skipped paths."""
    if not doc_roots:
        return None, {}, {}
    files, skipped = _read_doc_files(
        doc_roots=doc_roots, project_directory=project_directory
    )
    project_map, maps = build_maps(
        tree=nest_by_path(entries=files.items()), header=_MAP_HEADER, noun="heading"
    )
    return project_map, maps, skipped
