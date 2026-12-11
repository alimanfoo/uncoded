"""Content-aware file writes with an optional check-only mode.

Every generated file routes through :func:`sync_file` or
:func:`_remove_file`. The helpers write only when content changes. When
``check=True``, they report the prospective action without touching disk.

``check=True`` is what powers ``uncoded check``: the same pipeline runs, but
the writers never change the tree, and the CLI exits non-zero if any helper
reports a change. That checks whether the generated files are current, and
changes nothing.
"""

from collections.abc import Generator, Mapping, Sequence, Set
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from pathlib import Path

from uncoded.read_helpers import failure_reason


class FileSyncError(Exception):
    """Raised when a file cannot be read, written or removed.

    The message names the file, relative to the project directory, what
    could not be done to it, and why.
    """


@dataclass(frozen=True, kw_only=True)
class FileContent:
    """Text and newline policy for a file in a generated directory."""

    text: str
    newline: str | None


@contextmanager
def _naming_failure(*, action: str, path: Path) -> Generator[None]:
    """Turn a failure to ``action`` the file at ``path`` into a FileSyncError."""
    try:
        yield
    except (OSError, UnicodeDecodeError) as e:
        reason = failure_reason(error=e)
        raise FileSyncError(f"cannot {action} {path.as_posix()}: {reason}") from e


def _report_write(*, path: Path, exists: bool, check: bool) -> None:
    if exists:
        print(f"{'Would update' if check else 'Updated'} {path.as_posix()}")
    else:
        print(f"{'Would write' if check else 'Wrote'} {path.as_posix()}")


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
    existing = None
    read_newline = None if newline is None else ""
    with (
        _naming_failure(action="read", path=path),
        suppress(FileNotFoundError, NotADirectoryError),
        target.open(encoding="utf-8", newline=read_newline) as previous,
    ):
        existing = previous.read()
    if existing == content.replace("\n", newline or "\n"):
        return False
    if not check:
        with _naming_failure(action="write", path=path):
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8", newline=newline)
    _report_write(path=path, exists=existing is not None, check=check)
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
        return _remove_file(path=path, project_directory=project_directory, check=check)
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
    files: Mapping[Path, FileContent],
    project_directory: Path,
    check: bool,
) -> int:
    """Sync files relative to an owned directory and remove its orphan files."""
    wanted = {path / name: content for name, content in files.items()}
    existing, orphans, blockers = _scan_directory(
        path=path, project_directory=project_directory, wanted=wanted.keys()
    )
    changes = sum(
        _remove_file(path=orphan, project_directory=project_directory, check=check)
        for orphan in sorted(orphans)
    )
    if not check:
        for blocker in reversed(blockers):
            with (
                _naming_failure(action="remove", path=blocker),
                suppress(FileNotFoundError),
            ):
                (project_directory / blocker).rmdir()
    for name, content in wanted.items():
        if check and name not in existing:
            _report_write(path=name, exists=False, check=True)
            changes += 1
            continue
        changes += sync_file(
            path=name,
            content=content.text,
            project_directory=project_directory,
            check=check,
            newline=content.newline,
        )
    return changes


def _scan_directory(
    *, path: Path, project_directory: Path, wanted: Set[Path]
) -> tuple[set[Path], list[Path], list[Path]]:
    entries = _walk_directory(path=path, project_directory=project_directory)
    existing: set[Path] = set()
    orphans: list[Path] = []
    blockers: list[Path] = []
    for directory, names in entries:
        if any(part in wanted for part in (directory, *directory.parents)):
            blockers.append(directory)
        for name in names:
            entry = directory / name
            if entry in wanted and not (project_directory / entry).is_symlink():
                existing.add(entry)
            else:
                orphans.append(entry)
    return existing, orphans, blockers


def _walk_directory(
    *, path: Path, project_directory: Path
) -> Generator[tuple[Path, list[str]]]:
    """Walk an owned directory, inspecting subdirectories before descending."""
    directory = project_directory / path
    errors: list[OSError] = []
    with _naming_failure(action="scan", path=path):
        for part in (path, *path.parents):
            _check_scan_path(path=part, project_directory=project_directory)
        try:
            directory.stat()
        except FileNotFoundError:
            return
        for current, children, names in directory.walk(on_error=errors.append):
            relative = current.relative_to(project_directory)
            for child in children:
                _check_scan_path(
                    path=relative / child, project_directory=project_directory
                )
            yield relative, names
        if errors:
            raise errors[0]


def _check_scan_path(*, path: Path, project_directory: Path) -> None:
    target = project_directory / path
    if target.is_symlink():
        raise FileSyncError(f"cannot scan {path.as_posix()}: symbolic link in path")
    if target.is_junction():
        raise FileSyncError(
            f"cannot scan {path.as_posix()}: directory junction in path"
        )


def _remove_file(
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
        if not target.exists() and not target.is_symlink():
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
