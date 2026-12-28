# Shared skills

This public repository distributes plain files under `skills/<name>/`. Keep project policy, personal paths, private dependencies and installation tooling outside each skill. A copy must work offline in an ordinary clone or linked worktree.

Before editing, read the relevant skill and [maintenance instructions](README.md). Preserve unrelated edits. Do not commit, publish or change downstream projects without authorization.

Run `hk check --all`, check Markdown links and task routing, inspect `git diff --check` and untracked files, and run `python3 -m unittest discover -s scripts` for the vendor tool. Require the `CI` gate to pass on pull requests before merge. For workflow changes, try both a fork and a same-repository contribution. Check that authorization, CI and cleanup decisions still follow the target project's policy.
