# Design: navigating a large codebase or doc collection

This design answers [requirements.md](requirements.md), and it draws on
[reading-guide.md](reading-guide.md) for the code as it is.

## The solution

The code index becomes what the documentation index already is: a map for the
project and a map for every directory, each sized for one read. The namespace
map is renamed the **code map**. It lives at `.uncoded/code.yaml`, and the
directory maps and the stubs share one mirrored tree under `.uncoded/code/`.

Both kinds of map follow one fold rule. When a map doesn't fit, it folds one
node at a time and stops as soon as it fits. Detail deepest inside files folds
first, then whole files, then directories. Within each level, the node showing
the most entries folds first. A folded node shows a count in place of what it
hides, and the agent zooms by opening what's beside the map: a directory's own
map, a code file's stub, or a Markdown file itself. The docs map's cliff, where
every heading went at once, goes.

The docs maps' path escaping goes too. A directory whose name ends in `.yaml` or
`.pyi` would clash with a map or a stub, so it is skipped with a warning, as an
unreadable file is today.

Everything stays deterministic and static. `uncoded sync` writes every map and
stub. There's no new command. A small project's maps show everything, as today.

## Design models

These models are a starting point. Planning and implementation may revise them.

### What the agent sees

```text
.uncoded/
  code.yaml                   # code map of the project
  code/src.yaml               # code map of src/
  code/src/uncoded.yaml       # code map of src/uncoded/
  code/src/uncoded/cli.pyi    # stub of src/uncoded/cli.py
  docs.yaml                   # docs map of the project
  docs/docs.yaml              # docs map of docs/
```

Every directory on the path from the project directory to an indexed file has a
map. For `D/f.py`, the map is `.uncoded/code/D.yaml` and the stub is
`.uncoded/code/D/f.pyi`.

A map is a key hierarchy with counts on folded keys. This illustrative excerpt
shows a visible function and a folded class.

```yaml
src/:
  uncoded/:
    cli.py:
      main:
tests/:
  test_cli.py:
    TestSyncDocRoots: 23 symbols
```

- **Fold values** are `N files` for a directory, `N symbols` for a code file or
  class, and `N headings` for a Markdown file or heading. Each counts everything
  hidden beneath the key, at every depth.
- **Zoom paths.** Combine the map's directory with the path to the folded key to
  get a project-relative path. A folded directory leads to the corresponding
  `.yaml` path under `.uncoded/code/` or `.uncoded/docs/`. A folded code file or
  class leads to the file's `.pyi` path under `.uncoded/code/`. A folded
  Markdown file or heading leads to the Markdown file.
- **Headers.** Each kind of map has one fixed header, which includes the line
  saying that `./` counts entries directly in the directory and that the agent
  should list it. The docs header keeps the line about "(N)" suffixes.
- **The budget.** Each map is at most 24,000 bytes. Every map is written with LF
  line endings and rendered without line wrapping.
- **`./` counts.** When a map still doesn't fit with every directory beneath it
  folded, the directory's own files become `./: N files`, or
  `./: N files, M subdirectories`, as docs maps do today.

### The fold rule

For the map of a directory `D`, which is the project directory for the project's
map:

```text
1. If the whole subtree of D fits, write it.
2. Fold levels, in order: the deepest nesting inside files, then each shallower
   level up to the files themselves, then directories as one last level.
3. At each level, repeat:
     candidates = nodes at this level with children that are all leaves
                  (a folded node counts as a leaf)
     fold the candidate with the most children; ties go to the later key path
     update the running total
     stop as soon as the total fits
4. If every directory beneath D is folded and it still doesn't fit, use the
   ./ counts.
```

- **Levels inside a file** are nesting depth within the file, measured from the
  file. For code, a class's members are level 1 and a file's symbols level 0.
  For docs, it is heading nesting, not the number of `#`, so an h3 directly
  under an h1 is one level down. Measuring from the file, not the project root,
  keeps a `src/` layout from losing detail before `tests/`.
- **Directories** are one level whatever their depth. With every file folded, a
  directory becomes a candidate once all its subdirectories are folded. This is
  today's bottom-up docs rule, except that it counts every entry showing under a
  directory, files and folded subdirectories alike, not only its files.
- **Priority** uses the number of children showing directly under a node, which
  is roughly the number of lines its fold removes.
- **The running total** measures each key as it renders alone through the same
  YAML dumper. It adds two spaces per depth for each nonempty key line and
  accounts for any count. A long key with a value on a separate `:` line is an
  explicit YAML key. When its value is an expanded mapping, PyYAML puts the
  first child beside that colon, replacing the newline and the child's indent
  with a space. The total accounts for those saved bytes. A fold replaces the
  entry and its visible children with the entry carrying the count.
- **Ties** go to the later key path: the sequence of keys from the map's
  directory down to the node, compared key by key. A class or heading is ordered
  by its file's path, then its keys within the file.
- `D` itself never folds. Each directory's map runs the rule on its own subtree,
  with depth counted from that directory.

### Components

```text
cli._sync_code_index
  ├─ extract.read_python_files ─────────┐
  ├─ code_map: file entries ────────────┼─► map_tree: every bounded map
  ├─ stubs: {path.pyi: stub}            │
  ├─ sync_generated_file(".uncoded/code.yaml", project map)
  └─ sync_directory(".uncoded/code", directory maps | stubs)

cli._sync_documentation_index
  ├─ docs_map: file entries (headings) ─► map_tree
  ├─ sync_generated_file(".uncoded/docs.yaml", project map)
  └─ sync_directory(".uncoded/docs", directory maps)

read_helpers.root_files: skips paths with a .yaml or .pyi directory, reports them
```

- **`map_tree`** (foundation) replaces `yaml_tree.py`. It nests file entries by
  path, applies the fold rule, and renders every map. It takes the tree, the
  header and the noun for folds inside files (`symbol` or `heading`). It returns
  the project's map and the directory maps, keyed by path relative to the output
  directory. It tells files from directories by the trailing `/` on directory
  keys, so it needs no other parameter.
- **`code_map.py`** (middle) is `namespace_map.py` renamed. `build_code_maps`
  nests the file entries and calls `map_tree`.
- **`docs_map.py`** (middle) keeps file reading and heading extraction, and
  calls `map_tree`. Everything from `_Directory` down moves to `map_tree` or
  goes.
- **`stubs.py`** (middle) keeps rendering, so a stub's content is unchanged, as
  the requirements ask. It stops writing. It returns `{path: stub}` with each
  stub's path relative to `.uncoded/code/`.
- **`cli.py`** merges the code maps and the stubs into one mapping for
  `sync_directory`. Only the top layer can combine them, because middle-layer
  modules don't import each other. With no source roots, it removes `code.yaml`
  and passes an empty mapping, which empties `.uncoded/code/`, as the docs side
  does today. The writer receives a `FileContent` for each path, so it can write
  the code maps with LF and the stubs with platform line endings in one pass.
- **`read_helpers.root_files`** skips any file whose project-relative path has a
  directory component ending in `.yaml` or `.pyi`, in any case. It returns the
  outermost such directory as skipped, once, with the reason "its name ends in
  .yaml or .pyi, which the index reserves". Both readers return a dictionary of
  paths to reasons, including files they couldn't read or parse. `_sync` merges
  the dictionaries so `_warn_skipped` reports and counts each path once. A map
  can't clash with a stub, because a map is `X.yaml` for a directory `X` and a
  stub is `Y.pyi` for a file `Y.py`.
- The import-linter contract renames `namespace_map` to `code_map` and
  `yaml_tree` to `map_tree`.

### The agent's workflow

The code navigation skill:

1. **Orient.** Run `uv run uncoded sync`, then read `.uncoded/code.yaml`. A
   small project's map is complete. A large one shows less detail, and you zoom
   in. If your tool cuts a map off, read the rest by line range.
2. **Zoom.** A key with a count is folded. In `.uncoded/code/src.yaml`, `D/`
   leads to `.uncoded/code/src/D.yaml`. A folded `f.py` or class in that file
   leads to `.uncoded/code/src/f.pyi`. Repeat for each fold that looks relevant.
   If a map counts entries under `./`, list the directory. Sync if a map or stub
   the index points to is missing.
3. **Understand.** Read the stub before the source: `src/foo/bar.py` →
   `.uncoded/code/src/foo/bar.pyi`.
4. **Act.** `uncoded body` and `uncoded refs`, as today.
5. **A name you can't place.** If none of the maps you've read shows where a
   name is defined, search the code for its definition, then carry on with
   `body` and `refs`. This is the dispatch rule's one exception.
6. **Refresh**, as today.

The doc navigation skill keeps its shape. Its zoom step says a count can sit on
a directory, a file or a heading, and that a folded file or heading leads to the
file itself. "Use the map path if shown" goes.

The consistency review's orientation becomes: read `.uncoded/code.yaml` and
follow the folds until you hold as much of the vocabulary as you reasonably can.
A better review for large codebases is a separate issue.

## The motivating use case, walked through

The codebase is `_pytest`: 78 files and 2,653 symbols, whose namespace map today
is 57 KB. The task is to make a fixture lookup error suggest similarly named
fixtures. These figures come from a prototype of the fold rule.

1. **Session start.** The agent syncs and reads `.uncoded/code.yaml`, 23.6 KB.
   All six subdirectories are open, and all 78 files are listed. Most small
   files show their symbols. `junitxml.py`, for instance, lists 15 names, with
   `_NodeReporter: 18 symbols` folded. The largest files are folded whole, among
   them `fixtures.py: 149 symbols` and `hookspec.py: 53 symbols`.
2. **Zoom.** The task names fixtures, so the agent opens the stub beside the
   map, `.uncoded/code/_pytest/fixtures.pyi`, about 14 KB. It finds
   `FixtureLookupError` and the request methods that raise it.
3. **Act.** It reads `FixtureLookupError` with `uncoded body` and finds its
   callers with `uncoded refs`.

It reads about 38 KB in total, all of it in single reads. Today's map alone is
57 KB.

The rule folds the largest nodes first, so the most central modules are the
first to become counts, while small modules stay visible. That's how a map looks
when you zoom out: a city's name rather than its streets. The fold leads
straight to the stub, so the agent zooms one step further.

On the other measured codebases, the project's map keeps every file for uncoded,
rich, `_pytest` and pygments. uncoded folds one test class, and rich folds 4
nodes. For the standard library, a prototype run with every file's symbols
folded before any directory, but without counts on the folds, kept 784 of its
983 files. Counts on every folded file add about 12 KB, so the real map folds
more directories than that.

## What changes, and what's removed

- **`namespace.yaml` becomes `code.yaml`, and `.uncoded/stubs/` becomes
  `.uncoded/code/`.** Gains: the code index and the documentation index have the
  same layout, a map plus a mirrored directory, and the agent zooms both the
  same way. The concept "namespace map" becomes "code map", alongside "docs
  map".
- **The docs map's cliff goes.** `_without_headings`, `_FILES_HEADER` and the
  rung that dropped every heading at once are replaced by the fold rule. Gains:
  a map just over the budget loses a little, and each fold is marked where it
  is, not by one line in the header.
- **Path escaping goes.** `_map_stem`, `has_escaped_path`, map paths written
  into folds, and the ledger entry for `_map_stem` are removed. A `.yaml` or
  `.pyi` directory is skipped with a warning instead, under a new ledger entry
  for `root_files`. The map of `D/` is always `D.yaml`, and the skills give that
  one path rule. A project with such a directory loses those files from the
  index until the directory is renamed. A directory name over 250 bytes, which
  `_map_stem` hashed, now makes `sync` stop with a one-line error naming the map
  on a file system with a 255-byte filename limit. The ordinary error handling
  for a generated file covers this.
- **The binary search goes.** `_first_fitting_fold` and its splitting into spans
  are replaced by a single walk with a running total. Gains: the rule no longer
  needs folding to only ever shrink a map.
- **`_remove_orphan_stubs` and `sync_stubs`' writing go.** Stubs are written by
  `sync_directory` with the code maps. Gains: one way to keep a mirrored
  directory current, which closes #444. `sync` removes any stray file under
  `.uncoded/stubs/` from stage 3 onward, and `.uncoded/code/` after the move.
  Stage 3 keeps platform line endings for stubs. The shared writer refuses a
  directory junction before walking its target.
- **`yaml_tree.py` becomes `map_tree`.** Gains: one foundation module holds
  nesting, folding and rendering, so the two maps share every line of it.
- **Upgrading.** `docs/upgrading.md` tells the developer to delete `.uncoded/`
  before the first sync, so no stale `namespace.yaml` or `stubs/` is left for an
  agent to read. Gains: no code kept to clean up old paths.
- **Documents that change:** `docs/concepts.md` (namespace map → code map, docs
  map, code index, stub paths); `docs/stories.md` ("Why uncoded exists", "The
  agent starts a session", "The agent answers a question about the code" and
  "about the documentation", "The agent runs the consistency review", "A name
  defined twice in one module body or class body", the story that looks a
  rejected name up in the namespace map, and the asymmetry sentence, and "A file
  that cannot be read or parsed" gains a skipped directory);
  `docs/special-cases.md`; `docs/architecture.md`; `docs/standard.md` (its
  symmetry check reads the namespace map); `docs/commands.md`; `AGENTS.md`;
  `README.md`; `docs/agent-workflow.md`, `getting-started.md`, `index.md`,
  `configuration.md`, `compatibility.md`, `upgrading.md` and the changelog; the
  three skill sources and the consistency review's description in `skill.py`.
- **CI:** the stub-style check in `.github/workflows/ci.yml` runs
  `ruff format --check` on `.uncoded/stubs`. It must point at `.uncoded/code`,
  or it checks nothing.
- **Tests that change on purpose:**
  - `test_drops_headings_before_folding`, and the escaping tests in
    `test_docs_map.py`.
  - The other docs fold tests, such as
    `test_folds_eligible_directory_with_most_direct_files_then_later_path`. A
    file whose headings fold now shows a count, such as `x.md: 1 heading`, where
    today it's a bare key.
  - `test_skips_reserved_ancestor_of_a_doc_root` in `test_cli.py` replaces the
    hash collision test. It checks the warning and plain map paths.
  - Every `TestSyncStubs*` class in `test_stubs.py`, which go with `sync_stubs`.
  - The tests in `test_cli.py` that pin the order of printed lines.
    `sync_directory` removes orphans before it writes.
  - The test in `test_cli.py` that expects
    `cannot write .uncoded/stubs/src/mod.pyi` when a file sits where the stubs
    directory should be. Through `sync_directory` it becomes a scan error.
  - The namespace map's tests, which follow the rename.

This changes the layout of both indexes and what the skills tell the agent, so
it is a major release.

## Alternatives we rejected

- **Folding the biggest node anywhere, inside files or not.** On the standard
  library it kept 627 names from small modules and folded 755 file names into
  directory counts. A zoomed-out view should show the layout at lower
  resolution, not a few corners in detail.
- **Folding the deepest node in the project.** Depth from the project root
  measures layout, not detail. On uncoded it folded every class in `src/` and
  kept every test method, because `src/uncoded/` is two levels deeper than
  `tests/`.
- **A whole level at a time.** Dropping every class's members at once took
  uncoded's map from 24.8 KB to about 3 KB to save 800 bytes. It's the cliff
  again, only smaller.
- **Keeping the path escaping.** It handled names that almost never occur, at
  the cost of a hashing rule, paths in folds and a clause in each skill.
- **Code maps in `.uncoded/namespace/`, apart from the stubs.** It would have
  left two mirrored trees for one index, and two ways to keep them current.
- **Cleaning up old paths in `sync`.** A special case kept forever, for a step
  that happens once per project.

## Open questions

- **Claude's tokenizer** has not been measured. OpenAI's `o200k_base` gives
  about 4.4 bytes per token on uncoded's code map, so 24,000 bytes is about
  5,400 tokens.
- **Recall.** Nobody has measured how often an agent misses something by
  zooming, against what it misses today when it can't read the map at all.
