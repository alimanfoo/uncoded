# Documentation Navigation

This codebase uses [uncoded](https://github.com/alimanfoo/uncoded) to maintain a
documentation index.

## Orient

At session start, run `uv run uncoded sync` to refresh the documentation index.
Read the project map at `.uncoded/docs.yaml` before answering the user and
before any other tool call. Maps are capped at 24,000 bytes to fit typical
reads. If your tool truncates a map, read the rest by line range.

## Zoom into a folded directory

A directory shown with a file count is folded. If it looks relevant, read its
map at `.uncoded/docs/<project-relative-directory>.yaml`. For example, read
`.uncoded/docs/docs/reference.yaml` for `docs/reference/`. Keys in that map are
relative to `docs/reference/`. Repeat for relevant folds.

To form the map path, replace any directory component that starts with `~`, ends
in `.yaml` regardless of case, or exceeds 250 UTF-8 bytes with `~` followed by
the lowercase SHA-256 hex digest of the component's UTF-8 bytes. Then append
`.yaml` to the last component. A missing map means the directory has no indexed
Markdown or the index is stale.

If the map counts its own files under `./` or says it left out some
subdirectories, list that directory or search it directly. You can still open
the map of any relevant subdirectory you find.

## Read or search the files

Read the files you found. When their headings are shown, use them to find the
relevant sections. A suffix of the form `(N)` marks the Nth heading with the
same text under one parent. Search for the heading without the suffix in the
parent's section. To find mentions of a name or answer a question spanning many
directories, search across the Markdown files.

## Refresh

Run `uv run uncoded sync` before navigating again after editing indexed Markdown
or noticing a change from a pull, checkout, or another agent.
