"""Build bounded YAML code maps from extracted symbols."""

from pathlib import Path

from uncoded.extract import ClassSymbol, PythonFile, Symbol
from uncoded.map_tree import build_maps, nest_by_path
from uncoded.markers import GENERATED_MARKER

_CODE_MAP_HEADER = f"""\
# Code map for agent orientation. Keys are relative to this map's directory.
# {GENERATED_MARKER}
#
# Directory keys end with "/". A key with a count is folded: open a
# directory's map (.uncoded/code/<project-relative-directory>.yaml) or,
# for a folded file or class, the file's stub under .uncoded/code/.
# In the mirrored directory, the stub uses the source file's stem plus .pyi.
# ./ counts entries directly in this directory. List the directory to find them.
"""


def _members(*, symbol: Symbol) -> dict | None:
    """Return the map entry under ``symbol``: a class's members, else None.

    A name defined more than once in the class body is listed once, where it is
    first defined.
    """
    if not isinstance(symbol, ClassSymbol):
        return None
    return {member.name: None for member in symbol.members} or None


def _file_entry(*, python_file: PythonFile) -> dict:
    """Return the map entry of ``python_file``: its symbols, in file order.

    A name defined more than once in the module body is listed once, where it is
    first defined.
    """
    return {s.name: _members(symbol=s) for s in python_file.symbols}


def build_code_maps(*, python_files: list[PythonFile]) -> tuple[str, dict[Path, str]]:
    """Return the project's code map and directory code maps by output path."""
    tree = nest_by_path(
        entries=(
            (python_file.rel_path, _file_entry(python_file=python_file))
            for python_file in python_files
        )
    )
    return build_maps(tree=tree, header=_CODE_MAP_HEADER, noun="symbol")
