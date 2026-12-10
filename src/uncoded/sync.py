"""Content-aware file writes with an optional check-only mode.

Every generated file routes through :func:`sync_file` or
:func:`remove_file`. The helpers write only when content changes. When
``check=True``, they report the prospective action without touching disk.

``check=True`` is what powers ``uncoded check``: the same pipeline runs, but
the writers never change the tree, and the CLI exits non-zero if any helper
reports a change. That checks whether the generated files are current, and
changes nothing.
"""

from collections.abc import Generator, Mapping, Sequence
from contextlib import contextmanager
from pathlib import Path

from uncoded.read_helpers import failure_reason


class FileSyncError(Exception):
    """Raised when a file cannot be read, written or removed.

    The message names the file, relative to the project directory, what
    could not be done to it, and why.
    """


@contextmanager
def _naming_failure(*, action: str, path: Path) -> Generator[None]:
    """Turn a failure to ``action`` the file at ``path`` into a FileSyncError."""
    try:
        yield
    except (OSError, UnicodeDecodeError) as e:
        reason = failure_reason(error=e)
        raise FileSyncError(f"cannot {action} {path.as_posix()}: {reason}") from e


def sync_file(
    *,
    path: Path,
    content: str,
    project_directory: Path,
    check: bool = False,
    newline: str | None = None,
) -> bool:
    """Write ``content`` to ``path`` if it differs from what's on disk.

    Prints ``Wrote``/``Updated`` in apply mode, ``Would write``/``Would
    update`` in check mode. Returns ``True`` if a write was (or would be)
    performed, ``False`` if the file was already current. ``newline`` controls
    newline translation as it does for :meth:`Path.write_text`. Parent
    directories are created as needed. Raises :class:`FileSyncError` when the
    file cannot be read or written.

    The file is written to ``project_directory / path``. The log line still
    names ``path`` as given, so messages stay project-relative
    regardless of where the caller is running from.
    """
    target = project_directory / path
    with _naming_failure(action="read", path=path):
        existing = target.read_text(encoding="utf-8") if target.exists() else None
    if existing == content:
        return False
    if not check:
        with _naming_failure(action="write", path=path):
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8", newline=newline)
    if existing is None:
        print(f"{'Would write' if check else 'Wrote'} {path.as_posix()}")
        return True
    print(f"{'Would update' if check else 'Updated'} {path.as_posix()}")
    return True


def sync_generated_file(
    *,
    path: Path,
    content: str | None,
    project_directory: Path,
    check: bool = False,
    newline: str | None = None,
) -> bool:
    """Write a generated file, or remove it when there is no content."""
    if content is None:
        return remove_file(path=path, project_directory=project_directory, check=check)
    return sync_file(
        path=path,
        content=content,
        project_directory=project_directory,
        check=check,
        newline=newline,
    )


def sync_directory(
    *,
    path: Path,
    files: Mapping[Path, str],
    project_directory: Path,
    check: bool,
) -> int:
    """Sync files relative to an owned directory and remove its orphan files."""
    directory = project_directory / path
    changes = sum(
        remove_file(path=orphan, project_directory=project_directory, check=check)
        for orphan in sorted(
            entry.relative_to(project_directory)
            for entry in directory.rglob("*")
            if entry.is_file() and entry.relative_to(directory) not in files
        )
    )
    return changes + sum(
        sync_file(
            path=path / name,
            content=content,
            project_directory=project_directory,
            check=check,
            newline="\n",
        )
        for name, content in files.items()
    )


def remove_file(
    *,
    path: Path,
    project_directory: Path,
    check: bool = False,
) -> bool:
    """Remove ``path`` if it exists, and each parent directory left empty.

    Prints ``Removed`` in apply mode, ``Would remove`` in check mode.
    Returns ``True`` if a removal was (or would be) performed, ``False``
    if the file was already absent. Raises :class:`FileSyncError` when the
    file or a parent directory cannot be removed, naming the one that
    could not.

    As :func:`sync_file` creates each missing parent directory, the
    removal removes each parent directory that it leaves empty, up to
    but not including ``project_directory``. It stops at a symbolic link.

    The file removed is ``project_directory / path``. The log line still
    names ``path`` as given, so messages stay project-relative
    regardless of where the caller is running from.
    """
    target = project_directory / path
    parents = target.relative_to(project_directory).parents[:-1]
    with _naming_failure(action="remove", path=path):
        if not target.exists():
            return False
        if not check:
            target.unlink()
    print(f"{'Would remove' if check else 'Removed'} {path.as_posix()}")
    if not check:
        _remove_empty_parents(parents=parents, project_directory=project_directory)
    return True


def _remove_empty_parents(*, parents: Sequence[Path], project_directory: Path) -> None:
    """Remove each of ``parents``, nearest first, until one is not empty.

    Stops at a symbolic link. A directory that cannot be removed raises
    :class:`FileSyncError`, which names it.
    """
    for parent in parents:
        directory = project_directory / parent
        with _naming_failure(action="remove", path=parent):
            if directory.is_symlink() or any(directory.iterdir()):
                return
            directory.rmdir()
