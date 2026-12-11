"""Generate .pyi stub files for agent navigation."""

from pathlib import Path

from uncoded.extract import (
    AssignmentSymbol,
    ClassSymbol,
    FunctionSymbol,
    Parameter,
    PropertySymbol,
    PythonFile,
    Symbol,
    TypeAliasSymbol,
)
from uncoded.markers import GENERATED_MARKER

# Width cap for inlining the right-hand side of an assignment. If the source of
# the right-hand side exceeds this, it is elided to "..." so stubs stay compact
# and stable.
_VALUE_WIDTH_CAP = 80


def _render_value(*, value: str) -> str:
    """Return the source of a value, elided to '...' if too long or multi-line."""
    if len(value) > _VALUE_WIDTH_CAP or "\n" in value:
        return "..."
    return value


def _render_param(*, param: Parameter) -> str:
    """Render a single parameter as a string for a function signature."""
    if param.annotation:
        return f"{param.name}: {param.annotation}"
    return param.name


def _render_function(*, func: FunctionSymbol, indent: str = "") -> str:
    """Render a function or method as a stub line, indented for methods."""
    params_str = ", ".join(_render_param(param=param) for param in func.params)
    ret = f" -> {func.return_annotation}" if func.return_annotation else ""
    prefix = "async def" if func.is_async else "def"
    return f"{indent}{prefix} {func.name}({params_str}){ret}: ..."


def _render_assignment(
    *, assignment: AssignmentSymbol | TypeAliasSymbol, indent: str = ""
) -> str:
    """Render an assignment, at module level or in a class body, as a stub line."""
    if isinstance(assignment, TypeAliasSymbol):
        value = _render_value(value=assignment.value)
        return f"{indent}type {assignment.name} = {value}"
    head = (
        f"{assignment.name}: {assignment.annotation}"
        if assignment.annotation
        else assignment.name
    )
    if assignment.value is None:
        return f"{indent}{head}"
    return f"{indent}{head} = {_render_value(value=assignment.value)}"


def _render_property(*, prop: PropertySymbol, indent: str = "") -> str:
    """Render a property as a stub line."""
    annotation = f": {prop.annotation}" if prop.annotation else ""
    return f"{indent}{prop.name}{annotation}"


def _join_blocks(*, blocks: list[list[str]]) -> list[str]:
    """Join the blocks of stub lines that are not empty, with a blank line between."""
    lines: list[str] = []
    for block in filter(None, blocks):
        if lines:
            lines.append("")
        lines.extend(block)
    return lines


def _render_line(
    *,
    symbol: AssignmentSymbol | TypeAliasSymbol | FunctionSymbol | PropertySymbol,
    indent: str = "",
) -> str:
    """Render a symbol that is not a class as a stub line."""
    if isinstance(symbol, FunctionSymbol):
        return _render_function(func=symbol, indent=indent)
    if isinstance(symbol, PropertySymbol):
        return _render_property(prop=symbol, indent=indent)
    return _render_assignment(assignment=symbol, indent=indent)


def _render_class(*, cls: ClassSymbol) -> list[str]:
    bases_str = f"({', '.join(cls.bases)})" if cls.bases else ""
    header = f"class {cls.name}{bases_str}:"
    if not cls.members:
        return [f"{header} ..."]
    return [
        header,
        *(_render_line(symbol=member, indent="    ") for member in cls.members),
    ]


def _render_symbol(*, symbol: Symbol) -> list[str]:
    """Render a symbol of a module body as stub lines."""
    if isinstance(symbol, ClassSymbol):
        return _render_class(cls=symbol)
    return [_render_line(symbol=symbol)]


def _symbol_blocks(*, symbols: list[Symbol]) -> list[list[str]]:
    """Render symbols in order as blocks of stub lines.

    Consecutive one-line definitions of one kind share a block, and a ``type``
    statement is of the kind of an assignment. Each class with members is a
    block of its own.
    """
    blocks: list[list[str]] = []
    previous_kind = None
    for symbol in symbols:
        lines = _render_symbol(symbol=symbol)
        kind = AssignmentSymbol if isinstance(symbol, TypeAliasSymbol) else type(symbol)
        if len(lines) > 1:
            kind = None
        if kind is not None and kind == previous_kind:
            blocks[-1].extend(lines)
        else:
            blocks.append(lines)
        previous_kind = kind
    return blocks


def _render_stub(*, python_file: PythonFile) -> str:
    """Render a PythonFile as a .pyi file string, in the standard stub style.

    The standard stub style is the one that ruff and Black write for .pyi files.
    Symbols keep their source order. Each definition is one line, except a class
    with members. A blank line separates each two blocks: the header, the
    imports, each run of one-line definitions of one kind, and each class with
    members.
    """
    blocks = [
        [f"# {GENERATED_MARKER}", f"# {python_file.rel_path}"],
        python_file.imports,
        *_symbol_blocks(symbols=python_file.symbols),
    ]
    return "\n".join(_join_blocks(blocks=blocks)) + "\n"


def render_stubs(*, python_files: list[PythonFile]) -> dict[Path, str]:
    """Return stub contents keyed by path relative to the stubs directory."""
    return {
        Path(python_file.rel_path[: -len(".py")] + ".pyi"): _render_stub(
            python_file=python_file
        )
        for python_file in python_files
    }
