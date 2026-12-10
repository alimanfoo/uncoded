# Get started

Add uncoded to a project, then tell the agent to use the index. uncoded needs
[uv](https://docs.astral.sh/uv/getting-started/installation/), and supports
projects that use uv and require Python 3.12 or later.

<span id="install-uv"></span> <span id="choose-a-configuration-file"></span>
<span id="build-the-index"></span>

## 1. Set uncoded up

Add uncoded as a development dependency, then run `init` from the directory that
is to be the project directory, usually the top of the Git repository:

```sh
uv add --dev uncoded
uv run uncoded init
```

`uncoded init` appends the configuration to `pyproject.toml`. For a project that
has all the roots it looks for, the table is:

```toml title="pyproject.toml"
[tool.uncoded]
source-roots = ["src", "tests"]
doc-roots = ["README.md", "AGENTS.md", "docs"]
```

`source-roots` indexes Python files, and `doc-roots` indexes Markdown headings.
[`init`](commands.md#init) says which roots `uncoded init` looks for.

`uncoded init` then builds the index and the skills, and prints the files it
writes. With both kinds of root, it can generate these files and directories:

| Output                                  | Purpose                                                   |
| --------------------------------------- | --------------------------------------------------------- |
| `.uncoded/code.yaml`                    | Shows the project's Python files and symbols that fit.    |
| `.uncoded/code/`                        | Holds directory code maps and stubs.                      |
| `.uncoded/docs.yaml`                    | Shows the project's Markdown files and headings that fit. |
| `.uncoded/docs/`                        | Holds directory maps for zooming in.                      |
| `.agents/skills/` and `.claude/skills/` | Hold the uncoded skills.                                  |

Check the roots in `pyproject.toml`. If the code or docs live elsewhere, edit
the roots and run `uv run uncoded init` again. It leaves the configuration file
as it is, and rebuilds the index from it.

<span id="tell-agents-to-use-the-skills"></span>

## 2. Tell the agent to use it

`uncoded init` ends by printing the lines to add to the project's `AGENTS.md` or
`CLAUDE.md`. They tell agents to load the navigation skills at the start of
every session, one line for each kind of root. Without them, agents load the
uncoded skills only when they choose to. Add them to the file that the project's
agents read.

Running `uv run uncoded init` again prints the lines for the roots that the
configuration file names now.

## 3. Commit

Commit `pyproject.toml`, `uv.lock`, the installed skill files, and the edited
`AGENTS.md` or `CLAUDE.md`. The `.uncoded/` index stays local and is ignored by
Git.

## 4. Try a task

Start a new agent session in the project and ask:

```text title="Example prompt"
Explain this project using the uncoded navigation skills.
Read the index first, then show me one function or documentation section
that explains how the project works.
```

For Python code, the agent should start with `.uncoded/code.yaml`, follow any
relevant folded directories into their maps, then read a matching stub and use
`uncoded body` as it needs more detail. The agent can stop after the map or stub
when that view answers the question. For documentation, it should load
`.uncoded/docs.yaml`, follow relevant folded directories using their maps, and
read the relevant section.

<span id="keep-the-index-current"></span>

The agent runs `uncoded sync` to keep the index current as it works.
[Keep the index current](keeping-current.md) explains how, and how to add a
pre-commit hook.

See [Configuration](configuration.md) to change the indexed paths.
