# Navigating a large codebase or doc collection

## What do I want and why?

I'd like uncoded to keep working as well as possible in a codebase of any size.

Ideally the agent would see every symbol in the codebase before it searches any
code. Then it would never have to guess search keywords. For a large codebase
that isn't possible, because the namespace map gets too big to read in one go.
uncoded's own namespace map is already about 24.8 KB, just over the 24,000 bytes
the docs map allows itself, and about 20 KB of that is tests. Measured the same
way, `_pytest` comes to 57 KB, pygments to 153 KB, and the Python standard
library to 658 KB. An agent faced with a map like that reads the first chunk and
then falls back to guessing and grepping across the whole codebase. That's the
recall failure uncoded exists to fix.

So when the whole map won't fit, I want the best I can get: a complete overview
of the codebase's structure and vocabulary, or of large regions of it at least,
that the agent can explore progressively. The key point is that the agent gets a
high-level overview of the codebase before it has to search and read code in
detail. It's much better informed when it does.

The docs map now does something like this for documentation (see
`specs/2026-12-08-docs-map-scale/`). But it loses detail all at once: when a map
won't fit, every heading goes. Run unchanged on uncoded's own namespace map,
that rule would leave 30 file names and no symbols, for a map only about 800
bytes over. I'd like both maps to follow the same principles, so I want to deal
with them together: the namespace map gets an overview it can zoom into, and the
docs map loses detail gradually, as the namespace map will.

## How do I see it working?

**A small codebase or doc collection.** The goal is that nothing gets worse for
projects whose maps already fit. At the start of a session the agent reads each
map and gets every symbol, or every doc with all its headings, in one read, as
it does today. It doesn't have to zoom at all.

**A large codebase.** The goal is that the agent finds the code relevant to its
task from an overview, rather than by guessing keywords.

1. At the start of a session, the agent reads as much of the overview of the
   whole codebase as one read can hold.
2. Where the whole thing won't fit, the view leaves some detail out. It folds
   things away, and it marks each fold with where it is and roughly how much is
   there.
3. From that, the agent picks the regions that look relevant to its task.
4. It reads the view of one of those regions, which shows as much of it as fits.
5. It repeats until it has found the files it needs.
6. For a file, it reads the stub, which shows every symbol in the file and its
   signature. The stub is the level below the file, and code has it where docs
   don't. A stub too big for one read is fine: the agent reads it in parts, as
   it would any large file.
7. From there it uses `uncoded body` and `uncoded refs` as it does today.

The outcome is that the agent knows the structure and vocabulary of the code
around its task before it reads any code in detail, without ever having to read
something it can't take in.

**A large doc collection.** As in the docs map spec, the agent starts from as
much of the overview as fits and zooms into the regions that look relevant. The
difference is that a map just over the limit loses a little, not every heading.
Where a file's headings are folded, the agent reads the file itself.

**A map just over the limit.** The agent reads a map that is only a little too
big to show whole. It still sees nearly everything. Only a little is folded
away, and each fold is marked, so the agent can see what's missing and zoom in
if it cares. Which things get folded may look a bit arbitrary, and that's fine,
because the folds are visible and lead somewhere.

**A name the agent can't place.** The agent has a symbol's name, from the user
or from something it read, but none of the views it has read shows where the
name is defined. It applies common sense: it searches the code for the name, as
the docs skill lets an agent search across the Markdown files, and goes on from
what it finds with `uncoded body` and `uncoded refs`. The code navigation skill
mustn't forbid the only route the agent has. A traceback or an import usually
names the file or module already, so this is mostly a bare name.

**A zoomed view that's still too big.** The agent reads the view of a region too
big to show whole. It still gets a view that fits, with whatever was left out
marked the same way, so it can zoom in further. It never gets a flood it has to
abandon, and it never gets a silent cut that it might take for the whole.

**An agent that wants all of it.** The consistency review reads the namespace
map in full to find competing terms across the whole codebase. In a large
codebase, an agent with room in its context can follow the folds and read many
views, until it has as much of the vocabulary as it can reasonably hold. With a
1M-token context, filling 30% or more of it with the map seems reasonable. The
limit is on each read, not on how much of the map an agent takes in overall. The
consistency review has to keep working, but a better review for large codebases
is separate work, for its own issue.

This changes these parts of the docs:

- In docs/stories.md, "Why uncoded exists" says the namespace map lists every
  symbol under the source roots, and that the code index keeps one namespace map
  for the whole project. "The agent starts a session" has the agent read the
  namespace map in full and start from a complete list of the project's symbols.
  "The agent answers a question about the code" says the agent has the namespace
  map, so it does not guess what to search for. For a large codebase none of
  these holds as written: the agent starts from as much of the overview as fits,
  and zooms in.
- Other stories say the same, such as the agent's recall coming from the
  complete namespace map, and the agent looking a rejected name up in the
  namespace map. "The agent answers a question about the documentation" says a
  map can omit all headings to fit, which changes too.
- The namespace map's, the docs map's and the code index's entries in
  docs/concepts.md. The namespace map's describes one tree in one file, and the
  docs map's says a map leaves out headings before folding directories.
- AGENTS.md, the README and several user pages say the agent loads every symbol
  at the start, and the standard measures symmetry by reading the namespace map.
  The asymmetry that the measurement records between the two maps goes away.

## What limits this?

It has to be completely deterministic. The same code and docs always give the
same view. No generated summaries or descriptions, and nothing that ranks
content by what the agent's task is about. The overview uses only what's in the
code and the docs.

It has to work for both Claude Code and Codex. "Fits in one read" means fits
under the read limit of each, so Codex's limit of 10,000 tokens applies.

A small codebase still gets a complete namespace map, every symbol, and a small
doc collection a complete docs map, every heading.

It never leaves something out without saying so.

Both maps follow the same principles, and the agent reads and zooms them the
same way. Anything can be folded, whether it's a directory, a file's symbols, a
class's members or a file's headings, as long as the fold is marked and leads to
a deeper view. For code the level below a file is its stub, and for docs it's
the file itself. The overview loses detail gradually: a map just over the limit
loses a little, not every name or heading.

Tests are code like any other. They don't get a special case, even though on
uncoded itself they take up most of the map.

Stubs stay as they are: what a stub shows doesn't change.

This changes the layout of both maps and what both navigation skills tell the
agent, so it's a major release. I'm happy with that, as I was for the docs map.

## What's still open?

What gets folded first. I'd leave that to the designer.

How much recall the agent loses by zooming, compared with seeing every symbol at
once. For a large codebase the comparison that matters is with what happens
today, where the map is cut off or abandoned. Nobody has measured either yet.
That's probably something to find out by watching agents.

Whether a view of symbol names fits in Codex's 10,000 tokens at the same size in
bytes as a view of headings. On uncoded itself, with OpenAI's o200k_base
tokenizer, the namespace map comes to about 4.4 bytes per token and the docs map
to about 4.1, so names cost no more than headings there. That's one codebase,
and Claude's tokenizer wasn't measured.

A better consistency review for large codebases. It needs its own issue.
