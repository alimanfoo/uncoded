# Reading guide: navigating a large codebase or doc collection

This guide is a route through the code that [requirements.md](requirements.md)
touches. It covers the code map, the docs map's folding, how both are written,
the stub as the level below a file, and the skills that tell the agent how to
read them.

## The big picture

Both maps start from the same shape. Each file becomes a nested dict of what's
inside it, symbols and their members for code, headings and their subheadings
for docs, with `None` at the leaves. `nest_by_path` in `map_tree.py` hangs those
file dicts under directory keys that end in `/`. By the time either map is
built, a code tree and a docs tree look alike: directories, then files, then a
nested tree of names inside each file.

Both `code_map.py` and `docs_map.py` pass their trees to `build_maps` in
`map_tree.py`, which folds each map independently until it fits 24,000 bytes.
Each directory gets its own map under `.uncoded/code/` or `.uncoded/docs/`.

`cli.py` writes both. `_sync_code_index` writes `.uncoded/code.yaml`, and
`_sync_documentation_index` writes `.uncoded/docs.yaml`. Both pass their
mirrored files to `sync_directory` in `sync.py`. What the agent does with all
this is plain Markdown in the package: `code_navigation.md`, `doc_navigation.md`
and `consistency_review.md`, which `skill.py` installs unchanged apart from
front matter and the provenance marker.

Read in this order: the shared tree, the fold rule, map paths, writing, the
stub, the skills, then the constraints.

## The shared tree

Start with `src/uncoded/code_map.py`, which is short. `_file_entry` maps each
symbol to `_members`, which gives a class's members as `{name: None}`, or `None`
for a class with no members and for anything that isn't a class. A name defined
twice in one body appears once, because it's a dict key. `build_code_maps` nests
the file entries and supplies the code map header and the noun `symbol` to
`build_maps`.

Then `src/uncoded/map_tree.py`: `nest_by_path` splits each project-relative path
on `/` and nests the entry under `dir/` keys, and `_render_yaml_tree` dumps the
dict with `None` rendered as empty, after a comment header. The shared renderer
uses PyYAML without line wrapping.

In `src/uncoded/docs_map.py`, `_file_headings` builds the same kind of nested
dict for a Markdown file. `build_docs_index` supplies the docs header and the
noun `heading` to `build_maps`.

## The fold rule

Read `_bounded_map` in `map_tree.py`, then the helpers it calls.

1. `_measure` totals the rendered entry sizes and records the fold candidates. A
   candidate knows its nesting level inside a file, how many entries a fold
   hides, and how many of its children still need to fold. Directories share one
   level below files.
2. `_fold_order` ranks candidates by level, number of direct children, and key
   path. It uses a heap of eligible ranks. A parent enters the heap when its
   last candidate child folds.
3. `_fold_entry` updates the map and returns the byte change, using the same
   measurements as the initial total. `_bounded_map` renders as soon as the
   running total fits.
4. `_counted_map` handles a map that still exceeds the budget. It replaces the
   directory's own files with `./: N files`, keeping folded subdirectories if
   they fit. Otherwise it counts the files and subdirectories under `./`. The
   header tells the agent to list the directory.

`_entry_bytes` measures each distinct key once per index build with the same
YAML dumper used for the finished map. It accounts for indentation and the
compact layout of the first child beneath an explicit YAML key.

## Map paths

Read `_directories` in `map_tree.py`. The map of directory `D/` is at
`.uncoded/code/D.yaml` or `.uncoded/docs/D.yaml`, mirroring the indexed tree.
`root_files` in `read_helpers.py` skips directories ending in `.yaml` or `.pyi`
regardless of case, reserving those suffixes for generated files.

`DOCS_MAP_DIRECTORY` is the output directory that the CLI gives to
`sync_directory` for documentation. Directory code maps share the code index's
directory with stubs. `render_stubs` replaces the final `.py` on each
project-relative path with `.pyi`, and the CLI writes the stubs under
`.uncoded/code/`.

## Writing the maps

Read `_sync_code_index` and `_sync_documentation_index` in `cli.py` side by
side, then `sync_directory` in `sync.py`.

`sync_directory` takes the directory it owns as an argument, so it isn't tied to
docs. `_scan_directory` walks what's on disk and lists wanted files, orphans and
blockers, which are directories sitting where a wanted file must go. It removes
orphans through `remove_file`, which prunes directories it leaves empty. Then it
removes blockers from the bottom up and writes wanted files through `sync_file`.
In check mode it reports and changes nothing. `_walk_directory` refuses
directory junctions before it descends into them and refuses symbolic links in
the output path. `_scan_directory` treats symbolic links inside the directory as
orphans.

Both project maps use `newline="\n"` to keep on-disk sizes equal across
platforms. For directory maps and stubs the caller passes a `FileContent` per
output path. Directory code maps and stubs share one `sync_directory` call, with
LF for maps and platform line endings for stubs. With no source roots,
`_sync_code_index` removes the project's code map by passing `None`. Each index
clears its directory by passing `sync_directory` an empty mapping.

## The stub, the level below a file

Read `_render_stub`, `_symbol_blocks` and `_render_class` in `stubs.py`. The
stub and the code map's `_file_entry` read the same `PythonFile` from
`extract.py`. The stub writes every symbol in source order and every member of
every class beneath it. Where the map lists a name defined twice once, the stub
writes each definition (`test_shows_each_definition_of_a_name_defined_twice` in
`tests/test_stubs.py`). So every name the map could fold away, whether a file's
symbols or a class's members, is in that file's stub.

The stub also carries imports, bases and signatures, so it's much bigger than
the map's entry for the same file. The largest measured were 10 to 26 KB, in
`_pytest`, pygments and the standard library. Zooming from a fold into a stub
can cost far more than the fold saved.

## The skills

Read `src/uncoded/code_navigation.md`, `doc_navigation.md` and
`consistency_review.md`, then `_SKILLS` and `_render_content` in `skill.py`,
which only add front matter and the marker. So the skills change by editing
those Markdown files.

`code_navigation.md` starts with the project's code map and follows folds into
directory code maps and stubs. It allows text search when the maps the agent has
read give it no file for the name. `doc_navigation.md` follows a folded
directory to `.uncoded/docs/<project-relative-directory>.yaml` and a folded file
or heading to the Markdown file. It also says to read on by line range if a tool
cuts a map off, because 24,000 bytes isn't guaranteed to be under every tool's
token limit. `consistency_review.md` follows folds as the agent's context
allows.

## The constraints

- **Import layers.** In `pyproject.toml`, `code_map` and `docs_map` are both in
  the middle layer, and `docs/architecture.md` says no middle-layer module
  imports another. The shared `map_tree.py` lives in the foundation. The
  contract is `exhaustive = true`, so a new module fails until it's placed in a
  layer.
- **Special cases.** A conditional that names a situation rather than applying a
  rule needs an entry with its cause in `docs/special-cases.md`.
- **Coverage and complexity.** 100% branch coverage, and the complexity checks
  in `pyproject.toml`.
- **Tests.** `tests/test_docs_map.py` covers the fold order, counts and budget
  boundaries. `tests/test_code_map.py` covers class and file folds and the zoom
  header. `tests/test_cli.py` checks the map budget and mirrored paths on a
  large generated Python project and checks on-disk line endings.

## The sharp edges

- **A fold can grow a map.** A count for a single short child can add more bytes
  than it saves; the running total handles either sign of the change.
- **Line endings.** The byte budget counts LF, so both kinds of maps use LF on
  disk. Stubs use platform line endings even when they share the directory.
