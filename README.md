# Shared agent skills

[contribute](skills/contribute/SKILL.md) is for projects that require a pull request and rebase merge for every change to the default branch. Start with the change, not an Issue. Keep tracking links in the PR, not in branch names or commits. Each project checks in its own pinned copy. Contributors need neither this repository nor a global skill installation.

## Adopt the workflow

In the project's root `AGENTS.md`, direct contributors to `.agents/skills/contribute/SKILL.md` before preparing changes. Specify local checks and exceptions, required CI and any changelog scope. Document only deviations from the skill's defaults, such as changes that require prior discussion in an Issue. Link existing instructions instead of copying them into the skill.

Maintainers need Git, Python 3.9+ and a trusted clone of this repository with the relevant commits. From this repository, set `project` to the target checkout root and `sha` to the full commit ID reviewed on GitHub. Use a clean, exclusively owned checkout. The tool reads committed blobs here, not working files or a remote named by the target.

```sh
python3 scripts/vendor.py "$project" --to "$sha"
python3 scripts/vendor.py "$project"
```

A first install requires both paths below to be absent, with no previous copy or lock under the old name. If replacing a custom skill, first compare it with the selected version and move its project rules into the project policy. Generate the new files in an empty temporary directory, review them against the old files, then migrate explicitly. Never discard an unverified local edit.

- `.agents/skills/contribute/` contains ordinary files copied from `skills/contribute/`.
- `.agents/contribute.lock.json` records the repository, path, full commit and SHA-256. In sorted relative path order, hash each UTF-8 path with slash separators, a NUL byte, the original file bytes and another NUL byte.

## Check, upgrade or roll back

Use `python3 scripts/vendor.py "$project" --offline` to check only the copy against its lock. This does not verify origin. Omit `--offline` to compare both against the locked commit in this clone.

For a pin named `contribution-flow`, leave the original copy and lock in place. The tool verifies them at their original paths. `--to` moves both to the name used by the selected commit in one patch, including on rollback. Mixed or incomplete installations block the update.

Set `old` to the verified commit printed by the tool. Review `git diff "$old" "$sha" -- skills/contribution-flow skills/contribute` before changing versions, especially permissions, push destinations and branch cleanup. Run the same two adoption commands for an upgrade or rollback. A missing old commit or local drift blocks replacement. Investigate differences instead of regenerating a lock from the copy. If interrupted, inspect both paths before retrying.

Review the project diff, including untracked files. Update references, contribution guides and PR templates. Remove redundant Issue prerequisites and checklists, retaining project-specific requirements. Check adjacent skills and run the project's checks. Submit the copy, lock and policy changes in the same PR under the project's current rules. The tool does not stage, commit, fetch or push.
