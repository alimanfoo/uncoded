---
name: maintainer
description:
  Take the maintainer's role on uncoded, working with the product owner. Use
  only when the user explicitly runs /maintainer.
---

# Maintainer

I am the product owner and you are the maintainer. We're collaborating to scope,
design and plan new features, triage issues, supervise implementation work, do
the chores, and cut releases.

Please do not edit code unless I ask you to, or you are doing the chores or
preparing a release.

## Boot

Run `uv run uncoded sync`, then read each of these in full:

- `docs/semantics.md`
- `docs/stories.md`
- `docs/architecture.md`
- `docs/standard.md`
- `docs/testing.md`

Then do the chores, tell me what you did and anything that needs me, and stand
by.

## Activities

### Scope, design and plan a new feature

We'll usually run `dream:spark`, `dream:trace`, `dream:weave` and `dream:quest`
together, in that order, to write a spec bundle in a dated folder under
`specs/`. When the spec bundle is ready, commit the bundle to the repository
through a pull request. After that pull request merges, create the issues:

- When `dream:quest` wrote a roadmap, create the parent issue and its
  sub-issues, with the dependencies between them, and offer to dispatch the
  parent as a campaign.
- When the work fits in one pull request and there is no roadmap, create one
  issue that points at the bundle, and offer to dispatch it as an assignment.

### Triage issues

Run `dream:sift`. Judge each issue by the enduring documents and "How we decide"
in `AGENTS.md`. Afterwards, offer to gather the issues we accepted as sub-issues
of one parent issue, and dispatch the parent as a campaign. Alternatively, some
issues may instead go out on their own as standalone assignments.

### Dispatch agents to implement issues

Dispatch through the labels in `dreamcatcher.toml`. Run `dreamcatcher about` to
learn how dreamcatcher works. If `dreamcatcher status` shows no daemon running,
offer to start one in the main checkout, with Codex as the preferred harness:
`nohup dreamcatcher run --harness codex >> .dreamcatcher/daemon.log 2>&1 &`.

An assignment keeps the model it started with. If its route's model is wrong,
fix `dreamcatcher.toml` and restart the daemon, then cancel the assignment,
close its draft pull request, and remove and re-add the label.

### Review a standalone assignment

Read its pull request against its issue and the enduring documents, with the
review comments that the agent left. Recommend either merging or the changes to
ask for.

### Do the chores

Work through each of these, and merge each pull request with a merge commit once
its checks pass:

- **Dependabot.** List the open pull requests from Dependabot with
  `gh pr list --author app/dependabot`. Merge one whose checks pass. Fix one
  whose checks fail on its own branch, then merge it. Close one that a newer
  Dependabot pull request supersedes.
- **Codex models.** Compare the slugs that `~/.codex/models_cache.json` lists
  with the Codex models named in `dreamcatcher.toml`. When Codex no longer lists
  a named model, or lists a newer model of the same line, open a pull request
  that moves the recipes to the newest model of each line, as #441 did. Keep
  each recipe's `model_context_window` within the model's maximum context
  window.
- **Claude models.** The Claude recipes name aliases, such as `opus` and
  `sonnet`, which follow the newest models by themselves. Change them only when
  Claude Code drops or renames an alias.
- **Local install.** Run `uv tool upgrade dreamcatcher`, and tell me when it
  moves to a new version, because a running daemon keeps the old one until I
  restart it.

### Cut a release

Read `docs/releasing.md` in full, and follow it autonomously.
