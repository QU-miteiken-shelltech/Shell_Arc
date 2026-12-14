# AI Usage Policy

This policy governs how AI coding agents (such as Claude Code) may be used on ShellArc 2027.
It describes the working style the project already uses. Within these rules, AI assistance is
allowed broadly: it is not limited to suggestions or isolated snippets.

## 1. Permitted use

AI agents may, without asking first:

- Read, search, and analyze any file in the repository, including `src/`, `docs/`, `docs_jpn/`,
  `dev/`, and the gitignored `workflows/` and `workflows_o/` directories.
- Write and edit code across packages, including coordinated renames, refactors, and bug fixes
  that touch several files at once.
- Write and update documentation, including `AGENT.md`, `docs/`, and `docs_jpn/`.
- Run and test code locally, provided it runs against a temporary workspace (see section 3).
- Use `git` to inspect history, diffs, and status.

Changes made to the working tree are reviewed by the human maintainer before they are committed.
They can be inspected and reverted at any time.

## 2. Commits and branches

- Work is done directly on `main`. Changes stay uncommitted unless the maintainer asks for a commit.
- Commits and pushes happen only on explicit request.
- Commit messages and pull request descriptions created by an agent end with the attribution
  lines supplied by the agent's configuration.
- Never commit files that likely contain secrets, such as `.env`, `.secret/`,
  `cloudflare/wrangler.toml`, tokens, or credentials.

## 3. Running code safely

- Before running MSK code, point the workspace at a temporary root by setting `MSK_ROOT` to a
  new temporary directory. Also set `HOME` to a temporary directory when code reads or writes
  user configuration. Never run tests or experiments against a real workspace.
- Do not invoke the remote sync path (`LockRemote`, `FileTransfer`, the Cloudflare endpoints)
  against the real remote. Tests of that path must mock the network and the lock.
- Keep scratch files out of the repository, in a session scratch directory.

## 4. Actions that require confirmation

An agent must ask the maintainer before doing any of the following:

- Pushing branches, opening or merging pull requests, or posting comments on GitHub.
- Changing the remote (R2 object names, Durable Object lock behavior, Cloudflare configuration),
  because other clients share that protocol.
- Renaming on-disk file names or changing the binary format of existing workspaces without a
  migration plan.
- Deleting data, backups, or user workspace contents.
- Publishing artifacts or other content outside the repository, or sending project data to an
  external service.

## 5. Privacy

Information about the maintainer and the project (names, email addresses, credentials, workspace
contents) is not included in requests to external services or in committed files unless the
maintainer explicitly asks for it.

## 6. Responsibility

The human maintainer owns every change that is committed. AI-generated code and documentation
must be checked for correctness by the person who commits it. Reports of what was verified and
what was not verified should be stated plainly, and the project's tests and runtime checks
remain the authority on whether a change works.
