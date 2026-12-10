# Reading guide: the docs map

This guide records the code before the change in
[requirements.md](requirements.md): letting an agent navigate a documentation
collection too big for the docs map to be read in one go. It says what to read,
in what order, and what you'll find in that revision. See [design.md](design.md)
for the implementation's map builder and sync path.

## The big picture

The docs map is entirely a build-time product. When `uncoded sync` runs, it
reads every Markdown file under the doc roots, turns each file's headings into a
nested dict, hangs those under their directories, renders the result as YAML and
writes one file, `.uncoded/docs.yaml`. Nothing in uncoded reads that file back,
and no command serves any part of it.

The other half is the doc navigation skill, which tells the agent to read that
file "once, in full, at session start". It says nothing about what to do when
the file is too big. On a large collection, the maintainer has seen agents read
a chunk, say the file is too big and fall back to grep. Nothing in uncoded asks
for that: it is the agent improvising.

The pipeline has four steps, and each makes one kind of decision:

1. **Which files.** The doc roots, checked and globbed for `*.md`, sorted by
   path.
2. **Which headings.** CommonMark ATX headings with non-empty text.
3. **How they nest.** Each heading sits under the nearest preceding heading of a
   smaller level.
4. **What shape.** Files under directory keys, rendered as YAML with a header.

No step decides how much to include. There is no depth, no budget and no notion
of part of the tree. The change in the requirements touches both halves: what
gets built, and what the skill tells the agent to do.

To get a feel for the scale, here is the map of the private collection in the
requirements (about 920 files) cut at each nesting depth, measured with a
throwaway script over the existing `docs.yaml`:

| Included                           | Lines | Bytes   |
| ---------------------------------- | ----- | ------- |
| Directories and files, no headings | 1,110 | 34,600  |
| Plus the first level of headings   | 2,173 | 104,403 |
| Plus the second level              | 5,194 | 218,067 |
| Every heading                      | 7,562 | 329,547 |

The script loads the existing `docs.yaml` and re-renders it with the checkout's
`render_yaml_tree`, without the header. The full re-render matches the file on
disk byte for byte, apart from the header. The collection changes, so these
figures are a snapshot. The bare file tree is plausibly one read. One level of
headings across the whole collection is not. These are bytes, not tokens, and
Claude Code's and Codex's read limits have not been checked against their own
documentation.

## The route

Read in this order, which follows the data from the command down and then out to
the agent:

1. `src/uncoded/cli.py`: `_sync`, then `_sync_documentation_index`, then `main`.
2. `src/uncoded/read_helpers.py`: `root_files`. Then `src/uncoded/docs_map.py`:
   `read_doc_files`.
3. `src/uncoded/docs_map.py`: `_extract_headings`, `_file_headings`,
   `_unique_key`, `_collapse_empty`, `build_docs_map`.
4. `src/uncoded/yaml_tree.py`: `nest_by_path`, `render_yaml_tree`. Then
   `_DOCS_HEADER` in `docs_map.py`.
5. `src/uncoded/sync.py`: `sync_generated_file`, `sync_file`, `remove_file`.
   Then `src/uncoded/stubs.py`: `sync_stubs`, `_remove_orphan_stubs`.
6. `src/uncoded/doc_navigation.md`, then `src/uncoded/skill.py`: `_SKILLS`,
   `_render_content`, `_sync_one_skill`, `agent_instructions`.
7. The governing documents: `docs/concepts.md`, `docs/stories.md`,
   `docs/compatibility.md`, `docs/standard.md` ("Few concepts", "Symmetry"), and
   the import-linter contract in `pyproject.toml`.

The tests that pin the behaviour down are `tests/test_docs_map.py` and
`TestSyncDocRoots` in `tests/test_cli.py`.

## Sync and the commands

**Where:** `cli.py`, `_sync`, `_sync_documentation_index`, `main`.

`_sync` refuses a configuration that names no roots. It validates every root
before writing anything, then writes `.uncoded/.gitignore`, the code index, the
skills, and last the docs map, then prints warnings for skipped files.
`uncoded check` runs the same function with `check=True`, so anything sync
writes, check compares.

`_sync_documentation_index` builds the whole map from every file, or passes
`None` when there are no doc roots, which removes the file. The path
`.uncoded/docs.yaml` is written into this function, and it is the documentation
index's only output.

Commands are argparse subparsers in `main`. Each binds a way to find the
configuration and an action. `body` and `refs` share a parent parser for their
arguments, which is the nearest pattern to an on-demand view command. Each
command's `--help` is pasted into `docs/commands.md` by a cog block. A new
command's name and one-line help appear there automatically, in the top-level
help. Its own `--help` appears only once someone adds a `help_block` call for
it, and nothing checks that they do.

## Finding and reading the files

**Where:** `read_helpers.py`, `root_files`. `docs_map.py`, `read_doc_files`.
Root checks are in `config.py`, `validate_root`.

`validate_root` requires a doc root to be inside the project directory and to be
a directory or a `.md` file. `root_files` resolves each root. A file root lists
itself, and a directory root lists what `rglob` finds for the pattern, at any
depth. Results are keyed by project-relative path with `/` separators, so a file
under overlapping roots appears once, and they come back sorted by that path
string. The code index uses the same helper with `*.py`.

That sort is the only ordering in the docs map. It is plain string order, so
uppercase comes before lowercase, and directories and files are interleaved, not
grouped.

`read_doc_files` reads each file as UTF-8, dropping a byte-order mark. A file
that fails becomes a `SkippedFile` with a reason, which `_sync` prints as a
warning. Every file's whole text is held in memory until the map is built.

Every file's path is known here, before any heading is read, so a count such as
"this directory, 40 files" needs nothing more than this step. Nothing counts
them today.

## Headings and levels

**Where:** `docs_map.py`, `_extract_headings`, `_file_headings`, `_unique_key`,
`_collapse_empty`.

`_extract_headings` parses with markdown-it in CommonMark mode. It keeps each
`heading_open` token whose markup is all `#`, which excludes underlined
headings, and drops headings with empty text. The title is the inline token's
raw content, so inline Markdown such as backticks stays in. The output is a flat
list of (level, title) pairs, where level is the number of `#`s.

`_file_headings` builds the tree with a stack. For each heading it pops until
the top has a smaller level, and puts the heading under it. `_unique_key` adds "
(2)", " (3)" and so on to repeated sibling titles. `_collapse_empty` turns empty
dicts into `None`, so leaves render as bare `key:`, and a file with no headings
is listed with nothing under it.

The tree keeps nesting and throws the level away. `## Config` followed by
`#### Advanced` gives two levels of nesting, not four, and a file that starts at
`##` puts its first heading at the top
(`test_level_skip_attaches_to_nearest_shallower`,
`test_heading_not_starting_at_h1`). A request for "down to h3" could mean the
third `#` level, which only the parsed pairs know, or the third level of
nesting, which is all the built map holds. The two differ for any file that
skips a level or doesn't start at `#`. The design has to choose.

## Nesting and rendering

**Where:** `yaml_tree.py`, `nest_by_path`, `render_yaml_tree`. `docs_map.py`,
`_DOCS_HEADER`, `render_docs_map`.

`nest_by_path` splits each path on `/`, makes a `dir/` key per directory with
`setdefault`, and puts the file's tree under its name, in the sorted order from
`root_files`. `render_yaml_tree` calls `yaml.dump` with a dumper that writes
`None` as nothing, without sorting keys, and prepends the header. The namespace
map uses the same two functions through `namespace_map.py`.

## Writing and keeping files current

**Where:** `sync.py`, `sync_generated_file`, `sync_file`, `remove_file`.
`stubs.py`, `sync_stubs`, `_remove_orphan_stubs`.

Every generated file is written by `sync_file` or removed by `remove_file`. The
namespace map, the docs map and the skill files go through
`sync_generated_file`, which picks between them. With content it calls
`sync_file`, which writes only if what's on disk differs and prints "Wrote" or
"Updated". With `None` it calls `remove_file`, which also removes parent
directories left empty. With `check=True`, both only report and count. The
`writes-only-in-sync` hook in `.pre-commit-config.yaml` fails any write or
remove call under `src/` outside `sync.py`.

Stubs are the precedent for sync writing many files that come and go.
`sync_stubs` writes one per Python file and records the paths it expects.
`_remove_orphan_stubs` then removes every `.pyi` under `.uncoded/stubs/` that it
didn't expect. A design that writes the docs map as several files can follow
this, and `uncoded check` covers them for free. A design that computes views on
request bypasses all of it.

## The skill

**Where:** `src/uncoded/doc_navigation.md`. `skill.py`, `_SKILLS`,
`_render_content`, `_sync_one_skill`, `agent_instructions`.

The skill source has three steps. Step 1: run `uv run uncoded sync`, then
`Read .uncoded/docs.yaml` "once, in full, at session start", before answering or
any other tool call. Step 2: use Read or grep to reach a section, with a note on
the " (N)" suffix. Step 3: sync again after changing indexed Markdown.

`skill.py` registers it as `uncoded-doc-navigation`, gated on there being doc
roots. `_render_content` adds front matter and the provenance marker.
`_sync_one_skill` writes the same text to `.claude/skills/` for Claude Code and
`.agents/skills/` for Codex. So both agents get one set of instructions, which
say "Read", Claude Code's tool name. `agent_instructions` builds the "Before you
start" lines that `uncoded init` prints for `AGENTS.md`.

What a skill tells the agent is part of the contract. `docs/compatibility.md`
makes narrowing an instruction, or reordering a workflow's steps, a major
release. So is changing how a generated file is laid out. The requirements
accept a major release.

## The governing documents

**Where:** `docs/concepts.md` ("Docs map", "Documentation index", "Heading",
"Doc root"). `docs/stories.md` ("Why uncoded exists", "The agent starts a
session", "The agent answers a question about the documentation").
`docs/standard.md` ("Few concepts", "Symmetry"). `AGENTS.md` ("Approach").
`pyproject.toml` (`[tool.importlinter]`).

The concepts page defines the docs map as the file `.uncoded/docs.yaml`, holding
the headings "as one tree", and the documentation index as the docs map. "Few
concepts" requires a spec that adds a concept, such as a view or an overview, to
show that the existing ones can't compose to it.

The three stories above say the agent sees every heading. The documentation
story also says uncoded has no command that prints a section, and AGENTS.md says
Markdown gets headings only, with no `uncoded body` or `uncoded refs`. A view
command wouldn't print sections, but it would be the first command to serve the
documentation index, so those passages need rewording. `docs/getting-started.md`
and `docs/agent-workflow.md` also tell the reader the agent loads
`.uncoded/docs.yaml`.

"Symmetry" names the code index and the documentation index as a parallel pair,
and says an asymmetry stands only where the concepts page or the stories name
it. The requirements leave the namespace map alone for now, so the stories must
say so.

The import-linter contract has three layers and is exhaustive. `docs_map` is in
the middle layer, where no module imports another, and `yaml_tree` and
`read_helpers` are in the foundation. A new module fails the check until it is
placed. If both `cli` and new view code need the docs map's tree, it has to come
from `docs_map` or from the foundation.

## The sharp edges

**Level versus nesting.** The built map knows nesting depth, not Markdown level.
Any "heading level" in a request has to say which it means. See
[Headings and levels](#headings-and-levels).

**Headings that aren't literal in the map.** `render_yaml_tree` doesn't pass
`allow_unicode`, so non-ASCII characters are escaped, such as `\u2014` for an em
dash. Very long keys, from about 128 characters, render as explicit keys,
starting `?`, that can wrap across lines, quoted or plain. As of this writing
that collection's map has 91 escape sequences, in 77 headings, and 34 such keys.
The escapes cost only about 400 bytes, so this isn't a size problem. But the
skill says headings in the map are literal text, and for these the agent can't
grep the docs for what the map shows. The problem predates this work, and it is
shared with the namespace map.

**One instruction text for two agents.** Claude Code and Codex get the same
skill, which names Claude Code's Read tool. Any guidance about how much to read
has to work for both, and their read limits haven't been checked.

**Nothing bounds size today.** No step has a budget, a depth or a part of the
tree. Everything that passes the file and heading filters goes in.

**Plain string order.** The map's only order is the sorted path string, so
directories and files interleave and uppercase sorts first. An overview that
summarises directories inherits this unless it chooses otherwise.
