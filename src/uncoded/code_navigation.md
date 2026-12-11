# Code Navigation

This codebase uses [uncoded](https://github.com/alimanfoo/uncoded) to maintain a
code index over its source code, with two associated CLI tools: `uncoded body`
for reading a symbol's definition and `uncoded refs` for finding references.

## The dispatch rule

**If your search term is the name of a Python symbol, use the code index. Python
symbols are classes, functions, methods, properties, `type` statements, and
assignments in a module or class body. If it's a pattern, regex, or free-text
phrase, use grep.**

This dispatch rule applies to every tool call where you find code. The
pretrained reflex for "find X" is grep, and that reflex is wrong when you know
the symbol's file. Reaching for `grep -rn 'def parse_config'` to read a
function's definition is a case for `uncoded body`. Reaching for
`grep -rn 'validate_input'` to check callers before a refactor is a case for
`uncoded refs`. Reaching for `grep` then `Edit` to delete a symbol is a case for
`uncoded refs` to confirm the symbol is unused, then `Edit`. The grep version of
any of these is noisier and less reliable. Grep matches comments, strings, and
unrelated member access. Grep misses re-exports, so caller and delete checks
come back incomplete. Grep forces offset arithmetic to slice a definition.

If the maps you have read leave you without a file for a symbol's name, search
the code for its definition. Use the resulting file and name path with
`uncoded body` or `uncoded refs`.

## How to execute the rule

The code index holds code maps and per-file stubs. Start with the project's map
and add detail when the task needs it.

**Step 1: Orient. Sync, then read the code map.** Run `uv run uncoded sync`, so
that the map is current. Then, before answering the user and before any other
tool call:

```text
Read .uncoded/code.yaml
```

Each code map is at most 24,000 bytes. The project's map lists every indexed
symbol when they fit. In a larger project it shows the structure with counts
where details are folded. If your tool truncates a map, read the rest by line
range.

Without the code map and its relevant folds, "find X" answers come from
pretrained guesses about what a project like this probably contains. Reading the
map and following relevant folds grounds those answers in the project's actual
structure and symbols.

**Step 2: Zoom into relevant folds.** A key with a count is folded. Keys are
relative to the directory the map describes. For a folded directory, read
`.uncoded/code/<project-relative-directory>.yaml`. For example, `pkg/` in
`.uncoded/code/src.yaml` leads to `.uncoded/code/src/pkg.yaml`. Repeat for each
relevant fold. For a folded file or class, read the file's stub. If a map counts
entries under `./`, list the directory to find them. Run `uv run uncoded sync`
if a map or stub the index points to is missing.

**Step 3: Understand. Read the `.pyi` stub before any `.py` source.** Stub paths
mirror source paths under `.uncoded/code/`, with the final `.py` replaced by
`.pyi`.

```text
src/foo/bar.py      →  .uncoded/code/src/foo/bar.pyi
tests/test_foo.py   →  .uncoded/code/tests/test_foo.pyi
```

The stub contains imports, parameter names and annotations, return types, and
the assignments in module and class bodies. It omits parameter defaults,
decorators, docstrings, and function bodies. Read source when the task depends
on an omitted detail or needs exact code. Read source directly for a file
without a stub after sync.

**Step 4: Act.** Use `uncoded body` to read a symbol's definition. Use
`uncoded refs` to find every reference to a symbol. Use `Edit` (with
`uncoded body`'s output as `old_string`) to change a symbol. Run both from the
project directory, the directory that holds the uncoded configuration file. Give
`--in` the project's relative path to the file. Use the exact name and
capitalization shown in the map or stub. Use `ClassName/method` for a method and
`function_name` for a top-level function. Per task:

- **Read a symbol's definition.**
  `uv run uncoded body <name_path> --in <relative_path>` prints the symbol's
  source text to stdout, exactly as it is in the file. Returns exactly the
  symbol. No offset arithmetic, no risk of reading too much. Its output is the
  exact text `Edit` needs as `old_string`. You need no extra `Read` for partial
  edits. Stay on stubs for a wider sweep.

- **Find every reference to a symbol.**
  `uv run uncoded refs <name_path> --in <relative_path>`. Prints the symbol's
  definition, each import of it, and each use of it. Prints one reference per
  line as `<path>:<line>:<col>`, sorted by path, then line, then column. Each
  path is relative to the current working directory when possible and otherwise
  absolute. Grep on the name misses re-exports and adds false positives from
  comments, strings, and member lookups on other types. If the next move depends
  on the answer being complete, grep cannot give you that.

- **Edit a symbol.** `uv run uncoded body <name_path> --in <relative_path>`
  gives the exact `old_string`; then `Edit` to apply the change.

- **Rename.** `uv run uncoded refs <name_path> --in <relative_path>` enumerates
  every site; then `Edit` at each.

- **Safely delete.** `uv run uncoded refs <name_path> --in <relative_path>`
  lists every reference. Read the source at each reference's line to see which
  definition it lies in. A definition runs from its first decorator to the end
  of its body. The symbol is unused when every reference lies within its own
  definition, within a definition that it redefines, such as an `@overload`
  definition, or, for a property, within its setter or deleter. If the symbol is
  unused, `Edit` to remove it.

**Step 5: Refresh.** After every modification to indexed Python source, run
`uv run uncoded sync` before the next code-navigation operation. The
modification can change the code map and stubs. Run it too whenever you notice
that something else has changed files, such as a pull, a checkout, or another
agent working in the same project.

## Where Read, Edit, and grep are still the right tools

The rule is about source navigation by symbol name. Outside that, Read, Edit,
and grep stay correct:

- Free-text or pattern search outside source: Markdown, YAML, TOML, configs,
  commit messages, notebook JSON, fixture data.
- Pattern search across signatures (regex over type annotations, decorator
  usage, alias declarations). These are not symbol-name lookups, even though
  they sit inside source.
- Partial-line edits inside a definition, once you have retrieved it via
  `uncoded body`.
- The rare stub-less Python file that needs exploratory reading.
