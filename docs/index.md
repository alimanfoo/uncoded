---
hide:
  - toc
---

<div class="home-intro" markdown="1">

# Give an agent a map of its codebase

uncoded indexes Python code and Markdown docs. It gives the agent progressively
deeper views of Python code:

1. Code maps show the project's structure and symbols, with counts where a map
   folds details.
2. Stubs add parameters and types.
3. `uncoded body` returns exact source on demand.

The agent can stop as soon as one view gives it enough information.

[Get started](getting-started.md){ .md-button .md-button--primary }
[How agents use it](agent-workflow.md){ .home-secondary }

</div>

## What the agent sees

For a project containing this function, uncoded generates a map with its name
and location.

<div class="home-example" markdown="1">

<div markdown="1">

### The source

```python title="src/greetings.py"
def greet(name: str) -> str:
    return f"Hello, {name}!"
```

</div>

<div markdown="1">

### The map

```yaml title=".uncoded/code.yaml (excerpt)"
src/:
  greetings.py:
    greet:
```

</div>

</div>

The map is the first view. It shows that `greet` exists and where to find it. In
a larger project a count on `src/` would lead to `.uncoded/code/src.yaml`. When
the agent needs the function's parameters and return type, it reads the
generated stub:

```python title=".uncoded/code/src/greetings.pyi (excerpt)"
def greet(name: str) -> str: ...
```

When the agent needs the exact source, it retrieves that definition without
reading the rest of the source file:

```sh
uv run uncoded body greet --in src/greetings.py
```

Broad questions may need only the map. Questions about names and types may stop
at the stub.

Before a rename, `uncoded refs` finds the references to check and update.
Markdown docs get a separate map of files and headings.

The index stays local. The installed skill files are committed with the project
so agents know how to use it.
