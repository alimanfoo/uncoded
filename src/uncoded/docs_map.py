"""Build the documentation index from Markdown files for agent orientation."""

from __future__ import annotations

from bisect import bisect_left
from dataclasses import dataclass
from hashlib import sha256
from heapq import heapify, heappop, heappush
from pathlib import Path
from sys import maxsize
from typing import TYPE_CHECKING

from markdown_it import MarkdownIt

from uncoded.markers import GENERATED_MARKER
from uncoded.read_helpers import SkippedFile, failure_reason, root_files
from uncoded.yaml_tree import nest_by_path, render_yaml_tree

if TYPE_CHECKING:
    from collections.abc import Iterator

_MAP_BUDGET = 24_000
_MAP_SUFFIX = ".yaml"
_MAP_HEADER = f"""\
# Docs map for agent orientation. Keys are relative to this map's directory.
# {GENERATED_MARKER}
#
# Directory keys end with "/".
"""
_HEADINGS_HEADER = """\
# A " (N)" suffix marks the Nth heading with the same text under one
# parent. Read the parent's section to find it.
"""
_FILES_HEADER = """\
# Headings are left out. Read the Markdown files to see them.
# A directory with a file count is folded. Read its map under .uncoded/docs/.
"""
_DIRECT_FILES_HEADER = """\
# ./ counts files directly in this directory. List the directory to find them.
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
) -> tuple[dict[str, dict | None], list[SkippedFile]]:
    """Read each file's headings once, in project-relative path order."""
    files: dict[str, dict | None] = {}
    skipped: list[SkippedFile] = []
    for md_file, rel_path in root_files(
        roots=doc_roots, pattern="*.md", project_directory=project_directory
    ):
        try:
            text = md_file.read_text(encoding="utf-8-sig")
        except (UnicodeDecodeError, OSError) as e:
            skipped.append(SkippedFile(path=rel_path, reason=failure_reason(error=e)))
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


@dataclass(kw_only=True)
class _Directory:
    path: str
    entries: dict
    children: dict[str, _Directory]
    file_count: int
    minimum_body_bytes: int

    @property
    def direct_files(self) -> int:
        return len(self.entries) - len(self.children)


def _minimum_heading_bytes(*, headings: dict | None) -> int:
    return sum(
        len(title) + 2 + _minimum_heading_bytes(headings=children)
        for title, children in (headings or {}).items()
    )


def _directory(*, path: str, entries: dict) -> _Directory:
    children = {
        key: _directory(path=f"{path}{key}", entries=value)
        for key, value in entries.items()
        if key.endswith("/")
    }
    return _Directory(
        path=path,
        entries=entries,
        children=children,
        file_count=len(entries)
        - len(children)
        + sum(child.file_count for child in children.values()),
        # Each key uses at least one byte per character, a colon and a newline.
        minimum_body_bytes=sum(
            len(key)
            + 2
            + (
                children[key].minimum_body_bytes
                if key in children
                else _minimum_heading_bytes(headings=value)
            )
            for key, value in entries.items()
        ),
    )


def _directories(*, directory: _Directory) -> Iterator[_Directory]:
    yield directory
    for child in directory.children.values():
        yield from _directories(directory=child)


def _fold_order(*, directory: _Directory) -> Iterator[str]:
    descendants = {
        child.path: child
        for branch in directory.children.values()
        for child in _directories(directory=branch)
    }
    unfolded_children = {
        path: len(child.children) for path, child in descendants.items()
    }
    ordered_paths = sorted(
        descendants,
        key=lambda path: (descendants[path].direct_files, path),
        reverse=True,
    )
    ranks = {path: rank for rank, path in enumerate(ordered_paths)}
    eligible = [ranks[path] for path, count in unfolded_children.items() if not count]
    heapify(eligible)
    while eligible:
        path = ordered_paths[heappop(eligible)]
        yield path
        parent_path, slash, _name = path[:-1].rpartition("/")
        parent = parent_path + slash
        if parent in descendants:
            unfolded_children[parent] -= 1
            if not unfolded_children[parent]:
                heappush(eligible, ranks[parent])


def _file_count(*, count: int) -> str:
    return f"{count} {'file' if count == 1 else 'files'}"


def _without_headings(*, directory: _Directory, folded: set[str]) -> dict:
    entries: dict = {}
    for key in directory.entries:
        child = directory.children.get(key)
        if child is None:
            entries[key] = None
        elif child.path in folded:
            entries[key] = _file_count(count=child.file_count)
        else:
            entries[key] = _without_headings(directory=child, folded=folded)
    return entries


def _render_reduced(*, entries: dict, extra_header: str = "") -> str:
    # Keep counts on the same line so folding never increases the byte size.
    return render_yaml_tree(
        header=_MAP_HEADER + _FILES_HEADER + extra_header,
        mapping=entries,
        width=maxsize,
    )


def _fits(*, content: str) -> bool:
    return len(content.encode("utf-8")) <= _MAP_BUDGET


def _first_fitting_fold(*, directory: _Directory) -> str | None:
    all_folded = _render_reduced(
        entries=_without_headings(
            directory=directory,
            folded={child.path for child in directory.children.values()},
        )
    )
    if not _fits(content=all_folded):
        return None
    order = list(_fold_order(directory=directory))

    def render_prefix(*, count: int) -> str:
        return _render_reduced(
            entries=_without_headings(directory=directory, folded=set(order[:count]))
        )

    # Each fold removes at least as many bytes as its count adds.
    prefixes = range(1, len(order))
    first = bisect_left(
        prefixes, True, key=lambda count: _fits(content=render_prefix(count=count))
    )
    return render_prefix(count=prefixes[first]) if first < len(prefixes) else all_folded


def _counted_map(*, directory: _Directory) -> str:
    direct = (
        {"./": _file_count(count=directory.direct_files)}
        if directory.direct_files
        else {}
    )
    direct_header = _DIRECT_FILES_HEADER if direct else ""
    children = {
        key: _file_count(count=child.file_count)
        for key, child in directory.children.items()
    }
    content = _render_reduced(entries=direct | children, extra_header=direct_header)
    if _fits(content=content):
        return content
    names = list(children)

    def render_prefix(*, count: int) -> str:
        omitted = len(names) - count
        entries = direct | {name: children[name] for name in names[:count]}
        return _render_reduced(
            entries=entries,
            extra_header=(
                direct_header + f"# {omitted} subdirectories are left out. "
                "List this directory to find them.\n"
            ),
        )

    first_too_large = bisect_left(
        range(len(names)),
        True,
        key=lambda count: not _fits(content=render_prefix(count=count)),
    )
    return render_prefix(count=first_too_large - 1)


def _bounded_map(*, directory: _Directory) -> str:
    header = _MAP_HEADER + _HEADINGS_HEADER
    if len(header.encode("utf-8")) + directory.minimum_body_bytes <= _MAP_BUDGET:
        content = render_yaml_tree(header=header, mapping=directory.entries)
        if _fits(content=content):
            return content
    content = _render_reduced(
        entries=_without_headings(directory=directory, folded=set())
    )
    if _fits(content=content):
        return content
    return _first_fitting_fold(directory=directory) or _counted_map(directory=directory)


def _map_stem(*, name: str) -> str:
    encoded = name.encode("utf-8", errors="surrogatepass")
    if (
        name.startswith("~")
        or name.lower().endswith(_MAP_SUFFIX)
        or len(encoded) > 255 - len(_MAP_SUFFIX)
    ):
        return "~" + sha256(encoded).hexdigest()
    return name


def _map_path(*, directory: str) -> Path:
    *parents, name = (_map_stem(name=part) for part in directory[:-1].split("/"))
    return Path(*parents, name + _MAP_SUFFIX)


def build_docs_index(
    *, doc_roots: list[Path], project_directory: Path
) -> tuple[str | None, dict[Path, str], list[SkippedFile]]:
    """Return the project's map, directory maps by output path, and skipped files."""
    if not doc_roots:
        return None, {}, []
    files, skipped = _read_doc_files(
        doc_roots=doc_roots, project_directory=project_directory
    )
    root = _directory(path="", entries=nest_by_path(entries=files.items()))
    maps = {
        _map_path(directory=directory.path): _bounded_map(directory=directory)
        for child in root.children.values()
        for directory in _directories(directory=child)
    }
    return _bounded_map(directory=root), maps, skipped
