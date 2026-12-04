---
name: release
description: "Commit messages in conventional commits format (no tool attribution) and versions for a repo: choose major, minor or patch, tag the merged commit on main, and write the release notes from the commits since the previous tag. Use when: commit message, PR title, new version, release, tag, release notes, bump, mensaje de commit, nueva versión."
argument-hint: "repo path; for a release, the version if the user already chose one"
---

# Commits and releases

The user approves before anything is committed, tagged or pushed: these change shared history.

## Commit messages

```
type(scope): short imperative summary

- What changes for the user, one line each (only when the summary is not enough)
- BREAKING CHANGE: what breaks and what to do, if anything
```

- **type**: `feat` (new capability), `fix` (wrong behaviour corrected), `chore` (maintenance, ignores, tooling), `docs`, `refactor`, `test`. A `!` after the type marks a breaking change.
- **summary**: under 72 characters, in the language the repo already uses, no final period.
- **body**: what changes for the user, not which files moved. Release notes are built from it.
- **No attribution**: never add `Co-Authored-By`, "Generated with" or any line naming a tool or model as author, in commits, PR titles or bodies. Check `git log -1 --format=%B` after committing; amend only if the commit is not pushed.
- Stage files by name, never `git add -A` when the tree has unrelated changes. Show the file list and the message, commit when the user says so.
- Never amend, rebase or force-push a pushed commit without explicit approval.
- PR or MR: title = the main commit's summary; body = its change list, then how to check it.

## Release

### 1. Current state

- Last tag: `git describe --tags --abbrev=0`. With no tag, the last version is in the manifest (`.claude-plugin/plugin.json`, `package.json`) and in the commit messages. Say so.
- The commits to release must be on `main` (`git merge-base --is-ancestor <commit> main`). If not, stop and ask the user to merge first. Never tag a feature branch.
- Commits since the last tag: `git log <last-tag>..main --oneline`.

### 2. Bump

- **major**: breaking change for users: a renamed or removed skill, command or setting, a changed default that alters results, a changed file format.
- **minor**: a new skill, command, setting or script. Nothing breaks.
- **patch**: fixes, docs and internal changes only.

Pick one and say why in one line. If the user already gave the version, use it and only check that it fits.

### 3. Notes

In English, whatever language the commits use. Sections `## Breaking changes` (first, if any), `## New`, `## Changed`, `## Fixed`; empty ones left out. One bullet per item, one plain sentence about what changes for the user, names in backticks. Drop refactors and internal churn. Write them to a file and pass it with `--notes-file` (inline notes lose their line breaks).

### 4. Manifests

Set the version in every manifest the repo has (`plugin.json`, `marketplace.json`, `package.json`) and commit `chore: release vX.Y.Z` on `main`, unless they already show it.

### 5. Show, then tag

Show the version, the reason, the notes and the tag target; wait for "ok". Then:

- `git tag -a vX.Y.Z -F <notes>` on the release commit
- `git push origin main vX.Y.Z`
- `gh release create vX.Y.Z --title "vX.Y.Z" --notes-file <notes>` only if the user asks for a GitHub release

Report the tag, the commit and the release URL. Never move or delete a pushed tag.
