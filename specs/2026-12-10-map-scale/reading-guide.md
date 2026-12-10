# Reading guide: navigating a large codebase or doc collection

This guide is a route through the code that [requirements.md](requirements.md)
touches. It covers the namespace map, the docs map's folding, how both are
written, the stub as the level below a file, and the skills that tell the agent
how to read them.

## The big picture

Both maps start from the same shape. Each file becomes a nested dict of what's
inside it, symbols and their members for code, headings and their subheadings
for docs, with `None` at the leaves. `nest_by_path` in `map_tree.py` hangs those
file dicts under directory keys that end in `/`. By the time either map is
built, a code tree and a docs tree look alike: directories, then files, then a
nested tree of names inside each file.

Where they part ways is what happens next. `namespace_map.py` renders the whole
tree into one file, `.uncoded/namespace.yaml`, with no size check. `docs_map.py`
passes its tree to `build_maps` in `map_tree.py`, which folds each map
independently until it fits 24,000 bytes. Each directory gets its own map under
`.uncoded/docs/`, so a folded directory always has a deeper map behind it.

`cli.py` writes both. `_sync_code_index` writes the namespace map and hands the
stubs to `stubs.py`. `_sync_documentation_index` writes `.uncoded/docs.yaml` and
hands the directory maps to `sync_directory` in `sync.py`. What the agent does
with all this is plain Markdown in the package: `code_navigation.md`,
`doc_navigation.md` and `consistency_review.md`, which `skill.py` installs
unchanged apart from front matter and the provenance marker.

Read in this order: the shared tree, the fold rule, map paths, writing, the
stub, the skills, then the constraints.

## The shared tree

Start with `src/uncoded/namespace_map.py`, which is short. `_file_entry` maps
each symbol to `_members`, which gives a class's members as `{name: None}`, or
`None` for a class with no members and for anything that isn't a class. A name
defined twice in one body appears once, because it's a dict key.
`build_namespace_map` passes the file entries to `nest_by_path`, and
`render_namespace_map` renders them under `_NAMESPACE_HEADER` with
`render_yaml_tree`.

Then `src/uncoded/map_tree.py`: `nest_by_path` splits each project-relative path
on `/` and nests the entry under `dir/` keys, and `render_yaml_tree` dumps the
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
`.uncoded/docs/D.yaml`, mirroring the doc tree. `root_files` in
`read_helpers.py` skips directories ending in `.yaml` or `.pyi` regardless of
case, reserving those suffixes for generated files.

`DOCS_MAP_DIRECTORY` is the output directory that the CLI gives to
`sync_directory`. When code maps use the same builder, their directory maps will
go beside the stubs. `sync_stubs` currently places a stub at
`Path(rel_path).with_suffix(".pyi")` under `.uncoded/stubs/`.

## Writing the maps

Read `_sync_code_index` and `_sync_documentation_index` in `cli.py` side by
side, then `sync_directory` in `sync.py`.

`sync_directory` takes the directory it owns as an argument, so it isn't tied to
docs. `_scan_directory` walks what's on disk bottom-up and sorts it into wanted
files, orphans and blockers, which are directories sitting where a wanted file
must go. It removes orphans through `remove_file`, which prunes directories it
leaves empty. Then it removes blockers and writes each wanted file through
`sync_file` with LF line endings. In check mode it reports and changes nothing.
`_walk_directory` refuses a path with a symbolic link in it, and a link inside
the directory counts as an orphan. Both rules are on the ledger.

The docs side writes `.uncoded/docs.yaml` with `newline="\n"`, and the earlier
design says this keeps on-disk sizes equal on every platform. The code side
writes `.uncoded/namespace.yaml` through `sync_generated_file` with no
`newline`, so on Windows it gets CRLF. With no source roots, `_sync_code_index`
removes the namespace map by passing `None`. The docs side clears its directory
by passing `sync_directory` an empty mapping.

Stubs are written by `sync_stubs` in `stubs.py`. `_remove_orphan_stubs` cleans
up with its own walk. It removes only `.pyi` files, and
`test_stray_non_pyi_file_not_removed` pins that. Issue #444 tracks moving stubs
onto `sync_directory`.

## The stub, the level below a file

Read `_render_stub`, `_symbol_blocks` and `_render_class` in `stubs.py`. The
stub and the namespace map's `_file_entry` read the same `PythonFile` from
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

`code_navigation.md` tells the agent to read the namespace map "once, in full,
at session start". Its dispatch rule sends a symbol name to the index, never to
grep. `doc_navigation.md` follows a folded directory to
`.uncoded/docs/<project-relative-directory>.yaml` and a folded file or heading
to the Markdown file. It also says to read on by line range if a tool cuts a map
off, because 24,000 bytes isn't guaranteed to be under every tool's token limit.
`consistency_review.md` reads the namespace map in full.

## The constraints

- **Import layers.** In `pyproject.toml`, `namespace_map` and `docs_map` are
  both in the middle layer, and `docs/architecture.md` says no middle-layer
  module imports another. The shared `map_tree.py` lives in the foundation. The
  contract is `exhaustive = true`, so a new module fails until it's placed in a
  layer.
- **Special cases.** A conditional that names a situation rather than applying a
  rule needs an entry with its cause in `docs/special-cases.md`.
- **Coverage and complexity.** 100% branch coverage, and the complexity checks
  in `pyproject.toml`.
- **Tests.** `tests/test_docs_map.py` covers the fold order, counts and budget
  boundaries. `test_header_mentions_stub_pointer` in
  `tests/test_namespace_map.py` pins the namespace header's pointer to the
  stubs. `test_fold_points_to_directory_map_from_a_subdirectory` in
  `tests/test_cli.py` follows a fold end to end.

## The sharp edges

- **A fold can grow a map.** A count for a single short child can add more bytes
  than it saves; the running total handles either sign of the change.
- **Line endings.** The namespace map is written with the platform's line
  endings, and the docs maps with LF. A byte budget on the namespace map would
  mean different things on Windows unless that changes.
- **Two ways to sync a mirrored directory.** `sync_directory` for docs maps,
  `_remove_orphan_stubs` for stubs (#444). A namespace directory map would add a
  third user of one or the other.
