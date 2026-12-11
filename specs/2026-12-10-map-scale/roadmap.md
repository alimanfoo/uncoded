# Roadmap: navigating a large codebase or doc collection

Every session that implements a stage should correct the specifications as
details change and say on its pull request what it corrected. It may change how
it delivers the stage when earlier work or implementation discoveries justify
that change. It should raise any change to the roadmap's stages, boundaries,
order or dependencies with the user instead of restructuring the roadmap itself.

## 1. Skip reserved directories and remove the docs escaping

**Delivers.** `read_helpers.root_files` skips any file whose project-relative
path has a directory component ending in `.yaml` or `.pyi`, in any case, and
returns the outermost such directory as skipped, once.
`extract.read_python_files` and `docs_map._read_doc_files` pass the skips up,
and `cli._warn_skipped` reports them, dropping a skip that both readers report
and counting each path once. In `docs_map.py`, the escaping goes: `_map_stem`'s
hashing, `_Directory.has_escaped_path`, the map path in `fold_value`, and the
splitting into spans in `_first_fitting_fold`, which no fold can reach once no
fold carries a path. The binary search stays, over one span. The doc navigation
skill and `_FILES_HEADER` lose "use the map path if shown". `docs/concepts.md`
loses the escaping paragraph, `docs/special-cases.md` replaces the `_map_stem`
entry with one for `root_files`, the story "A file that cannot be read or
parsed" gains a skipped directory, and the changelog gets a Breaking entry. See
the design's Components and "What changes, and what's removed" for the details.

**Done when.** The suite passes, with the escaping tests in
`tests/test_docs_map.py` removed, `test_skips_reserved_ancestor_of_a_doc_root`
in `tests/test_cli.py` expecting the warning, and coverage for a nested reserved
directory, a mixed-case name and a directory that both readers would report. Of
the generated files tracked in this repo, `uncoded sync` changes only the doc
navigation skill files.

**Leaves for later.** The fold rule, the binary search, the stub writer, the
rename and the code map's layout.

**Needs.** Nothing.

## 2. The fold rule, applied to docs

**Delivers.** `yaml_tree.py` becomes `map_tree.py`, holding nesting, rendering
without line wrapping, the fold rule with its running total, the `./` counts,
and building the project's map and every directory map with plain `D.yaml`
paths. `docs_map.py` keeps reading files and extracting headings and calls
`map_tree` with the docs header and the noun `heading`. `_Directory`, the rungs,
`_without_headings` and the binary search go, and so does the cliff. Each kind
of map has one fixed header, which includes the `./` line. The namespace map
keeps rendering one complete map, through `map_tree`'s renderer. The
import-linter contract follows the module rename. The docs map's entry in
`docs/concepts.md`, the story "The agent answers a question about the
documentation", the doc skill's zoom step, `docs/architecture.md` and the
changelog follow. See the design's "What the agent sees" and "The fold rule".

**Done when.** The suite passes. The fold tests in `tests/test_docs_map.py` are
rewritten to the new rule, including a file folding to `x.md: 1 heading`, and
new tests cover the order of levels inside files, ties by key path, folded
subdirectories counting toward a directory's count, a heading over 128
characters, and a map that the running total says fits fitting when rendered.
uncoded's own `docs.yaml` is unchanged below its header.

**Leaves for later.** The code map's budget and directory maps, and the code
skill.

**Needs.** Stage 1, for plain map paths: without escaping, they are only safe
once reserved directories are skipped.

## 3. Stubs onto `sync_directory`

**Delivers.** `sync_stubs` and `_remove_orphan_stubs` go. `stubs.py` returns
`{path: stub}`, and `cli._sync_code_index` passes it to `sync_directory` on
`.uncoded/stubs/`, or an empty mapping when there are no source roots. This
closes #444. `sync` now removes any stray file under `.uncoded/stubs/`, not only
`.pyi` files, and the symbolic link rules of `sync_directory` apply there.
`docs/architecture.md` follows: `stubs.py` only renders, and the link rule in
"Path boundary" covers the stubs directory too. The changelog gets an entry for
the stray-file removal.

**Done when.** The suite passes, with `TestSyncStubs*` in `tests/test_stubs.py`
replaced by rendering and CLI coverage, including detection and removal of a
stray non-`.pyi` file. The CLI tests expect orphan removals before stub writes
and a scan error when a file occupies `.uncoded/stubs/`. The shared writer
refuses directory junctions before it can descend into them, including when one
occupies the output directory. Stubs keep platform line endings, and directory
docs maps keep LF. The repository's complete stub trees match byte for byte when
the writers from before and after this stage index the same source snapshot.

**Leaves for later.** The stubs' path and the rename.

**Needs.** Nothing.

## 4. Rename to code map and move the stubs

**Delivers.** `namespace.yaml` becomes `code.yaml`, still one complete map. Its
header names it the code map and points to stubs under `.uncoded/code/`. The
stubs move from `.uncoded/stubs/` to `.uncoded/code/`. `namespace_map.py`
becomes `code_map.py`, with the import-linter contract and the tests. "Namespace
map" becomes "code map" in `docs/concepts.md`, the stories, `architecture.md`,
`standard.md`, `commands.md`, `AGENTS.md`, the README, the user pages, the code
navigation and consistency review skill sources and the review's description in
`skill.py`. The stub-style check in `.github/workflows/ci.yml` points at
`.uncoded/code`. `docs/upgrading.md` tells the developer to delete `.uncoded/`
before the first sync, and the changelog gets a Breaking entry.

**Done when.** The suite and CI pass, the stub-style check included. On this
repo, `code.yaml` differs from the old `namespace.yaml` only in its header, and
the stubs are byte for byte the same at their new paths.

**Leaves for later.** The code map's budget, LF line endings and directory maps.
The code skill still says to read `code.yaml` in full.

**Needs.** Nothing.

## 5. Code directory maps and zooming

**Delivers.** `code_map.py` passes its file entries to `map_tree`'s builder with
the code header and the noun `symbol`. `cli._sync_code_index` writes `code.yaml`
with LF line endings and passes the directory maps and the stubs, merged, to
`sync_directory` on `.uncoded/code/`. The writer takes the newline policy with
each file, so directory maps use LF and stubs keep platform line endings in one
cleanup pass. The code skill gains the zoom step, "a missing map or stub means
sync", and the dispatch rule's exception for a name the agent can't place. The
consistency review's orientation becomes "follow the folds". The stories ("Why
uncoded exists", "The agent starts a session", "The agent answers a question
about the code", the story that looks a rejected name up, "The agent runs the
consistency review", and the asymmetry sentence), the code map and code index
entries in `docs/concepts.md`, `AGENTS.md`'s Approach, `docs/agent-workflow.md`,
the README, `docs/index.md`, `docs/getting-started.md` and the changelog follow.
See the design's "The agent's workflow".

**Done when.** The suite passes, with tests for a class folding to `N symbols`,
a file folding whole, and a large generated project whose maps all fit and whose
directory maps sit beside its stubs. This repo's own `code.yaml` fits in 24,000
bytes, `.uncoded/code/` holds a map for every directory beside the stubs, and
`uncoded check` passes.

**Leaves for later.** A better consistency review for large codebases (#447),
and measuring how much recall zooming costs.

**Needs.** Stage 2, for `map_tree`'s builder. Stage 3, for the stubs written by
`sync_directory`, so the directory maps can join them in one mapping. Stage 4,
for `code.yaml` and the `.uncoded/code/` layout.
