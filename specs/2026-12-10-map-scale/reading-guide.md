# Reading guide: navigating a large codebase or doc collection

This guide is a route through the code that [requirements.md](requirements.md)
touches. It covers the namespace map, the docs map's folding, how both are
written, the stub as the level below a file, and the skills that tell the agent
how to read them.

## The big picture

Both maps start from the same shape. Each file becomes a nested dict of what's
inside it, symbols and their members for code, headings and their subheadings
for docs, with `None` at the leaves. `nest_by_path` in `yaml_tree.py` hangs
those file dicts under directory keys that end in `/`. By the time either map is
built, a code tree and a docs tree look alike: directories, then files, then a
nested tree of names inside each file.

Where they part ways is what happens next. `namespace_map.py` renders the whole
tree into one file, `.uncoded/namespace.yaml`, with no size check. `docs_map.py`
turns the tree into a `_Directory` for every directory and, map by map, picks
the first view on a ladder that fits 24,000 bytes. Each directory gets its own
map under `.uncoded/docs/`, so a folded directory always has a deeper map behind
it.

`cli.py` writes both. `_sync_code_index` writes the namespace map and hands the
stubs to `stubs.py`. `_sync_documentation_index` writes `.uncoded/docs.yaml` and
hands the directory maps to `sync_directory` in `sync.py`. What the agent does
with all this is plain Markdown in the package: `code_navigation.md`,
`doc_navigation.md` and `consistency_review.md`, which `skill.py` installs
unchanged apart from front matter and the provenance marker.

Read in this order: the shared tree, the fold ladder, map paths, writing, the
stub, the skills, then the constraints.

## The shared tree

Start with `src/uncoded/namespace_map.py`, which is short. `_file_entry` maps
each symbol to `_members`, which gives a class's members as `{name: None}`, or
`None` for a class with no members and for anything that isn't a class. A name
defined twice in one body appears once, because it's a dict key.
`build_namespace_map` passes the file entries to `nest_by_path`, and
`render_namespace_map` renders them under `_NAMESPACE_HEADER` with
`render_yaml_tree`.

Then `src/uncoded/yaml_tree.py`: `nest_by_path` splits each project-relative
path on `/` and nests the entry under `dir/` keys, and `render_yaml_tree` dumps
the dict with `None` rendered as empty, after a comment header. Its `width`
parameter is `None` for complete maps, which leaves PyYAML's default line width.
Reduced docs maps pass `sys.maxsize`, so they're never wrapped.

In `src/uncoded/docs_map.py`, `_file_headings` builds the same kind of nested
dict for a Markdown file. `_directory` turns the nested tree into `_Directory`
records. It treats only keys ending in `/` as subdirectories and records
`file_count` (recursive) and `minimum_body_bytes`. That's a lower bound on the
rendered size: key lengths plus two bytes for the colon and newline, summed
through any nested dict by `_minimum_heading_bytes`, with indentation left out.
Apart from its names, nothing there depends on the leaves being headings.
Running `_directory` and `_bounded_map` on uncoded's own namespace tree works.
It gives an 889-byte map of 30 file names and no symbols, under the docs header.

The one thing `_Directory` has no notion of is a file, or anything inside a
file, as a unit that can be folded on its own. Its only foldable unit is a
directory.

## The fold ladder

Read `_bounded_map` in `docs_map.py`, then the helpers it calls. It keeps the
first rung that fits `_MAP_BUDGET`:

1. **Everything.** It is rendered only if the header plus `minimum_body_bytes`
   could fit, so a large tree is never rendered for nothing.
2. **Every file, no headings.** `_without_headings` with nothing folded. Every
   file becomes a bare key at once, and `_FILES_HEADER` says "Headings are left
   out". This is the cliff the requirements remove. The only sign of what was
   left out is that one line in the header.
3. **Fold subdirectories.** `_fold_order` gives the order: a directory becomes
   eligible once all its own subdirectories are folded. Among eligible ones, the
   most files directly in it goes first, and ties go to the later path. So
   folding works from the bottom up and the top of the tree stays visible.
   `_first_fitting_fold` binary-searches for the shortest run of that order that
   fits.
4. **Count.** `_counted_map` replaces the directory's own files with
   `./: N files`, keeping its folded subdirectories, and if that still doesn't
   fit, with `./: N files, M subdirectories`. `_DIRECT_FILES_HEADER` tells the
   agent to list the directory.

The binary search assumes the map shrinks as more is folded. The comment in
`_render_reduced` gives the reason: without line wrapping, a fold that only adds
a count can't grow the map. The known exception is a fold that has to spell out
an escaped map path, so `_first_fitting_fold` splits the order into spans at
those folds and searches each span.

## Map paths

Read `_map_path`, `_map_stem` and `_Directory.fold_value` in `docs_map.py`. The
map of directory `D/` is at `.uncoded/docs/D.yaml`, mirroring the doc tree. A
component that starts with `~`, ends in `.yaml` regardless of case, or exceeds
250 UTF-8 bytes is replaced by `~` and its SHA-256, so that a map file `a.yaml`
can't clash with a directory named `a.yaml/`. When any component of a
directory's map path is escaped, `fold_value` writes the map's path into the
fold, because the agent can't derive it. The hashing rule in `_map_stem` is on
the ledger in `docs/special-cases.md`. Writing the path into the fold isn't,
because the "Docs map" entry in `docs/concepts.md` states it as a rule.
`test_fold_names_its_map_when_its_own_component_is_escaped` and
`test_fold_names_its_map_when_an_ancestor_is_escaped` in
`tests/test_docs_map.py` pin it.

`DOCS_MAP_DIRECTORY` is the only output directory this knows about. A folded
directory in the namespace map would need its own maps somewhere, with the same
naming problem. A folded file or class wouldn't, because its deeper view is its
stub, which `sync_stubs` places by a fixed rule:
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
grep. `doc_navigation.md` already describes zooming: read the project map, then
`.uncoded/docs/<directory>.yaml` or the path a fold gives, and search across the
files for anything spanning directories. It also says to read on by line range
if a tool cuts a map off, because 24,000 bytes isn't guaranteed to be under
every tool's token limit. `consistency_review.md` reads the namespace map in
full.

## The constraints

- **Import layers.** In `pyproject.toml`, `namespace_map` and `docs_map` are
  both in the middle layer, and `docs/architecture.md` says no middle-layer
  module imports another. Fold code shared by the two maps has to live in the
  foundation, in `yaml_tree.py` or a new module. The contract is
  `exhaustive = true`, so a new module fails until it's placed in a layer.
- **Special cases.** A conditional that names a situation rather than applying a
  rule needs an entry with its cause in `docs/special-cases.md`.
- **Coverage and complexity.** 100% branch coverage, and the complexity checks
  in `pyproject.toml`. `docs/measurement.md` names `docs_map.py` (346 lines) as
  the largest module after `cli.py`.
- **Tests that pin today.** `test_drops_headings_before_folding` in
  `tests/test_docs_map.py` pins the cliff. `test_header_mentions_stub_pointer`
  in `tests/test_namespace_map.py` pins the namespace header's pointer to the
  stubs. `test_fold_points_to_directory_map_from_a_subdirectory` in
  `tests/test_cli.py` pins a fold end to end.
- **Docs that say the same.** The "Docs map" entry in `docs/concepts.md` says a
  map leaves out headings before folding directories. "The agent answers a
  question about the documentation" in `docs/stories.md` says a map can omit all
  headings. `_FILES_HEADER` in `docs_map.py` says it to the agent.

## The sharp edges

- **The cliff is one global switch.** Rung two strips headings from every file
  at once and marks it only in the header. Nothing in the map marks an
  individual file as folded, so gradual folding needs a per-fold mark that
  doesn't exist yet.
- **"Folding only shrinks" may stop holding.** The binary search in
  `_first_fitting_fold` relies on it. A directory fold never costs more than it
  saves, though for a directory holding one file named `.md` it saves nothing. A
  small fold inside a file might cost more. A class with one short member
  renders as `Foo:` and an indented `x:`, 10 bytes. Written as, say,
  `Foo: 1 member`, it would be 14. That's arithmetic on a made-up format, not
  something that has been run.
- **Docs-specific names in generic code.** `_minimum_heading_bytes`,
  `_without_headings`, the "file" and "subdirectory" counts in `fold_value` and
  `_counted_map`, `DOCS_MAP_DIRECTORY` and the header constants are the only
  parts of `docs_map.py`'s folding that assume docs.
- **Line endings.** The namespace map is written with the platform's line
  endings, and the docs maps with LF. A byte budget on the namespace map would
  mean different things on Windows unless that changes.
- **Two ways to sync a mirrored directory.** `sync_directory` for docs maps,
  `_remove_orphan_stubs` for stubs (#444). A namespace directory map would add a
  third user of one or the other.
