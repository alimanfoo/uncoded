# Architecture

uncoded builds static code and documentation indexes. The CLI reads the
configuration, validates roots, and coordinates extraction and file writes.

## Sync pipeline

| Module        | Responsibility                                                                                                                          |
| ------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| `config.py`   | Finds the nearest configuration, checks its settings, resolves the project directory, checks roots, and renders the file `init` writes. |
| `cli.py`      | Dispatches the configured work.                                                                                                         |
| `extract.py`  | Extracts the imports and symbols of parseable Python files, with their signatures and assignments.                                      |
| `code_map.py` | Builds symbol entries and passes them to `map_tree.py` for bounded code maps.                                                           |
| `stubs.py`    | Renders stub contents keyed by their paths in the mirrored `.pyi` tree.                                                                 |
| `docs_map.py` | Extracts Markdown headings and passes the hierarchy to `map_tree.py` for bounded docs maps.                                             |
| `map_tree.py` | Nests file entries, folds maps to the byte budget, and renders the project and directory maps as YAML.                                  |
| `skill.py`    | Writes navigation and consistency review skills to both agent directories.                                                              |
| `sync.py`     | Writes and removes generated files only when needed. Reports changes without writing in check mode.                                     |

The code index and the documentation index are independent. Removing every root
of one kind removes that part of the index, and its skills, on the next sync.

The skill sources ship as Markdown files in the package. `skill.py` renders them
into installed skill files. `markers.py` defines the provenance marker shared by
every generated output.

## Symbol tools

`resolver.py` locates a named Python symbol in the abstract syntax tree and
records its source position. `body.py` uses that location to return the original
source text.

`refs.py` sends the position to a one-shot `ty` language server, then sorts and
formats the returned references. `ty` resolves the references; uncoded provides
the command and output format.

## Layers

The modules form three layers, and each module imports only from the layers
below it.

1. `cli.py` is the top layer. It reads the configuration and calls the layer
   below for each command.
2. The middle layer holds one module for each generated file or tool. None of
   them imports another.
3. The foundation holds every other module. These modules can import one
   another.

An import-linter contract in `pyproject.toml` lists the modules in each layer
and checks the imports. A new module fails the check until the import-linter
contract places it in a layer.

## Path boundary

`sync` and `check` anchor all generated files at the configuration file's parent
directory. Every configured root must remain inside that directory after
resolving symbolic links.

The directory maps and stubs use the same directory writer. It refuses symbolic
links in either output directory's path and treats symbolic links inside either
directory as orphan files. It refuses directory junctions in an output
directory's path or inside it.

The CLI gives the writer directory code maps and stubs together for one cleanup
pass. Maps use LF line endings and stubs use platform line endings.

`body` and `refs` find the project directory in the same way, and resolve their
`--in` paths from the current working directory. An `--in` file must also be
inside the project directory after resolving symbolic links. `refs` gives ty the
project directory as its workspace.
