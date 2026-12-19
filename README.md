# Shared agent skills

[contribution-flow](skills/contribution-flow/SKILL.md) guides a change from Issue selection through verification, review and authorized merge. Each project checks in its own pinned copy. Contributors need neither this repository nor a global skill installation.

## Adopt the workflow

In the project's root `AGENTS.md`, tell contributors when to read `.agents/skills/contribution-flow/SKILL.md`. State the default branch, language, Issue policy, local checks and exceptions, required CI, changelog scope and any overrides to the branch, commit and merge defaults. Link existing checklists. Keep policy out of the copy.

Maintainers need Git, Python 3.9+ and a trusted clone of this repository with the relevant commits. From this repository, set `project` to the target checkout root and `sha` to the full commit ID reviewed on GitHub. Use a clean, exclusively owned checkout. The tool reads committed blobs here, not working files or a remote named by the target.

```sh
python3 scripts/vendor.py "$project" --to "$sha"
python3 scripts/vendor.py "$project"
```

The first install requires both paths below to be absent. If replacing a custom skill, first compare it with the selected version and move its project rules into the project policy. Generate the new files in an empty temporary directory, review them against the old files, then migrate explicitly. Never discard an unverified local edit.

- `.agents/skills/contribution-flow/` contains ordinary files copied from `skills/contribution-flow/`.
- `.agents/contribution-flow.lock.json` records the repository, path, full commit and SHA-256. In sorted relative path order, hash each UTF-8 path with slash separators, a NUL byte, the original file bytes and another NUL byte.

## Check, upgrade or roll back

Use `python3 scripts/vendor.py "$project" --offline` to check only the copy against its lock. This does not verify origin. Omit `--offline` to compare both against the locked commit in this clone.

Review `git diff "$old" "$sha" -- skills/contribution-flow` before changing versions, especially permissions, push destinations and branch cleanup. Run the same two adoption commands for an upgrade or rollback. A missing old commit or local drift blocks replacement. Investigate differences instead of regenerating a lock from the copy. If interrupted, inspect both paths before retrying.

Review the project diff, including untracked files. Check references, adjacent skills and project checks. Commit the copy and lock together with any required policy changes in the project. The tool does not stage, commit, fetch or push.
