"""Nest file entries and render project and directory maps."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from heapq import heapify, heappop, heappush
from pathlib import Path
from sys import maxsize
from typing import TYPE_CHECKING

import yaml

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

_MAP_BUDGET = 24_000
_DIRECTORY_LEVEL = -1


class _CleanDumper(yaml.SafeDumper):
    """YAML dumper that suppresses 'null' values."""


# Render None as empty rather than "null" so leaf entries appear as just "name:"
_CleanDumper.add_representer(
    type(None),
    lambda dumper, _: dumper.represent_scalar("tag:yaml.org,2002:null", ""),
)


def _dump(*, mapping: dict) -> str:
    return yaml.dump(
        mapping,
        Dumper=_CleanDumper,
        default_flow_style=False,
        sort_keys=False,
        width=maxsize,
    )


def _render_yaml_tree(*, header: str, mapping: dict) -> str:
    """Render a nested dict as YAML without line wrapping."""
    return header + "\n" + _dump(mapping=mapping)


def nest_by_path(*, entries: Iterable[tuple[str, dict | None]]) -> dict:
    """Nest each file's entry under keys for the directories that hold it.

    ``entries`` pairs each file's path relative to the project directory, with
    ``/`` separators, with its entry. Directory keys end with "/".
    """
    root: dict = {}
    for rel_path, entry in entries:
        *directories, file_name = rel_path.split("/")
        node = root
        for directory in directories:
            node = node.setdefault(f"{directory}/", {})
        node[file_name] = entry
    return root


type _KeyPath = tuple[str, ...]
type _KeySizes = dict[str, tuple[int, int, bool]]


def _entry_bytes(
    *, key: str, value: dict | str | None, depth: int, key_sizes: _KeySizes
) -> int:
    """Measure this entry's own lines, before any of its children."""
    if key not in key_sizes:
        bare = _dump(mapping={key: None})
        key_sizes[key] = (
            len(bare.encode("utf-8")),
            sum(bool(line) for line in bare.split("\n")),
            bare.startswith("? "),
        )
    bare_bytes, lines, explicit_key = key_sizes[key]
    size = bare_bytes + 2 * depth * lines
    if isinstance(value, str):
        return size + 1 + len(value)  # Fold counts are plain ASCII scalars.
    if isinstance(value, dict):
        # PyYAML puts the first child of an explicit key beside its colon,
        # replacing the newline and the child's whole indent with one space.
        return size - 2 * (depth + 1) * explicit_key
    return size


@dataclass(kw_only=True)
class _Fold:
    level: int
    parent_entries: dict
    hidden: int
    pending: int


def _measure(
    *,
    entries: dict,
    parent_path: _KeyPath,
    parent_level: int,
    folds: dict[_KeyPath, _Fold],
    key_sizes: _KeySizes,
) -> tuple[int, int]:
    """Measure the subtree and register every entry that can fold."""
    size = 0 if entries else len("{}\n")
    count = 0
    for key, children in entries.items():
        level = (
            _DIRECTORY_LEVEL
            if parent_level == _DIRECTORY_LEVEL and key.endswith("/")
            else parent_level + 1
        )
        size += _entry_bytes(
            key=key, value=children, depth=len(parent_path), key_sizes=key_sizes
        )
        hidden = 0
        if children:
            path = (*parent_path, key)
            child_bytes, hidden = _measure(
                entries=children,
                parent_path=path,
                parent_level=level,
                folds=folds,
                key_sizes=key_sizes,
            )
            size += child_bytes
            folds[path] = _Fold(
                level=level,
                parent_entries=entries,
                hidden=hidden,
                pending=sum(bool(child) for child in children.values()),
            )
        # A file contributes one to its directory. A directory contributes
        # its files, and a heading or symbol contributes itself and its children.
        count += 1 if level == 0 else hidden + (level > 0)
    return size, count


def _fold_order(*, folds: dict[_KeyPath, _Fold]) -> Iterator[_KeyPath]:
    ordered = sorted(
        folds,
        key=lambda path: (
            folds[path].level,
            len(folds[path].parent_entries[path[-1]]),
            path,
        ),
        reverse=True,
    )
    ranks = {path: rank for rank, path in enumerate(ordered)}
    eligible = [ranks[path] for path, fold in folds.items() if not fold.pending]
    heapify(eligible)
    while eligible:
        path = ordered[heappop(eligible)]
        yield path
        parent = folds.get(path[:-1])
        if parent is not None:
            parent.pending -= 1
            if not parent.pending:
                heappush(eligible, ranks[path[:-1]])


def _count(*, count: int, singular: str, plural: str) -> str:
    return f"{count} {singular if count == 1 else plural}"


def _fold_entry(*, path: _KeyPath, fold: _Fold, noun: str, key_sizes: _KeySizes) -> int:
    """Replace one entry's children with their count and return the byte change."""
    singular = "file" if fold.level == _DIRECTORY_LEVEL else noun
    value = _count(count=fold.hidden, singular=singular, plural=f"{singular}s")
    key = path[-1]
    children = fold.parent_entries[key]
    depth = len(path) - 1
    before = _entry_bytes(
        key=key, value=children, depth=depth, key_sizes=key_sizes
    ) + sum(
        _entry_bytes(key=child, value=entry, depth=depth + 1, key_sizes=key_sizes)
        for child, entry in children.items()
    )
    fold.parent_entries[key] = value
    after = _entry_bytes(key=key, value=value, depth=depth, key_sizes=key_sizes)
    return after - before


def _counted_map(*, entries: dict, header: str) -> str:
    children = {key: value for key, value in entries.items() if key.endswith("/")}
    direct_files = len(entries) - len(children)
    files = _count(count=direct_files, singular="file", plural="files")
    if direct_files:
        content = _render_yaml_tree(header=header, mapping={"./": files} | children)
        if len(content.encode("utf-8")) <= _MAP_BUDGET:
            return content
    directories = _count(
        count=len(children), singular="subdirectory", plural="subdirectories"
    )
    return _render_yaml_tree(header=header, mapping={"./": f"{files}, {directories}"})


def _bounded_map(*, tree: dict, header: str, noun: str, key_sizes: _KeySizes) -> str:
    # Each map folds independently from the same complete tree.
    entries = deepcopy(tree)
    folds: dict[_KeyPath, _Fold] = {}
    body_bytes, _ = _measure(
        entries=entries,
        parent_path=(),
        parent_level=_DIRECTORY_LEVEL,
        folds=folds,
        key_sizes=key_sizes,
    )
    size = len(header.encode("utf-8")) + 1 + body_bytes
    if size <= _MAP_BUDGET:
        return _render_yaml_tree(header=header, mapping=entries)
    for path in _fold_order(folds=folds):
        size += _fold_entry(path=path, fold=folds[path], noun=noun, key_sizes=key_sizes)
        if size <= _MAP_BUDGET:
            return _render_yaml_tree(header=header, mapping=entries)
    return _counted_map(entries=entries, header=header)


def _directories(*, entries: dict, path: Path) -> Iterator[tuple[Path, dict]]:
    for key, children in entries.items():
        if key.endswith("/"):
            name = key[:-1]
            yield path / f"{name}.yaml", children
            yield from _directories(entries=children, path=path / name)


def build_maps(*, tree: dict, header: str, noun: str) -> tuple[str, dict[Path, str]]:
    """Build a bounded map for the project and each of its directories.

    The tree comes from ``nest_by_path`` and uses None at its leaves. The noun
    names a single entry inside a file. Directory map paths are relative to the
    maps' output directory.
    """
    key_sizes: _KeySizes = {}
    project = _bounded_map(tree=tree, header=header, noun=noun, key_sizes=key_sizes)
    directories = {
        path: _bounded_map(tree=entries, header=header, noun=noun, key_sizes=key_sizes)
        for path, entries in _directories(entries=tree, path=Path())
    }
    return project, directories
