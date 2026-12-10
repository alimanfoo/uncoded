# Navigating a large documentation collection

## What do I want and why?

At the moment uncoded writes one docs map for all the documentation under the
doc roots. When there are lots of docs with lots of headings, the map gets too
big for an agent to read in one go. The example I have to hand is a private
collection I work in: about 900 Markdown files in about 190 directories, and a
docs map of about 7,500 lines and 330 KB. Even one of its top-level directories
comes to about 90 KB on its own. The agent reads the first chunk, says the file
is too big to read, and falls back to grepping the docs map and the docs.
Grepping only finds what the agent's guesses name. That's the recall failure
uncoded is meant to fix, so I can see it coming even though I haven't caught an
agent missing a doc yet.

The general problem is how to deal with large, hierarchical documentation
collections. I'd like the best possible global overview, with ways to locate the
relevant regions and then zoom in progressively. Something like Google Maps, but
for an agent searching docs. The docs map's job is to help the agent find the
relevant documents. Where the headings fit, they also show it the vocabulary in
use. The agent's goal is to find all the relevant information.

I'm not trying to close the gap between the agent's words and the collection's,
where the agent searches for "governance" and the docs say "steering council".
For a large knowledge base, a dedicated local search tool that matches on
meaning, such as qmd, does that better, and it's outside uncoded.

## How do I see it working?

**A small collection.** The goal is that nothing gets worse for projects whose
docs already fit. At the start of a session the agent reads the overview and
gets every doc with all its headings at every level in one read, as it does
today. It doesn't have to zoom at all.

**A large collection.** The goal is that the agent finds all the relevant
documents in a collection too big to read whole.

1. At the start of a session, the agent reads as much of the overview of the
   whole collection as one read can hold.
2. Where the whole thing won't fit, the view leaves some detail out, and it
   marks each place where something was left out with where it is and roughly
   how much is there, such as "this directory, 40 files, 600 headings, not
   expanded".
3. From that, the agent picks the regions that look relevant to its task.
4. It reads the view of one of those directories, which shows as much of that
   directory as fits. Every directory has one.
5. It repeats until it has found the files it needs.
6. From there it reads and greps those files with its own tools, as it would any
   file. Zooming is only for locating relevant files. It doesn't go inside a
   file.

The outcome is that the agent knows which documents are relevant, without ever
having to read something it can't take in.

**A zoomed view that's still too big.** The agent reads the view of a directory
too big to show whole. It still gets a view that fits, with whatever was left
out marked the same way, so it can zoom in further. It never gets a flood it has
to abandon, and it never gets a silent cut that it might take for the whole.

This changes three stories in docs/stories.md. "Why uncoded exists" says the
docs map gives every heading under the doc roots. In "The agent starts a
session", the agent reads the docs map in full and gets a complete list. In "The
agent answers a question about the documentation", it sees every heading before
it reads anything. For a large collection, none of these holds. The agent starts
from as much of the overview as fits, and zooms in.

## What limits this?

It has to be completely deterministic. The same docs and the same request always
give the same view. No generated summaries or descriptions, and nothing that
ranks content by what the agent's task is about. The overview uses only what's
in the docs.

It has to work for both Claude Code and Codex. "Fits in one read" means fits
under the read limit of each, so the smaller one wins. Claude Code's Read tool
limit is about 25,000 tokens, and Codex cuts tool output at 10,000 tokens, so
Codex's limit applies. I don't need a view much smaller than that.

A small collection still gets a complete overview: all docs, all headings.

It never leaves something out without saying so.

I don't need a complete list of every heading kept anywhere for the agent to
grep. Once the agent knows the words, it might as well grep the docs themselves.

This is about the docs map only. I'm sure large codebases will hit the same
problem with the namespace map, but that can be dealt with separately, because
the answer may not be the same. Until then the two maps will work differently,
and the stories need to say so.

This changes the docs map's layout and what the doc navigation skill tells the
agent, so it's a major release. I'm happy with that. We need to rethink the
design to make this scale.

## What's still open?

How well this works for a question whose answer is spread across many regions,
such as "who has worked on this project?", where the answer sits under headings
in lots of files, one per person, each in its own directory. I don't know how
often questions are like that compared with questions inside one region. RAPTOR
found that seeing every level at once beat walking down the tree level by level,
which suggests zooming in could miss cross-cutting answers. For now the agent
greps the whole collection for those. That's probably something to find out by
watching agents.
