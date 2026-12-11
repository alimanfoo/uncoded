# uncoded

AI coding agents navigate codebases poorly. They grep for guessed keywords, skim
the first few lines of files, and fill gaps from pretraining rather than reading
the actual code. The result is plausible-looking output built on a hallucinated
understanding of the code.

**uncoded** builds a static index that gives agents progressively deeper views
of a codebase. Agents start with the project's code map and follow folded
directories into their maps. Compact stubs give them parameters and types, and
`uncoded body` retrieves individual definitions from source.

Read the [documentation](https://alimanfoo.github.io/uncoded/) for installation,
configuration, command reference, and upgrades.

To share an idea, suggestion or question about uncoded, start a
[discussion](https://github.com/alimanfoo/uncoded/discussions).
