"""File-reading helpers and the record of a path skipped during indexing."""

import io
import tokenize
from dataclasses import dataclass
from pathlib import Path

_RESERVED_DIRECTORY_SUFFIXES = (".yaml", ".pyi")


@dataclass(frozen=True)
class SkippedPath:
    """A file or directory skipped during indexing, and why.

    ``path`` is relative to the project directory, with
    ``/`` separators on every platform.
    """

    path: str
    reason: str


def _reserved_directory(*, relative_file: Path) -> Path | None:
    return next(
        (
            parent
            for parent in reversed(relative_file.parents)
            if parent.name.lower().endswith(_RESERVED_DIRECTORY_SUFFIXES)
        ),
        None,
    )


def root_files(
    *, roots: list[Path], pattern: str, project_directory: Path
) -> tuple[list[tuple[Path, str]], list[SkippedPath]]:
    """List matching files and the outermost reserved directories they are in.

    A file root lists itself. A directory root lists files that match the
    pattern. Files and skips are each listed once, in project-relative path
    order, with forward slashes on every platform.
    """
    project_directory = project_directory.resolve()
    paths: dict[str, Path] = {}
    reserved_paths: set[str] = set()
    for root in roots:
        resolved_root = root.resolve()
        files = (
            [resolved_root] if resolved_root.is_file() else resolved_root.rglob(pattern)
        )
        for path in files:
            relative_file = path.relative_to(project_directory)
            reserved = _reserved_directory(relative_file=relative_file)
            if reserved is None:
                paths[relative_file.as_posix()] = path
            else:
                reserved_paths.add(reserved.as_posix())
    reason = (
        f"its name ends in {' or '.join(_RESERVED_DIRECTORY_SUFFIXES)}, "
        "which the index reserves"
    )
    return [(path, relative) for relative, path in sorted(paths.items())], [
        SkippedPath(path=path, reason=reason) for path in sorted(reserved_paths)
    ]


def read_source_text(*, path: Path) -> str:
    """Read a Python source file's text under its declared PEP 263 encoding.

    Reads the bytes, detects their encoding from a PEP 263 cookie or BOM, and
    decodes them. Keeps every line ending as it is in the file, so that a
    definition sliced from the text is exactly as it is in the file. Raises
    OSError if the file cannot be opened, UnicodeDecodeError if the bytes do
    not match the declared or default encoding, and SyntaxError if the coding
    cookie is malformed or names an unknown codec.
    """
    data = path.read_bytes()
    encoding, _ = tokenize.detect_encoding(io.BytesIO(data).readline)
    return data.decode(encoding)


def failure_reason(*, error: Exception) -> str:
    """Return why reading a file failed, for a message that names the file.

    An OSError from the system names the file again, by its absolute path in
    the system's form, so this gives only its reason. An error without a
    filename gives its own text.
    """
    if isinstance(error, OSError):
        return error.strerror or str(error)
    if isinstance(error, SyntaxError):
        message = error.msg
        line = f" at line {error.lineno}" if error.lineno is not None else ""
        return f"SyntaxError{line}: {message}"
    return str(error)
